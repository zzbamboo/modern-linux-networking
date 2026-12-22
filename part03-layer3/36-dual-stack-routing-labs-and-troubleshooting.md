# 第 36 章 双栈三层网络综合实验与故障排查

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已复核本地交付、双栈转发和差错条件。
> 软件与文档版本：iproute2 `v6.1.0`、iputils 在线手册 20250605、tcpdump 在线手册。
> 实验状态：未验证。

## 1. 概述

同一台主机访问同一对端，IPv4 可以往返，IPv6 却一直超时。若 R 的两个接口都能看到 IPv6 请求，下一步优先看 B 有没有收到、能否回到 A。若 R 只在左侧看到请求，调查位置就要前移。

本章把前面的查表、邻居和差错处理串成一次可重复的双栈排查。所有命令、环境和清理步骤集中在[双栈转发与故障定位实验](../labs/dual-stack-routing/README.md)。

## 2. 明确观察点和成功条件

拓扑包含 A、R、B 三个网络命名空间，没有 NAT、网桥或隧道，A、B 都有去对侧网段的静态路由。下图按一次 Echo 的请求和应答给观察点编号。两侧应关联地址族、源目的、标识符和序号；转发时 MAC 与跳数会变，不能要求两份抓包逐字节相等。

```mermaid
flowchart LR
    A[A 的 a0] -->|1 请求| L[R 的 r0]
    L -->|2 转发| R[R 的 r1]
    R -->|3 请求送达| B[B 的 b0]
    B -->|4 应答| R
    R -->|5 转发| L
    L -->|6 应答送达| A
```

先在 R 的两个接口同时抓包。出现疑问再到 A 或 B 补证。对每个地址族，分别确认以下三件事。

1. A 能访问 R 左侧地址。该请求由 R 本机回答，只覆盖第一条链路。
2. A 发给 B 的同一请求先进入 `r0`，再从 `r1` 发出。两处 IP 地址对相同，二层地址改变，请求的 TTL 或 Hop Limit 少 1。
3. B 的应答从 `r1` 进入 R，再从 `r0` 发出，A 确认收到。返回包有自己的初始跳数，不能直接用 A 显示的应答 TTL 推算请求的变化。

## 3. 先复现查找，再确认报文

| 在哪里看 | 需要回答的问题 | 关联知识 |
| --- | --- | --- |
| A 的地址和路由 | 发往 B 用哪个源地址，走哪个网关？IPv6 地址是否已完成 DAD？ | [IPv4 前缀](24-ipv4-addressing-and-packet-processing.md)、[IPv6 地址选择](34-ipv6-ra-slaac-and-address-selection.md) |
| A 的邻居表 | A 能否在 `a0` 解析 R？目标应为网关地址 | [ARP 与 NDP](26-arp-ndp-and-neighbors.md) |
| R 的入站查询 | 使用真实源地址与 `iif r0` 时，目的为 B 的请求选哪个出口？两种地址族是否分别开启转发？ | [路由查找](29-linux-routing-model-and-fib.md)、[策略条件](31-policy-routing-and-fwmark.md) |
| R 的出口与 B | `r1` 是否解析出 B？B 的 `b0` 是否收到请求？B 发往 A 的路由是否存在？ | [下一跳](30-longest-prefix-match-and-nexthops.md) |
| R 的反向查询 | 交换源和目的并改用 `iif r1`，是否选回 `r0`？ | [转发对称性](32-ecmp-and-path-symmetry.md) |

`ip route get` 返回的是给定条件下的查找结果。它不会执行一遍真实业务经过的所有过滤、打标、邻居解析和线上发送。目的相同也应分别做 IPv4、IPv6 和正反向检查。

在本基线中，两种地址族的入站查询到达的位置不同。IPv4 入站查找会在普通单播分支检查入接口的转发许可。IPv6 带 `iif` 的查询只执行输入路由查找，实际转发收包路径以全局转发开关为前置条件。因此 IPv6 查询有出口时也要另查 R 的 `net.ipv6.conf.all.forwarding`。本地收发与转发的对照见[第 29 章](29-linux-routing-model-and-fib.md)和[第 38 章](../part04-linux-router/38-ip-forwarding-and-return-paths.md)。

在相同拓扑里，发给 R 的左侧地址和发给 B 的请求在 `r0` 上可具有相同的目的 MAC。R 判断是否继续转发时还要看 IP 目的地址。为每个探测保存地址族、IP 地址对、方向、Echo 标识符与序号，再到 `r1` 找相同的请求。若左侧只抓到 ARP 或 NS，说明还要先定位第一跳的地址解析。

## 4. 三次故障，三个不同的观察结果

### 4.1 跳数耗尽，R 主动报告

步骤 C 仅改变请求的 TTL 或 Hop Limit。若 `r0` 有原请求和 Time Exceeded，`r1` 没有对应请求，先把差错里引用的地址、标识符和序号与原请求对应起来。跳数为 1 足以访问直接相邻的 R，却不足以穿过 R。差错类型见[第 27 章](27-icmp-and-icmpv6.md)。

### 4.2 回程缺路，请求已经过 R

步骤 D 仅删除 B 返回 A 所在 IPv6 前缀的路由。即使 R 的右侧抓到请求，也只能说明 R 发出了它。到 B 检查 `b0` 收包，再从 B 查询 `2001:db8:1::1`。若查找失败，恢复这条路由并复测。

IPv4 作为对照仍能工作，有助于缩小范围。它无法替 IPv6 证明地址有效、NDP 正常或回程存在。

可以在 B 的 `b0` 区分两种现象。若看到请求而 B 查回 A 失败，问题落在本地应答的输出查找。若回程查表已选中右侧网关，但 `b0` 只有向网关发出的 NS，下一步查回程的邻居，而不是继续改前缀。若 `r1` 已看到 Echo Reply 进入 R，诊断点再移到 R 的反向转发路径。

### 4.3 超过出口 MTU，先分辨谁拒绝了发送

步骤 E 只降低 `r1` 的 MTU。若 1400 字节能过、1401 字节失败，先找 R 是否报告了下一跳 MTU，再看 A 是否记住了较小的路径 MTU。第一次失败可能有线上差错，后一次可能直接在 A 报错。换算方法见[第 28 章](28-fragmentation-pmtu-and-mss.md)。

对照 A 的两次超限探测。若第一份请求出现在 `r0`，同时看到差错引用同一次请求且报告 MTU 1400，就有 R 触发限制的证据。若第二次只有发送端的长度错误，`r0` 上没有原请求，结合 A 的普通路由查询检查是否已应用路径 MTU。恢复 `r1` 的 MTU 后，用小包确认基本往返。需要复现尚未学习 PMTU 的初始状态时，重建这套命名空间。

### 4.4 区分名字选择的地址族和真正发生故障的地址族

假设 `service.test` 同时返回 A 和 AAAA，客户端的一次请求成功。它可能只走了 IPv4，也可能先尝试 IPv6、等待一段时间后才从 IPv4 得到响应。服务日志中只有成功连接时，失败的那次尝试可能根本没有到达服务端。直接把这条记录当作“双栈都正常”，会漏掉某一族的去程或回程故障。

可先固定服务、端口及请求内容，分别使用两个确定的目标地址，记录客户端实际源地址、R 两侧的请求和应答、服务端接收结果。两条路径都成立后再恢复名称访问，比较解析结果与实际建连的地址。若仅固定 IPv6 时失败，优先沿 IPv6 的选路、邻居和跳数反馈追踪；若两族都可达而名称访问失败，检查解析视图或应用选择顺序更有区分力。

## 5. 现象不符合预期时

| 首个缺失的证据 | 下一项检查 |
| --- | --- |
| `r0` 连请求都没有 | 回 A 看本地发送错误、路由与邻居。确认抓包接口、地址族和过滤表达式 |
| `r0` 有请求，`r1` 无请求，也没见差错 | 查 R 的入站路由、转发开关、过滤计数与 `r1` 邻居。差错还可能受限速或回程影响 |
| `r1` 发出请求，未收到应答 | 在 B 抓包，核对本地交付、回显处理、回程路由与下一跳 |
| `r1` 收到应答，`r0` 没发出 | 在 R 按反向流量查询，查返回 A 的邻居、转发许可及过滤。IPv4 再查入接口的反向源地址校验 |
| `r0` 已发应答，A 仍超时 | 在 `a0` 核对目的 MAC、最终目的 IP、回显标识符和接收策略 |

如果实际环境有 VRF、策略表或多路径，先补齐[路由域](33-vrf.md)、标记与流量字段。组播另按[第 35 章](35-ip-multicast-routing.md)核对接收成员和上下游接口，不能直接照搬单播往返模型。

## 6. 综合实验与记录

依次完成[双栈转发与故障定位实验](../labs/dual-stack-routing/README.md)步骤 A—E。每次改变一个条件，故障恢复后先重复基线，再进入下一项。运行后可按下表为每个地址族、每次探测单独记录一行。

| 记录字段 | 应保存的内容 |
| --- | --- |
| 探测条件 | 地址族、源和目的、初始跳数、数据长度、是否禁止 IPv4 分片 |
| 报文关联 | 时间、方向、Echo 标识符与序号，差错包含的原始字段 |
| 观察位置 | R 左右侧分别有无请求和应答，必要时补 A、B 侧记录 |
| 判断与复核 | 第一个缺失位置、候选原因、只改了哪项、恢复后结果 |

**预期结果**为两种地址族先正常往返，随后分别观察到跳数耗尽、仅 IPv6 回程失败和双栈长度边界。抓包结束后按实验页清理三个空间。验证状态为**未验证**，未记录实测输出。

## 7. 本章小结

先固定一次探测，再把查表结果、双侧报文和回程证据对齐。有效的故障解释应能预测哪一侧缺少哪一个包，并能在恢复条件后重新得到正常往返。

## 8. TODO

- [ ] 在基线环境保存两种地址族的成对抓包与恢复记录，标明工具版本、接口 MTU 和观察位置。

## 9. 参考资料

- iproute2 `v6.1.0` 的 [ip-route(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0) 和 [ip-neighbour(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-neighbour.8?h=v6.1.0) 说明查找条件和邻居状态。
- iputils [ping(8)](https://man7.org/linux/man-pages/man8/ping.8.html)、[tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html) 和 Linux `v6.1.194` 的[IP 参数说明](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/ip-sysctl.rst?h=v6.1.194)用于核对探测、抓包与转发参数。
- 源码按问题回查[第 24 章](24-ipv4-addressing-and-packet-processing.md)的 IPv4 转发、[第 25 章](25-ipv6-addressing-and-extension-headers.md)的 IPv6 转发及[第 27 章](27-icmp-and-icmpv6.md)的差错生成。
- Linux `v6.1.194` 的 IPv6 入站查询与转发开关分别见 [`inet6_rtm_getroute()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/route.c?h=v6.1.194#n6072) 和 [`ip6_forward()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ip6_output.c?h=v6.1.194#n509)。

2026-12-14 初查，2026-12-21 复核。核对范围见[内核资料](../references/kernel.md)、[协议资料](../references/rfcs.md)和[项目资料](../references/projects.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](35-ip-multicast-routing.md) · [下一章](../part04-linux-router/37-linux-router-architecture.md)
