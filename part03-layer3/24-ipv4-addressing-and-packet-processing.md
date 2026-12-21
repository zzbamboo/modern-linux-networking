# 第 24 章 IPv4 寻址、子网划分与报文处理

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已核对配址、本地交付、首部校验与普通单播转发。
> 软件与文档版本：iproute2 `v6.1.0`，RFC 791、RFC 4632、RFC 3021。
> 实验状态：未验证。

## 1. 概述

主机 A 配置了 `192.0.2.70/26`，要给 `192.0.2.130` 发送数据。两者前三个字节相同，A 会直接查询对方的 MAC 地址吗？

先按前缀算出直连范围，再查实际路由。若只有配址带来的直连路由，A 甚至没有到 `.130` 的路径。若还配置了经 `.65` 的默认路由，A 会在本链路上寻找 `.65`。

## 2. 基本概念

IPv4 地址长 32 位。无类别域间路由（CIDR）用 `/n` 表示高 n 位为前缀，掩码中相应位置为 1。接口地址记录本机使用哪个地址，路由前缀描述一组目的地址。

| 表达式 | 含义 |
| --- | --- |
| `192.0.2.70/26` | 地址为 `.70`，掩码为 `255.255.255.192`，余下 6 位 |
| `192.0.2.64/26` | 该地址所属前缀。低 6 位全为 0 |
| `192.0.2.127` | 该常规子网的定向广播地址，低 6 位全为 1 |
| `192.0.2.70/32` | 只覆盖一个地址的主机前缀 |
| `0.0.0.0/0` | 匹配任意 IPv4 目的地址的默认前缀 |

私有地址块为 `10.0.0.0/8`、`172.16.0.0/12` 和 `192.168.0.0/16`。本篇使用的 `192.0.2.0/24` 等来自文档专用地址块，实验只在隔离环境运行。

## 3. 工作原理

### 3.1 把一个 /24 等分为四段

再取 2 位作为前缀，可得 `2² = 4` 个 `/26`，每段有 `2⁶ = 64` 个地址。下表仅写 `192.0.2` 后的末字节。

| 网络前缀 | 常规主机范围 | 定向广播 |
| --- | --- | --- |
| `.0/26` | `.1—.62` | `.63` |
| `.64/26` | `.65—.126` | `.127` |
| `.128/26` | `.129—.190` | `.191` |
| `.192/26` | `.193—.254` | `.255` |

按位与可复核边界。`70 & 192 = 64`，`130 & 192 = 128`。若误配为 `/24`，A 可能会在错误的链路上反复查询 `.130`。此时先看路由，再看 ARP，见[第 26 章](26-arp-ndp-and-neighbors.md)。

常规子网的可分配地址数常按总数减二计算。支持 RFC 3021 的点到点链路可用 `/31` 两端地址，`/32` 则只标识一个地址。两种情况都不能套用减二公式。

### 3.2 不等长子网与路由汇总

假设一段 LAN 需要容纳 70 台设备，另一段需要 40 台，另留一条点到点链路。从 `192.0.2.0/24` 先分配最大的块，再划出较小的块。每块都从自身大小的整数倍开始。

| 用途 | 分配 | 地址边界 |
| --- | --- | --- |
| 70 台设备 | `192.0.2.0/25` | 128 个地址，常规可分配 126 个 |
| 40 台设备 | `192.0.2.128/26` | 64 个地址，常规可分配 62 个 |
| 点到点 | `192.0.2.192/31` | 两端分别使用 `.192` 和 `.193` |

若上游到这些子网都经过同一个汇聚点，可以考虑向上游发布一条 `192.0.2.0/24`。这会同时吸引发往尚未分配的 `.194—.255` 的流量。发布汇总的路由器需要为汇总范围内没有具体路径的目的地址提供终止处理，例如安装一条对应汇总前缀的丢弃路由，避免再经默认路由把包送回上游。

### 3.3 沿着一份请求读 IPv4 首部

| 字段 | 判断方法 |
| --- | --- |
| Version、首部长度（IHL） | 版本为 4。IHL 以 4 字节计，5 表示 20 字节，选项会增加首部长度 |
| 总长度（Total Length） | 包含 IPv4 首部及数据。总长 84、IHL 为 5 时，IP 数据为 64 字节，不计以太网首部和填充 |
| 区分服务与显式拥塞通知（DSCP、ECN） | 原服务类型字节的高 6 位用于区分服务，低 2 位用于拥塞通知，见[第 77 章](../part06-advanced-networking/77-dscp-ecn-cake-and-sqm.md) |
| 生存时间（TTL）、首部校验和 | 普通路由转发减少 TTL，并相应更新校验和。校验范围仅为 IPv4 首部 |
| 协议号（Protocol） | 1、6、17 分别表示 ICMP、TCP、UDP。分片仍保留协议号，非首片通常没有传输层首部 |
| 标识、标志、片偏移 | 判断分片及其在原数据报中的位置，见[第 28 章](28-fragmentation-pmtu-and-mss.md) |

设 A 经路由器 R 访问另一网段的主机 B。没有地址转换或隧道时，经过 R 的请求仍以 B 为 IP 目的地。网关地址来自本跳的查找结果，通常不出现在该请求的 IPv4 源或目的字段中。

若 A 发出的是 IHL 为 5、IP 总长为 84、TTL 为 8 的 Echo Request，且 R 可以直接转发这个长度，R 的出口仍会看到 84 字节的 IP 包。TTL 已变为 7，IPv4 首部校验和相应更新。若 R 收到的链路负载短于 IPv4 总长度字段，Linux 会在入站首部检查阶段丢掉截断的包。若长度足够且末尾有额外字节，会按 IP 总长裁剪后续处理范围。若抓包工具只保存了部分报文，先比较捕获长度和原始长度。

## 4. Linux 实现概览

在已启用的普通以太网接口上配置主 IPv4 地址，通常会产生本地地址路由和直连前缀路由。`noprefixroute`、手工路由和策略规则都可能改变按前缀推算的结果。

收到包后，IPv4 层先检查首部与长度。正常单播路径随后根据路由结果进入本地交付或转发。发往路由器自身地址的请求由本机处理，发往下一网段的请求还需要允许转发、出口可用并能完成下一跳解析。[第 29 章](29-linux-routing-model-and-fib.md)对照两类路由，[第 30 章](30-longest-prefix-match-and-nexthops.md)用相同的 `/26` 算法比较多条路由。

## 5. 内核源码索引

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`net/ipv4/fib_frontend.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_frontend.c?h=v6.1.194) | `fib_add_ifaddr()` 单独处理本地地址、前缀与广播路由，核对 `IFA_F_NOPREFIXROUTE` 分支 |
| [`net/ipv4/ip_input.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_input.c?h=v6.1.194) | `ip_rcv_core()` 检查版本、IHL、首部校验和与总长。`ip_local_deliver()` 处理本地交付前的重组需求 |
| [`net/ipv4/ip_forward.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_forward.c?h=v6.1.194)、[`include/net/ip.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/ip.h?h=v6.1.194) | `ip_forward()` 检查 TTL，`ip_decrease_ttl()` 递减 TTL 并增量更新校验和 |

## 6. 基础实验

按[双栈转发与故障定位实验](../labs/dual-stack-routing/README.md)的步骤 A、B 搭建、观察并按实验页清理。实验使用两个 `/24`。对照 A 访问 `192.0.2.254` 和 `198.51.100.2` 时的下一跳，再在 R 左右两侧逐字段比对同一个请求。

**预期结果**为两次请求在 A 发出时都交给 R 的左侧 MAC，只有后者经 R 转发，TTL 从 8 降到 7。验证状态为**未验证**。

## 7. 本章小结

掩码确定前缀边界，实际路由确定交付方式。读包时先用 IHL 和总长划出数据范围，再用 IP 地址、TTL 与两侧 MAC 判断是否经过转发。

## 8. TODO

- [ ] 在基线环境记录同一请求转发前后的 IHL、总长度、TTL 和校验和。

## 9. 参考资料

- [RFC 791 第 3.1 节](https://www.rfc-editor.org/rfc/rfc791.html#section-3.1)、[RFC 1812 第 5.3.1 节](https://www.rfc-editor.org/rfc/rfc1812.html#section-5.3.1) 说明首部与 TTL 处理。
- 区分服务与拥塞通知各占用的位见 [RFC 2474 第 3 节](https://www.rfc-editor.org/rfc/rfc2474.html#section-3)和 [RFC 3168 第 5 节](https://www.rfc-editor.org/rfc/rfc3168.html#section-5)。
- 前缀写法、汇总路由与地址范围见 [RFC 4632 第 3.1 节](https://www.rfc-editor.org/rfc/rfc4632.html#section-3.1)、[RFC 4632 第 5.1 节](https://www.rfc-editor.org/rfc/rfc4632.html#section-5.1)、[RFC 3021 第 2.1 节](https://www.rfc-editor.org/rfc/rfc3021.html#section-2.1)、[RFC 1918 第 3 节](https://www.rfc-editor.org/rfc/rfc1918.html#section-3)和 [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html)。
- iproute2 `v6.1.0` 的 [ip-address(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-address.8.in?h=v6.1.0) 说明地址和前缀路由选项。

2026-12-14 初查，2026-12-21 复核。核对范围见[内核资料](../references/kernel.md)、[协议资料](../references/rfcs.md)和[项目资料](../references/projects.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](../part02-layer2/23-layer2-labs-and-troubleshooting.md) · [下一章](25-ipv6-addressing-and-extension-headers.md)
