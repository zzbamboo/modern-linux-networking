# 第 75 章 TC 架构、流量分类与 Action

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`。
> 实验状态：未验证。

## 1. 概述

路由器要统计从左侧进入的探测包，还要限制右侧出口的总速率。前者在收到包时就能决定，后者需要控制发送时刻。这两个需求指向同一套框架：流量控制（Traffic Control，TC）。本章看 TC 的挂接位置、匹配条件和处理结果，排队规则（Qdisc）的基础见[第 73 章](../part05-kernel-networking/73-qdisc-internals.md)。

## 2. 为什么需要 TC

Linux 已经能用 Netfilter 对包做「放行还是丢弃」（见[第 39 章](../part04-linux-router/39-netfilter-packet-path.md)），但很多需求不是二选一的过滤，而是「怎么处理、按什么顺序、改不改内容」：限速、整形、镜像、重定向、修改标记。这些操作需要一套挂在设备收发路径上、可编程组合的框架。TC 的核心设计是把「哪些包满足条件」（匹配）与「匹配后怎么办」（动作）解耦，让两者独立扩展、组合。

## 3. 四个对象如何分工

| 对象 | 回答的问题 | 例子 |
| --- | --- | --- |
| Qdisc | 包在哪里等待，何时轮到它 | 设备根队列及其叶子队列 |
| 类（Class） | 共享父级资源时分给哪个子集合 | 分层调度器下的 `1:10` |
| 过滤器（Filter） | 哪些包满足条件 | `flower` 匹配地址、协议与端口 |
| 动作（Action） | 匹配后如何处理 | 放行、丢弃、修改元数据、镜像或重定向 |

入方向（ingress）和出方向（egress）相对于某一个设备。`clsact` 提供两个方向的分类挂点，可与根发送队列共存；挂上它不会自动建立整形队列——统计和动作是即时的，整形则需要队列。

## 4. 一次包处理如何完成

### 4.1 分类结果如何生效

`tc` 经 Rtnetlink 配置对象。在同一条过滤器链中，优先检查较小的 `pref`。分类器可以交给有类队列一个类标识，也可以直接执行动作。几个返回语义决定后续路径：

- `drop` 终止并丢弃；
- `pipe` 允许继续同一规则的下一个动作；
- `continue` 继续分类器遍历；
- `goto chain` 转向指定链。

因此不能只看第一条匹配条件就推断最终去向。

### 4.2 镜像、重定向与 IFB

`mirred` 的镜像向目标送副本，重定向把包交给目标路径。常见的下载整形把接收流量重定向到中间功能块（Intermediate Functional Block，IFB）设备，借用其发送队列安排出队——因为入口没有队列，只有出口 Qdisc 能整形。已占用的上游带宽无法追回；入口监管（policing）只能对超额包即时采取动作，等待发送额度见[第 76 章](76-queueing-shaping-and-aqm.md)。

### 4.3 一个包经过三处 TC 挂点

设 A 为 `192.0.2.1`，B 为 `198.51.100.2`，路由器 R 左右接口分别是 `r0`、`r1`，以下只讨论软件路径。

| 位置 | 可用于判断的信息 | 以 A 到 B 的 Echo 请求为例 |
| --- | --- | --- |
| `r0` 入口 `clsact` | 入设备、原始 IP 地址与 Echo 类型 | 精确匹配发往 B 的请求，放行后仍需通过 IP 路由与防火墙 |
| `r1` 出口 `clsact` | 已选出口和尚在包上的地址与标记 | 镜像的副本进入目标路径，原包继续 |
| `r1` 根 Qdisc | 发送队列及其分类结果 | 若启用了整形，原包可能等待额度或在队列满时被丢弃 |

若入口动作改为丢弃，根队列统计随之少了这组请求。若规则误装到 `r1` 入口，正向请求不会进入该挂点，反向应答的目的地址也是 A。用 `tc -s filter show dev r0 ingress` 读动作统计，再用 `tc -s qdisc show dev r1` 读队列统计。内核阅读可从 `tcf_classify()` 的分类遍历、`tcf_action_exec()` 的动作返回码走到 `tcf_mirred_act()`。

## 5. 局限

- **入口只能即时动作**，无法整形；要整形必须借 IFB 把流量转到出口队列，多一次路径开销。
- **TC 与 Netfilter 定位不同**：TC 不做连接状态跟踪，也不替代防火墙的过滤策略，二者常配合使用（例如 Netfilter 标记、TC 分类）。
- **硬件卸载依赖驱动**，命中计数与硬件统计的同步需要单独核对；建立软件路径对照时用 `flower` 的 `skip_hw` 避免依赖驱动卸载。
- **命中计数只说明包到达该观察点**，不说明最终去向；要把动作统计与队列统计分开读。

## 6. Linux 实现概览与源码索引

`clsact` 的分类结果由 `sch_handle_ingress()` 和 `sch_handle_egress()` 各自解释。关键入口：

- [`net/core/dev.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n5276)：收发路径上的 TC 挂点。
- [`net/sched/cls_api.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/sched/cls_api.c?h=v6.1.194#n1597)：`tcf_classify()` 的分类遍历。
- [`net/sched/act_api.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/sched/act_api.c?h=v6.1.194#n1083)、[`net/sched/act_mirred.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/sched/act_mirred.c?h=v6.1.194#n223)：动作执行与 `mirred` 的镜像/重定向。

## 7. 基础实验

按[分类与故障注入实验](../labs/traffic-control/README.md)添加 `clsact` 和仅匹配 B 地址的规则。分别从 A 探测 R 和 B，观察动作统计的增量。

**预期结果**为两组探测都能到达，只有发往 B 的请求增加匹配计数。按实验说明移除本次挂点。本实验未运行。

## 8. 本章小结

先定位设备和方向，再沿过滤器、动作和发送队列追踪。命中计数只能说明包到达该观察点，最终去向还要结合动作语义与队列统计判断。

## 9. TODO

- [ ] 在隔离 IFB 上对照镜像和重定向，记录原路径与目标设备各自的包数。

## 10. 参考资料

- 项目与工具 · [`tc.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc.8?h=v6.1.0)、[`tc-flower.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-flower.8?h=v6.1.0)、[`tc-actions.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-actions.8?h=v6.1.0)、[`tc-mirred.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-mirred.8?h=v6.1.0)、[`tc-police.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-police.8?h=v6.1.0)。
- Linux `v6.1.194` 源码入口见第 6 节。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](../part05-kernel-networking/74-kernel-network-debugging-and-regression.md) · [下一章](76-queueing-shaping-and-aqm.md)
