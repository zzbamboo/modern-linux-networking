# 第 28 章 IP 分片、路径 MTU 与 TCP MSS

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已核对分片、路径 MTU 更新与 TCP 探测入口。
> 软件与文档版本：iputils 在线手册 20250605，RFC 1191、RFC 8201、RFC 9293。
> 实验状态：未验证。

## 1. 概述

A 到 R 的接口 MTU 是 1500，R 到 B 的出口 MTU 是 1400。小包往返正常，为什么 `ping -4 -M do -s 1373` 可能失败？关键是把命令中的数据长度换算成路由器要转发的 IP 包长度。

## 2. 基本概念

| 名称 | 约束的对象 |
| --- | --- |
| 最大传输单元（MTU） | 在本章的普通以太网上，一次可承载的 IP 包长度，包含 IP 首部，不含以太网首部 |
| 路径 MTU（PMTU） | 给定方向和路径上各段 MTU 的最小值，回程可能不同 |
| 路径 MTU 发现（PMTUD） | 发送端结合本地出口及沿途反馈估计可用包长 |
| TCP 最大报文段长度（MSS） | 按 TCP 数据字节计量。SYN 中的 MSS 选项从通告方约束对端，两个方向可不同；发送端还须按当前路径 MTU 和实际首部长度决定本段能发多少数据 |

TCP 分段在发送端把字节流组织成段。IP 分片把一个数据报拆成多个 IP 片，接收端需要重组才能交付完整数据报。丢一个片就可能使整个数据报无法交付。

## 3. 工作原理

### 3.1 同一个瓶颈，三种处理

IPv4 的禁止分片标志（Don't Fragment，DF）约束途中能否分片。IPv6 基本首部没有这个标志。

| 输入条件 | R 的普通转发行为 | 发送端可以观察什么 |
| --- | --- | --- |
| IPv4，允许分片（DF 为 0） | 必要时可分片后转发 | 即使收到了应答，原包也可能已经分片 |
| IPv4，禁止分片（DF 为 1） | 丢弃超长包，向源端报告需要分片 | ICMP `3/4`，支持 RFC 1191 的设备可报告下一跳 MTU |
| IPv6 | 路由器不分片，丢弃超长包并报告 Packet Too Big | ICMPv6 `2/0` 带 MTU，源端可缩小报文或在源端分片 |

手算一个允许分片的 IPv4 包。总长 1500，首部 20，无选项，数据 1480。出口 MTU 为 1400，非末片数据长度要对齐 8 字节，最多容纳 `⌊(1400 − 20) / 8⌋ × 8 = 1376` 字节。

| 片 | 数据字节范围 | 数据长度 | 含首部总长 | 片偏移字段（单位 8 字节） | 后续还有分片（MF） |
| --- | --- | ---: | ---: | ---: | ---: |
| 第一片 | 0—1375 | 1376 | 1396 | 0 | 1 |
| 第二片 | 1376—1479 | 104 | 124 | 172 | 0 |

两片保留同一标识（Identification）。重组时还要区分源地址、目的地址和协议。片偏移按原始 IP 数据起点计算，有些抓包工具显示换算后的字节偏移 1376。只有首片从原数据报数据的字节 0 开始。看到后续片时，要用地址对、协议和标识关联首片才能取得传输层端口。RFC 6864 限定 IPv4 标识用于分片与重组，分析普通禁止分片的完整包时，不能靠 ID 推断报文的全局发送顺序。

### 3.2 从包长换算到 Echo 和 TCP 数据

假设不带 IP 选项、扩展首部或 TCP 选项。Echo 首部为 8 字节，TCP 固定首部为 20 字节。

| IP 包预算 | IPv4 Echo 数据 | IPv6 Echo 数据 | IPv4 TCP 数据 | IPv6 TCP 数据 |
| ---: | ---: | ---: | ---: | ---: |
| 1500 | 1472 | 1452 | 1460 | 1440 |
| 1400 | 1372 | 1352 | 1360 | 1340 |

开头的请求占 `20 + 8 + 1373 = 1401` 字节，超出 R 的出口 1 字节。这里 Echo 长度由 `ping -s` 指定，和 TCP MSS 无关。

按 MTU 推算通告 MSS 时扣除固定 IP 与 TCP 首部。发送端还要同时考虑对端通告、当前路径限制和实际首部开销。例如对端通告 1460，本方向 IPv4 PMTU 为 1400，若 TCP 选项占 12 字节，单段数据最多为 `1400 − 20 − 20 − 12 = 1348` 字节。握手时看到 1460 并不能证明路径可承载 1500 字节。

### 3.3 长度限制怎样反馈到源端

经典 PMTUD 依赖[第 27 章](27-icmp-and-icmpv6.md)的差错反馈。源端收到有效的过大报告后可降低估计值，后续发送可能在本机就受限。若大包被丢弃而差错无法返回，小包与 TCP 握手仍可能正常，传数据时却反复重传，形成 PMTU 黑洞。仅凭这种现象还不能排除其他丢包原因。

另一种做法是在分包层发送不同长度的探测，并用对端确认判断尺寸是否可用。已知小包能通过、较大的探测没有得到确认时，可以缩小候选范围后再试。探测也会遇到普通丢包，因此一次探测失败只能提供一个线索。TCP 的分包层探测、数据报传输的 DPLPMTUD 各有自己的确认机制。

### 3.4 用片偏移还原一个丢失区间

设普通 IPv4 包总长 2020，首部 20 字节、无选项，DF 清零，出口 MTU 为 1000。每片最多容纳 980 字节载荷，但非末片的数据长度须是 8 的倍数。若尽量装满，前两片各放 976，末片放 48。三个首部的片偏移字段值分别为 0、122、244，MF 位分别为 1、1、0，IP 总长度分别为 996、996、68。

若只收到首片和末片，接收端从末片可以知道原始载荷结束于 2000，从两片区间仍可看出 `[976,1952)` 的缺口。即便 UDP 首部已经在首片中，也无法交付这条完整数据报。若改为 DF 置位，路由器就没有上述分片选项，反馈路径决定源端能否得知瓶颈 MTU。这两个分支解释了丢一片与根本不能分片为何会有不同的线上证据。

## 4. Linux 实现概览

对照发送端 `ip route get` 的 MTU 信息、接口 MTU 和瓶颈两侧抓包。首次超限可能由 R 报告，重复发送可能由 A 直接拒绝。若只在发送主机看到大于 MTU 的 TCP 包，还要考虑[分段卸载](../part05-kernel-networking/63-segmentation-and-checksum-offloads.md)与抓包位置。

Linux 收到的 MTU 信息可能以有寿命的路由例外记录，影响下一次发送，接口本身的 MTU 保持原值。恢复中间链路的 MTU 后，发送端还可能暂时沿用较小估计。TCP 有 `net.ipv4.tcp_mtu_probing`，值为 0 时禁用，1 允许在检测到黑洞迹象时开启，2 从连接初始化起启用。这个参数作用于 TCP，与本章的 ICMP Echo 探测分别观察。

## 5. 内核源码索引

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`net/ipv4/ip_forward.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_forward.c?h=v6.1.194)、[`net/ipv4/ip_output.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_output.c?h=v6.1.194) | `ip_exceeds_mtu()` 的 DF 等条件，`ip_fragment()`、`ip_do_fragment()` 的输出分片路径 |
| [`net/ipv6/ip6_output.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ip6_output.c?h=v6.1.194)、[`net/ipv6/reassembly.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/reassembly.c?h=v6.1.194) | 对照 `ip6_forward()` 的过大报告与 `ipv6_frag_rcv()`、`ip6_frag_reasm()` 的收片重组 |
| [`net/ipv4/tcp_output.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_output.c?h=v6.1.194) | `tcp_mtu_to_mss()`、`tcp_sync_mss()` 和 `tcp_current_mss()` 如何考虑路径、接收方限制和首部长度变化 |
| IPv4 的 [`route.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/route.c?h=v6.1.194)、IPv6 的 [`route.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/route.c?h=v6.1.194)、[`tcp_timer.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_timer.c?h=v6.1.194) | `__ip_rt_update_pmtu()`、`__ip6_rt_update_pmtu()` 更新路径 MTU，`tcp_mtu_probing()` 处理重传时的 TCP 探测条件 |

## 6. 基础实验

按[双栈转发与故障定位实验](../labs/dual-stack-routing/README.md)步骤 A、B 建立正常往返，再执行步骤 E。记录各地址族恰好 1400 字节与多 1 字节时的现象，恢复 MTU 并清理。若做过步骤 D，先确认 IPv6 回程已经恢复。

**预期结果**为边界内可往返，首次超限且请求到达 R 时可见相应的长度差错。分片表与 TCP 数据上限是计算示例，本实验只探测 Echo。验证状态为**未验证**。

## 7. 本章小结

定位大包故障要统一长度口径。先确定单向瓶颈，再扣掉这一包实际携带的各层首部，并核对超限反馈到达了哪里。

## 8. TODO

- [ ] 对照首次超限与重复探测，记录源端路径 MTU 变化以及两次请求是否都到达 R。
- [ ] 另用允许分片的 IPv4 数据报核对片偏移、MF 和重组。

## 9. 参考资料

- [RFC 791 第 3.2 节](https://www.rfc-editor.org/rfc/rfc791.html#section-3.2)、[RFC 8200 第 4.5 节](https://www.rfc-editor.org/rfc/rfc8200.html#section-4.5) 说明分片与重组，[RFC 1191](https://www.rfc-editor.org/rfc/rfc1191.html)、[RFC 8201](https://www.rfc-editor.org/rfc/rfc8201.html) 说明两种路径 MTU 发现机制。
- IPv4 标识的语义见 [RFC 6864](https://www.rfc-editor.org/rfc/rfc6864.html)。分包层探测及 Linux TCP 参数见 [RFC 4821](https://www.rfc-editor.org/rfc/rfc4821.html)、[RFC 8899](https://www.rfc-editor.org/rfc/rfc8899.html) 和 Linux `v6.1.194` 的 [IP 参数说明](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/ip-sysctl.rst?h=v6.1.194)。
- [RFC 9293 第 3.7.1 节](https://www.rfc-editor.org/rfc/rfc9293.html#section-3.7.1) 和 [RFC 6691](https://www.rfc-editor.org/rfc/rfc6691.html) 说明 MSS 通告与实际发送长度。iputils [ping(8)](https://man7.org/linux/man-pages/man8/ping.8.html) 说明 `-M` 和 `-s`。

2026-12-14 初查，2026-12-21 复核。核对范围见[内核资料](../references/kernel.md)、[协议资料](../references/rfcs.md)和[项目资料](../references/projects.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](27-icmp-and-icmpv6.md) · [下一章](29-linux-routing-model-and-fib.md)
