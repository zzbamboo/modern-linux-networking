# 第 26 章 ARP、NDP 与 Neighbor 子系统

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已核对地址解析、可达性确认和邻居计时器。
> 软件与文档版本：iproute2 `v6.1.0`，RFC 826、RFC 4861、RFC 4862。
> 实验状态：未验证。

## 1. 概述

A 能访问远端 B，`ip neigh` 却只列出网关。只要 B 在另一条链路上，这完全符合预期。以太网上每一跳都需要把**本跳的下一跳地址**解析为链路层地址。

## 2. 基本概念

| 对照项 | IPv4 地址解析协议（ARP） | IPv6 邻居发现协议（NDP） |
| --- | --- | --- |
| 承载 | 在以太网上用 EtherType `0x0806` 直接交付，不需要先知道对端 IP 包该怎样封装 | 邻居请求和通告是 ICMPv6，先由以太网识别 IPv6，再由 IPv6 分派给 ICMPv6 |
| 初次查询 | 广播 ARP Request，目标协议地址为下一跳 IPv4 地址 | 邻居请求（NS，135），通常发往目标的请求节点组播地址 |
| 常见回答 | ARP Reply，通常单播返回请求方 | 邻居通告（NA，136），普通地址解析中通常单播返回 |
| 其他职责 | 可用 ARP 报文探测 IPv4 地址冲突 | 还负责路由器发现、前缀发现、邻居不可达检测和重定向等 |

在 Linux 中，先确定网络命名空间和地址族，再用**设备与协议地址**查邻居映射。同一链路本地 IPv6 地址在两个设备上可以对应不同的邻居。网桥另用 MAC 与 VLAN 查转发端口，见[第 17 章](../part02-layer2/17-bridge-fdb.md)。

## 3. 工作原理

### 3.1 一份数据，两次独立的解析

以 A 经 R 访问 B 为例，假定没有代理应答，缓存为空。表内是待解析的地址。

| 发包位置 | IPv4 | IPv6 |
| --- | --- | --- |
| A 的 `a0` | R 的 `192.0.2.254` | R 的 `2001:db8:1::fe` |
| R 的 `r1` | B 的 `198.51.100.2` | B 的 `2001:db8:2::2` |

以左侧 IPv6 为例，取目标低 24 位 `00:00:fe`，拼到 `ff02::1:ff00:0/104` 得到 `ff02::1:ff00:fe`。在以太网上，目的 MAC 取 `33:33` 加组播地址低 32 位，即 `33:33:ff:00:00:fe`。多个地址可能共享这个组，接收者还需检查 NS 内完整的 Target Address。

初次解析、后续单播探测和重复地址检测（DAD）都可能使用 NS。看到源地址为 `::`、目标是本机准备启用的地址时，应优先考虑 DAD。邻居发现报文要求 IPv6 Hop Limit 为 255，具体接收检查见下方源码。

| 要解决的问题 | 报文中的判别依据 |
| --- | --- |
| 新建下一跳映射 | 普通 ARP Request 使用发送者的 IPv4 地址。普通 IPv6 NS 使用已配置的源地址，初次组播解析时在以太网上携带源链路层地址选项 |
| 验证已知映射还能否发送 | IPv6 可把 NS 单播给已知链路层地址的邻居。对照 IPv6 目的地址和 NA 的 Solicited 标志，可以区分首次解析与再次探测 |
| 探测准备使用的地址是否冲突 | IPv4 ARP Probe 的发送者协议地址为 `0.0.0.0`。IPv6 DAD 的 NS 源地址为 `::`，省去源链路层地址选项，目标字段为待检测地址 |

### 3.2 从状态判断是否还有可用映射

Linux 共用邻居子系统（Neighbor）用邻居不可达检测（NUD）状态描述解析与可达性。下图简化了常见动态条目的变化，省略管理配置、垃圾回收和部分确认分支。

```mermaid
flowchart LR
    I[INCOMPLETE] -->|解析得到确认| R[REACHABLE]
    I -->|重试耗尽| F[FAILED]
    R -->|确认过期且近期未用| S[STALE]
    I -->|取得映射但缺少确认| S
    S -->|再次发送| D[DELAY]
    R -->|确认过期但近期使用| D
    D -->|收到确认| R
    D -->|仍缺确认| P[PROBE]
    P -->|探测成功| R
    P -->|重试耗尽| F
```

- `INCOMPLETE` 尚缺映射，待发包可在有限队列中等待。解析成功后可以继续发送。
- `REACHABLE` 表示近期有可达性确认。`STALE` 仍有可用地址，可以先发包，再确认可达性。
- `DELAY` 留出等待确认的时间。进入 `PROBE` 后主动探测，仍可使用已有映射。
- `FAILED` 表示本轮解析或探测失败。后续流量可能触发新一轮尝试。静态的 `PERMANENT` 条目另行管理。

映射学习与可达性确认是两项状态。Linux 收到 ARP 请求后，可能从发送者字段更新已有条目，并标为 `STALE`。普通 IPv6 解析阶段收到符合条件、带 Solicited 标志的 NA，可以确认可达性。上层也能反馈正向可达性，例如确认新数据的 TCP ACK。邻居近期活跃时，未抓到第二轮 ARP 或 NS 仍可能有足够的确认。

### 3.3 两个接口上的同一个下一跳地址

R 的两条独立链路上各有一个 IPv6 路由器，链路本地地址都为 `fe80::1`。一次选路给出 `via fe80::1 dev lan0`。待解析的对象是 lan0 链路上的这个邻居，发出的 Neighbor Solicitation 也只在该链路寻找目标。即使 lan1 的邻居表里已有 `fe80::1` 和一个 MAC，也不能借它封装 lan0 的帧。

若把出口改成 lan1，同一个下一跳文本会对应另一个可达状态、另一个二层目的地址和另一组等待解析的包。观察链路本地地址时把区号或接口名一并记下；查询邻居表时按设备收窄。由此也能推导出，lan0 上的确认只延续 lan0 这条邻接关系，无法替代另一链路的探测。[RFC 4861 第 5.2 节](https://www.rfc-editor.org/rfc/rfc4861.html#section-5.2)

## 4. Linux 实现概览

在 A 内先用 `ip -6 route get 2001:db8:2::2` 得到 `via` 与 `dev`，再用 `ip -6 neigh show to 2001:db8:1::fe dev a0` 查该邻居。`ip monitor neigh` 适合观察短暂状态，单次快照容易错过 `INCOMPLETE`。

若只有请求没有回答，核对请求的目标地址、对端地址状态和二层连通性。若 A 已有网关映射，继续检查 R 的右侧。手工清空整张邻居表会丢失其他条目的诊断信息，实验仅清除指定邻居。

## 5. 内核源码索引

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`net/core/neighbour.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/neighbour.c?h=v6.1.194) | `__neigh_event_send()` 处理首次解析与过期项再次使用，`neigh_timer_handler()` 处理确认、探测与失败 |
| [`net/ipv4/arp.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/arp.c?h=v6.1.194) | `arp_solicit()` 发起查询，`arp_process()` 处理来包及邻居更新 |
| [`net/ipv6/ndisc.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ndisc.c?h=v6.1.194) | `ndisc_solicit()` 选择探测方式，`ndisc_rcv()` 检查跳数并分派到 `ndisc_recv_ns()`、`ndisc_recv_na()` 等处理函数 |

## 6. 基础实验

使用[双栈转发与故障定位实验](../labs/dual-stack-routing/README.md)步骤 A、B。先找出 A 的查询目标，再查 R 的右侧邻居表。可在另一终端运行 `sudo ip -n mln-left monitor neigh`，结束时先用 Ctrl+C 停止监听，再按实验页清理。

**预期结果**为 A 只需解析左侧网关就能向 B 发包，R 独立解析 B。后续请求可以复用条目，抓不到新的 ARP 或 NS 也属正常。验证状态为**未验证**。

## 7. 本章小结

查表选定下一跳后再找邻居。区分尚无映射、映射可用但等待确认、探测已失败三种情况，可以避免把 `STALE` 当成丢包证据。

## 8. TODO

- [ ] 在隔离环境同步记录邻居事件与线上探测，区分初次解析和过期后的再次确认。

## 9. 参考资料

- [RFC 826](https://www.rfc-editor.org/rfc/rfc826.html)、[RFC 5227](https://www.rfc-editor.org/rfc/rfc5227.html)、[RFC 4861 第 7 节](https://www.rfc-editor.org/rfc/rfc4861.html#section-7) 和 [RFC 4862 第 5.4 节](https://www.rfc-editor.org/rfc/rfc4862.html#section-5.4) 分别说明 ARP、IPv4 冲突探测、IPv6 地址解析与可达性检测、DAD。
- [RFC 4291 第 2.7.1 节](https://www.rfc-editor.org/rfc/rfc4291.html#section-2.7.1)、[RFC 2464 第 7 节](https://www.rfc-editor.org/rfc/rfc2464.html#section-7) 说明请求节点组播地址及以太网映射。
- iproute2 `v6.1.0` 的 [ip-neighbour(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-neighbour.8?h=v6.1.0) 和 [ip-monitor(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-monitor.8?h=v6.1.0) 说明状态名称和事件观察。

2026-12-14 初查，2026-12-21 复核。核对范围见[内核资料](../references/kernel.md)、[协议资料](../references/rfcs.md)和[项目资料](../references/projects.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](25-ipv6-addressing-and-extension-headers.md) · [下一章](27-icmp-and-icmpv6.md)
