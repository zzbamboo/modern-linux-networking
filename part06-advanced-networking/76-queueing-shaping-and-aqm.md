# 第 76 章 队列调度、流量整形与主动队列管理

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`，RFC 8289、8290。
> 实验状态：未验证。

## 1. 概述

一个上传任务占满出口，另一个交互请求要等多久？先问出口每秒能发送多少，再问等待者按什么顺序获得服务，以及队列何时发出拥塞信号。这三个问题可以由不同算法回答。

## 2. 把积压换成时间

假设某个先进先出队列前方有 125000 字节，出口持续以 10 Mbit/s 服务，仅清空这些字节就需 `125000 × 8 / 10000000 = 0.1` 秒。这个估算忽略链路开销、其他队列的竞争与调度间隙。按包限长时还要知道包长分布。

过量缓冲让持续负载下的等待时间远大于空载时延，这种现象称为缓冲膨胀（Bufferbloat）。增大队列可能推迟溢出，同时延长排队。

## 3. 速率、顺序和反馈

| 机制 | 服务决策 | 读配置时先查 |
| --- | --- | --- |
| 令牌桶过滤器（TBF） | 额度按速率恢复，桶深限制累计突发量，额度不足推迟出队 | `rate`、`burst` 与队列上限 |
| 分层令牌桶（HTB） | 按类组织带宽，满足条件时可向父级借用余量 | 父级能力、子类 `rate`、`ceil` 与未分类流去向 |
| 公平队列（FQ） | 分流调度，并能配合本机套接字的发送节奏 | 流识别方式及应用是否设置节奏 |
| FQ-CoDel | 散列分流，按字节额度轮转，在各流队列中检测持续延迟 | 散列碰撞、`quantum`、`target` 与 `interval` |

受控延迟（CoDel）利用包在队列中停留的时间识别持续积压。观察窗中延迟能回落到目标以下时，短突发通常不会触发持续丢包状态。主动队列管理（AQM）可在容量耗尽前丢弃或对适用流量标记拥塞。目标时间不构成逐包时延上限。

### 整形器从空闲变为饱和

设 TBF 速率为 10 Mbit/s，忽略链路开销。若空闲时桶中还有 12,500 字节等效额度，可立即承担相当于 10 ms 补充量的一次突发。额度用完后，下一份 1,250 字节的额度约需 1 ms。这里的额度只描述理想令牌到账时间，实际出队还取决于包长度与调度唤醒。持续入队超过整形速率时，即使每次都能按期发出一部分包，有限的队列仍会满。

- **TBF 加单个 FIFO**。大流已积压在前时，小请求跟在后面，增大队列上限会延后溢出并增加最坏等待。
- **同一速率下更换为 FQ-CoDel 叶子**。小请求进入独立流队列时，可在轮转中获得服务。散列碰撞仍可能让两条流共享队列。
- **保留 AQM，移除本地整形**。本地快速接口把包交给较慢的上游队列，本地低积压与远端高时延可以同时出现。

Linux `v6.1.194` 的 TBF 默认叶子用字节上限控制队列长度，替换叶子后须查询实际叶子的限制。FQ-CoDel 用新流和旧流列表组织轮转，流的赤字用尽后补充 `quantum` 并移动到旧流列表尾部。CoDel 同时考虑驻留时间和剩余积压。短突发后很快回落的队列与持续驻留会触发不同判断。

## 4. Linux 实现与基础验证

`tbf_dequeue()` 把包长换算为发送所需时间，与可用额度比较。不够时安排后续唤醒。`__fq_codel_dequeue()` 在流选择过程中调用 CoDel 逻辑。单独装 FQ-CoDel 无法指定一个低于物理速率的总带宽。

用[共用实验](../labs/traffic-control/README.md)依次做低速探测和有负载的 TBF 对照。**预期结果**为有负载时可能看到 `overlimits` 增加而 `drops` 仍为零。结合多次 `backlog` 快照和往返时间判断是否排队，最后恢复默认根队列。

## 5. 本章小结

速率决定能服务多少，调度决定先服务谁，AQM 决定何时反馈持续拥塞。三者需要在实际瓶颈处配合。

## 6. TODO

- [ ] 保持整形速率不变，比较 FIFO 和 FQ-CoDel 叶子下短流完成时间的分布。

## 7. 参考资料

- 协议规范 · [RFC 8289](https://www.rfc-editor.org/rfc/rfc8289.html)、[RFC 8290](https://www.rfc-editor.org/rfc/rfc8290.html)。
- 项目与工具 · [`tc-tbf.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-tbf.8?h=v6.1.0)、[`tc-htb.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-htb.8?h=v6.1.0)、[`tc-fq.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-fq.8?h=v6.1.0)、[`tc-fq_codel.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-fq_codel.8?h=v6.1.0)。
- Linux `v6.1.194` · [`net/sched/sch_tbf.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/sched/sch_tbf.c?h=v6.1.194#n274)、[`net/sched/sch_fq_codel.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/sched/sch_fq_codel.c?h=v6.1.194#n281)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](75-traffic-control-and-actions.md) · [下一章](77-dscp-ecn-cake-and-sqm.md)
