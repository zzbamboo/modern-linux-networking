# 第 119 章 网络性能基准、流量生成与 netem 故障注入

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`，iperf3 3.22.2 在线手册，实际安装版本待记录。
> 实验状态：未验证。

## 1. 概述

两次测试都显示「速率提高」，一次增加了 TCP 并发，另一次缩小了 UDP 报文。若没有相同的计量层次、方向、包长和负载，这两项结果不能直接说明转发性能变化。本章看基准测试的条件与通过标准，以及 netem 如何注入故障。

## 2. 为什么需要先定测试条件

性能数字脱离条件就没有意义：连接数、拥塞控制、RTT、包长、方向、卸载状态都会改变结果。基准测试的核心是先声明测量对象和允许误差，再固定其余变量，否则「提高」无法归因。

## 3. 先写测试条件和通过标准

| 测试问题 | 固定条件 | 至少保留 |
| --- | --- | --- |
| 单流能否填满路径 | 连接数、拥塞控制、RTT、窗口与方向 | 收发两端有效吞吐、重传与 CPU |
| 每包处理能力如何 | 线上帧长、流数、队列和卸载 | 实际发送包率、接收包率、丢失与乱序 |
| 满载时交互是否受影响 | 同一背景负载和小请求模型 | 空载与负载时的中位数、尾部分位和失败数 |

有效吞吐用接收端交付的有效字节乘 8 再除以测量秒数。例如每报文有效载荷 1000 字节、每秒成功交付 10000 个，有效吞吐为 80 Mbit/s（尚未计协议和链路开销）。发送端目标速率、实际发出量与接收端交付量分别记录。

## 4. 生成流量与注入故障

iperf3 默认测试 TCP，`-u` 选择 UDP，`-b` 指定目标速率，`-R` 反向发送，`-P` 增加并行流。先确认生成器和接收端没有成为瓶颈；每组固定预热、测量时间与重复次数。

网络仿真器（netem）作为队列规则作用在指定设备发送方向：`netem_enqueue()` 处理损失判定和计划发送时刻，`netem_dequeue()` 在满足时间条件时交出报文。单侧出口加延迟通常只影响往返中的一段；队列容量、计时粒度与分段卸载都可能改变观测分布。

### 单向注入如何影响两个观察结果

在 A 经 R 到 B 的拓扑，仅给 R 的 `r1` 出口增加固定 30 ms：去程请求经过这一实例，回程的 R 出口是 `r0`，低负载探测的 RTT 预期增加约 30 ms；若两边出口各加 30 ms，才约增加 60 ms。

随机丢包按入队的数据对象判定：若带 GSO 的聚合对象在 netem 后才分段，一次丢弃可影响多个线上的段。需要逐包损失口径时，应核对相关卸载以及两侧抓包层次。iperf3 的 `-b` 作用于每个并行测试流，增大 `-P` 时要重新核对总供给速率。

## 5. 局限

- **命名空间实验不代表物理线速**。
- **GSO 与丢包口径耦合**：聚合对象被丢弃会影响多个段，需核对卸载。
- **`-P` 改变总供给**：`-b` 按流计算，并行流数变了总速率也变。
- **生成器可能成为瓶颈**：需先排除生成端与接收端的限制。

## 6. 基础验证

按[分类与故障注入实验](../labs/traffic-control/README.md)依次完成基线、整形、固定延迟和随机丢弃，每次只变一个条件，最后再测基线。**预期结果**为固定延迟改变 RTT，随机丢弃改变样本分布，短窗口损失比例可能偏离配置。本实验未运行。

## 7. 本章小结

先声明测量对象与允许误差，再校验流量生成能力和故障注入方向。报告中同时保留原始样本与恢复后的基线。

## 8. TODO

- [ ] 在两台物理端点间复测相同负载，记录 NUMA、队列、卸载与生成器 CPU 余量。

## 9. 参考资料

- 协议规范 · [RFC 7679](https://www.rfc-editor.org/rfc/rfc7679.html)、[RFC 7680](https://www.rfc-editor.org/rfc/rfc7680.html)、[RFC 3393](https://www.rfc-editor.org/rfc/rfc3393.html)。
- 项目与工具 · [iperf3 3.22.2 调用手册](https://software.es.net/iperf/invoking.html)、[`tc-netem.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-netem.8?h=v6.1.0)、[ping(8)](https://man7.org/linux/man-pages/man8/ping.8.html)、[tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html)。
- Linux `v6.1.194` · [`net/sched/sch_netem.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/sched/sch_netem.c?h=v6.1.194#n438)、[`net/sched/sch_netem.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/sched/sch_netem.c?h=v6.1.194#n691)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](118-network-observability.md) · [下一章](120-packet-loss-retransmission-and-latency.md)
