# 第 120 章 网络丢包、TCP 重传与时延故障定位

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`，TCP 恢复参考 RFC 6298、8985，跟踪点取 Linux `v6.1.194`。
> 实验状态：未验证。

## 1. 概述

客户端说请求超时，发送端有 TCP 重传，路由器的出口丢弃计数也在增加。三条线索可能相关，也可能属于不同连接。先用同一时间窗、方向和 TCP 字节范围把它们连起来。本章看重传说明了什么，以及如何定位第一处不一致。

## 2. 为什么重传不能直接定位丢包

重传是发送端的恢复动作，不是丢包的位置。同一现象（发送端重传）可能来自正向缺口、回程 ACK 缺失或应用处理慢三种完全不同的原因。只看发送端会误判，必须用接收端缺口、反向确认、中间计数和故障撤销后的复测来缩小范围。

## 3. 重传说明了什么

发送端根据确认（ACK）、选择确认（SACK）和定时器判断哪些数据可能丢失。基于近期确认的丢包检测（RACK）利用「较晚发送的数据已被确认」这一证据，结合发送时间差与重排容忍窗口推断损失；确认长时间没有推进时还可能触发重传超时（RTO）。Linux 可从 `tcp_rack_mark_lost()` 读损失判定，从 `tcp_retransmit_skb()` 读重传尝试。

假设发送端发出序号区间 `[1001, 2001)` 和 `[2001, 3001)`，接收端累计确认停在 1001、却选择确认了后一区间，此时前段形成缺口；若原包只是迟到，重传可能多余；若接收端已经确认到 3001、发送端迟迟不见 ACK，则应把回程纳入观察。

## 4. 找到第一处不一致

| 证据 | 下一步 |
| --- | --- |
| 发送端看到数据，接收端没有 | 在中间设备两侧按序号范围对照，检查队列丢弃、物理错误和采集遗漏 |
| 接收端看到数据，发送端没有确认进展 | 核对接收端是否发 ACK、回程丢失与重排，检查通告窗口 |
| 满载 RTT 增大，空载恢复 | 对照 `backlog`、整形、网卡队列及反向 ACK 延迟，见[第 76 章](76-queueing-shaping-and-aqm.md) |
| 只有大报文或隧道业务超时 | 查双向 MTU、差错返回和 MSS，见[第 28 章](../part03-layer3/28-fragmentation-pmtu-and-mss.md)和[第 78 章](78-overlay-underlay-and-tunnel-forwarding.md) |
| 握手和传输正常，首字节仍慢 | 分解 DNS、连接池等待、TLS、后端排队及应用处理时间 |

`ss -tin` 反映连接状态，`tcp:tcp_retransmit_skb` 提供发送侧事件。主机抓包受 GRO、GSO 和捕获丢包影响；若中间有[第 82 章](82-proxy-architecture-and-tls.md)的 TCP 代理，两段序号空间不同，须改用请求编号关联。

### 同样出现超时的三条路径

| 假设 | A 端观察 | B 端和中间点的证据 |
| --- | --- | --- |
| 正向缺口 | 收到针对后段的 SACK，前段重传 | R 入口有前段，R 出口或 B 缺失 |
| 回程 ACK 缺失或长时间延后 | 已发数据迟迟未被累计确认，可能超时 | B 已收到前后两段，回程需查 ACK 是否离开 B、经过 R、到达 A |
| 应用处理慢 | TCP 已确认请求字节，首个回复迟到 | B 的读取、线程排队或上游调用迟滞 |

若仅个别 ACK 丢失，后续累计 ACK 仍可覆盖此前收到的字节。窗口通告为零时，也应检查接收应用是否及时消费。两端抓包时以字节区间而非包个数关联。

## 5. 局限

- **重传 ≠ 丢包位置**：是恢复动作，需多侧证据。
- **代理分段导致序号空间不同**：须改用请求编号关联。
- **抓包受 GRO/GSO 与捕获丢包影响**：字节区间比包个数更可靠。

## 6. 基础验证

按[分类与故障注入实验](../labs/traffic-control/README.md)分别比较只加延迟和只加随机丢弃的两轮，保留同一方向的两端抓包、队列增量和 TCP 发送端统计。**预期结果**为时延增加可以没有明显重传，丢弃发生时可按缺失区间查找恢复证据。本实验未运行。

## 7. 本章小结

重传是发送端的恢复动作。用接收端的缺口、反向确认、中间计数和故障撤销后的复测，才能缩小原因范围。

## 8. TODO

- [ ] 补充只有 ACK 方向受损和只有乱序的对照，核对误重传与应用完成时间。

## 9. 参考资料

- 协议规范 · [RFC 5681](https://www.rfc-editor.org/rfc/rfc5681.html)、[RFC 6298](https://www.rfc-editor.org/rfc/rfc6298.html)、[RFC 8985](https://www.rfc-editor.org/rfc/rfc8985.html)。
- 项目与工具 · [`ss.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ss.8?h=v6.1.0)、[tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html)。
- Linux `v6.1.194` · [`net/ipv4/tcp_recovery.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_recovery.c?h=v6.1.194#n95)、[`net/ipv4/tcp_output.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_output.c?h=v6.1.194#n3337)、[`include/trace/events/tcp.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/trace/events/tcp.h?h=v6.1.194#n98)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](119-network-benchmarks-and-netem.md) · [下一章](../part07-embedded-router/121-embedded-router-architecture-and-platforms.md)
