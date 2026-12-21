# 第 77 章 DSCP、ECN、CAKE 与路由器 SQM

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`，经典 ECN 按 RFC 3168。
> 实验状态：未验证。

## 1. 概述

家用路由器的以太网口比接入线路快，排队可能发生在上游设备。智能队列管理（Smart Queue Management，SQM）先让本地调度器有机会控制积压，再选择如何分配带宽和传递拥塞信号。

## 2. 同一个字节里的两种信息

IPv4 的区分服务字段和 IPv6 的流量类别中，高六位是区分服务代码点（DSCP），低两位用于显式拥塞通知（ECN）。例如 `0xba` 右移两位得到 46，低位 `10` 表示 ECT(0)。若拥塞节点把低位改成 `11`，字节变成 `0xbb`，DSCP 仍为 46。

- DSCP 用于在管理域内选择逐跳行为。边界可以按本地策略重标，来自访客网的高优先级声明需要审核。
- 经典 ECN 中，发送端用 ECT 表示报文支持标记。拥塞节点可标记 CE，接收端将拥塞反馈给发送端，后者调整发送。不能把不支持 ECN 的包直接改成 CE 来替代丢弃。

## 3. CAKE 如何放到瓶颈前

CAKE（Common Applications Kept Enhanced）集成整形、按服务类别分组、流或主机隔离与主动队列管理。`diffserv3` 分为批量、尽力而为和语音三组，`besteffort` 只用一组。`cake_select_tin()` 还处理有效的标记与优先级覆盖。`wash` 读取并清除包头中的 DSCP，保留 ECN。分类仍可使用已读取的 DSCP 值，外部标记因此仍可能影响队列选择。

| 方向 | 放置与校准 | 误差来源 |
| --- | --- | --- |
| 上传 | 在 WAN 出口把整形速率设在可持续速率以内 | PPPoE、VLAN 和物理层开销，接入速率波动 |
| 下载 | 可经[第 75 章](75-traffic-control-and-actions.md)的 IFB 限制交付，观察发送端是否响应 | 上游已排队的包、无拥塞响应的流量 |
| 多主机共享 | 结合方向选择源或目的主机隔离 | 地址转换会合并可见地址，`nat` 选项依赖可用的连接跟踪信息 |

### 线上长度和分类位置

设路由器通过 1 Gbit/s 以太网连接光猫，接入上行可持续速率约 20 Mbit/s。若整形也设为 20 Mbit/s，却只按 IP 字节记账，线上还需消耗封装与链路开销，排队仍可能先出现在光猫一侧。应以实测持续速率与接入类型校准，在固定应用负载下比较长包和短包。逐包开销相同时，短包的开销占比更大。

若 `diffserv3` 收到 DSCP 46 且为 ECT(0) 的包，没有标记或套接字优先级覆盖时，CAKE 仍按最初读取的 EF 选择语音组，`wash` 则令包头该字节变成 `0x02`。随后若 AQM 将其标为 CE，结果为 `0x03`。若不信任入口声明，应在进入实例前重标，或使用单组模式。接收端还要反馈 CE，发送端才有机会收敛。

下载侧 IFB 可以控制本地交付。只有当丢弃或拥塞信号使远端发送量下降时，才有机会缓解上游的长期积压。采样时将满载时延、各组服务量、丢弃和标记一起记录。

## 4. 基础验证

在已配置 CAKE 的隔离路由器上，用 `tc -s -d qdisc show dev wan0` 查看实例，设备名按实际替换。在相同总速率下对照一个上传流与两台客户端同时上传，记录各组字节、丢弃、ECN 标记和交互时延。**预期结果**为只有经过该实例的流量计入统计。若线路拥塞而计数不动，核对设备、方向与卸载。结束测试流即可，无配置变动。

## 5. 本章小结

先移到可控的瓶颈，再校准链路成本和分组策略。用负载下的时延与各组服务量检验效果。

## 6. TODO

- [ ] 用相同应用负载对照两种包长，评估链路开销估计对排队的影响。

## 7. 参考资料

- 协议规范 · [RFC 2474](https://www.rfc-editor.org/rfc/rfc2474.html)、[RFC 3168](https://www.rfc-editor.org/rfc/rfc3168.html)。
- 项目与工具 · [`tc-cake.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-cake.8?h=v6.1.0)。
- Linux `v6.1.194` · [`net/sched/sch_cake.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/sched/sch_cake.c?h=v6.1.194#n1669)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](76-queueing-shaping-and-aqm.md) · [下一章](78-overlay-underlay-and-tunnel-forwarding.md)
