# 第 118 章 网络可观测性、统计指标与路径跟踪

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`，ethtool 与 tcpdump 在线手册，跟踪事件取 Linux `v6.1.194`。
> 实验状态：未验证。

## 1. 概述

同一秒里，网卡报告收到一批帧，应用只处理了其中一部分。要说明差额去了哪里，需要把采样范围、计数对象和关联条件写清。本章先给每个指标标出单位，再看如何从计数回到一条具体路径。

## 2. 为什么需要先校准口径

不同位置读到的数字单位、范围和含义都不同：网卡统计是端口级还是队列级、设备统计是累计还是差值、一个连接里有几次请求。不校准口径就相减，会得出「网卡收了 100、应用只处理 96」这种无法归因的差额。

## 3. 给每个指标标出单位

| 位置 | 读数 | 解释边界 |
| --- | --- | --- |
| 网卡与驱动 | `ethtool -S` 的队列、错误和缓冲统计 | 名称与统计范围随驱动变化，有些值是端口级 |
| 网络设备 | `ip -s -s link` 的包、字节、错误与丢弃 | 参考 `rtnl_link_stats64` 定义，注意接收漏包与协议栈丢弃 |
| 调度与规则 | `tc -s`、nftables 计数 | 只覆盖经过该实例、规则或实际卸载统计的包 |
| 连接与应用 | `ss -tin`、请求耗时与完成数 | 一个连接可有多次请求，一次请求也可重试 |

计算速率时，取同一对象累计读数的差值除以实际时间差；对象重建、计数器重置、回绕或采样漏失时，先将窗口标为不可比较。分位数必须附样本范围，不能把各节点的 P99 求平均当作全局 P99。

## 4. 从计数回到一条路径

同一 ICMP 请求可用标识符、序号、地址和方向关联；TCP 用连接和序号区间；代理用两段连接与请求编号；隧道增加内外两组键。经过[第 63 章](../part05-kernel-networking/63-segmentation-and-checksum-offloads.md)的分段或聚合后，不能要求各观察点的包数逐一相等。

主动探测便于固定输入，被动采集更接近真实业务。放进同一时间线之前，核对时钟、抓包程序自身丢包和跟踪缓冲覆盖。`kfree_skb` 事件包含释放位置与原因字段，还要结合上下文判断，单点缺少事件不能证明路径无损。

### 用同一批序号解释计数差

在双侧端口发送编号 1 至 100 的有限测试数据报。入口抓到全部、出口抓到 96 个、队列丢弃计数增加 4。此时先核对规则覆盖的是同一专用流与同一窗口、两侧抓包未丢失，以及缺号对应的方向。若出口的捕获程序本身报告漏捕 4 个，队列数字仍不能直接归因给这组报文。接收应用的序号比网卡累计计数更适合确认本次业务缺失。

对 TCP 可追踪序号区间与 ACK；对隧道可记录外层端点和内层测试标识。两主机的时间戳只有在时钟差及其误差已知时才能相减估计单向时延。

## 5. 局限

- **指标口径不统一**：驱动统计范围、端口级/队列级、累计/差值都要逐一确认。
- **采集器自身会丢**：抓包漏捕、跟踪缓冲溢出都可能造成假缺口。
- **分段/聚合改变包数**：不能要求各观察点包数相等。
- **时钟差未知则无法估单向时延**。

## 6. 基础验证

复用[内核收发跟踪实验](../labs/kernel-tracing/README.md)对照本地应答、正常转发与 TTL 耗尽。**预期结果**为正常转发请求可在两侧关联，TTL 耗尽没有对应的右侧请求，左侧可能出现差错包。本实验未运行。

## 7. 本章小结

先校准读数的范围、时间和单位，再用同一业务事件连接多个观察点。证据缺失时还要检查采集器自身。

## 8. TODO

- [ ] 补充接口重建和跟踪缓冲溢出时的无效窗口处理示例。

## 9. 参考资料

- 协议规范 · [RFC 7799](https://www.rfc-editor.org/rfc/rfc7799.html)。
- 项目与工具 · [`ip-link.8.in`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0)、[`ss.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ss.8?h=v6.1.0)、[ethtool(8)](https://man7.org/linux/man-pages/man8/ethtool.8.html)、[tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html)。
- Linux `v6.1.194` · [`Documentation/networking/statistics.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/statistics.rst?h=v6.1.194)、[`include/uapi/linux/if_link.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/if_link.h?h=v6.1.194)、[`include/trace/events/skb.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/trace/events/skb.h?h=v6.1.194#n24)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](117-dpdk-vpp-and-userspace-dataplanes.md) · [下一章](119-network-benchmarks-and-netem.md)
