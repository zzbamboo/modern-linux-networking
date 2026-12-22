# 第 27 章 ICMP、ICMPv6 与网络差错处理

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已核对差错的发送限制、接收分派及 UDP 错误队列。
> 软件与文档版本：iputils 在线手册 20250605，Linux man-pages 6.20，RFC 792、RFC 1812、RFC 4443。
> 实验状态：未验证。

## 1. 概述

A 向 B 发送 Echo Request，却收到 R 的回应。要判断 B 是否可达，先看返回包的类型，再看它携带的是回显数据还是引发差错的原始报文。

## 2. 基本概念

互联网控制报文协议（ICMP）在 IPv4 中使用协议号 1。ICMPv6 使用下一首部编号 58。两者都用类型（Type）表明用途，用代码（Code）细分原因。下表每格均写成 `Type/Code`。

| 事件 | ICMPv4 | ICMPv6 | 如何解释 |
| --- | --- | --- | --- |
| 回显请求 / 应答 | `8/0`、`0/0` | `128/0`、`129/0` | 用标识符和序号配对 |
| 没有目的网络路由 | `3/0` | `1/0` | 转发节点可以报告无路由，也可能由发送端直接报告本地错误 |
| 目的端口不可达 | `3/3` | `1/4` | 例如 UDP 数据报到达主机，目标端口没有接收者 |
| 转发时跳数耗尽 | `11/0` | `3/0` | 从报告节点继续转发所需的跳数不足 |
| 分片重组超时 | `11/1` | `3/1` | 与转发时跳数耗尽同类型，代码不同 |
| 包太大，无法按原样转发 | `3/4` | `2/0` | IPv4 要求分片但 DF 置位，IPv6 为 Packet Too Big |

ICMPv6 还承载[邻居发现](26-arp-ndp-and-neighbors.md)与[路由器通告](34-ipv6-ra-slaac-and-address-selection.md)。只看 Echo 的行为，无法判断这些控制消息是否正常。

## 3. 工作原理

### 3.1 返回差错时有两层地址

假设 A 把发往 B 的请求 TTL 设为 1。R 收到后无法继续转发，丢弃该请求。若满足差错发送条件，R 另行生成 Time Exceeded 发往 A。下表是示意，假设 R 采用返回 A 的接口地址。

| 观察位置 | 源 → 目的 | 核对字段 |
| --- | --- | --- |
| 原请求 | `192.0.2.1 → 198.51.100.2` | TTL 为 1，Echo 标识符和序号 |
| 差错的外层 IP 首部 | `192.0.2.254 → 192.0.2.1` | 谁报告了问题、报告发给谁 |
| 差错内引用的原始包 | `192.0.2.1 → 198.51.100.2` | 原协议、地址对，以及可见的 Echo 标识符和序号 |

经典 ICMPv4 差错格式包含原 IP 首部和数据的前 8 字节，路由器可以引用更多。ICMPv6 尽量多带原包，同时让整个差错包不超过 IPv6 最小 MTU。遇到扩展首部或截断时，先确认引用部分足够长，再读传输层字段。

逐次增加初始跳数，就能把不同位置的超时报告用于路径观察。不同探测可能走不同路径，报告也可能不返回。某一跳没有回答，仍可能看到更远节点的回答。

### 3.2 为什么有时看不到差错

差错报文由报告者重新查路发回，也可能受到限速或过滤。协议还限制哪些输入可以触发差错，以免错误递归或一份广播引出多份应答。IPv4 路由器不对另一份 ICMP 差错、非首片或广播、组播目的包生成 ICMP 差错。IPv6 对组播目的也有限制，但 Packet Too Big 和指明特定未知选项的 Parameter Problem 有例外，保证发送端仍有机会获得必要反馈。

因此需要区分三种证据。收到 Echo Reply 说明这次回显完成，收到差错可以定位报告节点及原因，只有超时则需要更多观察点。

### 3.3 同一台路由器为什么既能应答，也能报错

A 以 TTL 1 发送两份普通 IPv4 Echo 请求。第一份目的为同一链路上 R 的本机地址，入站路由把它交给本地 ICMP 处理，R 可以生成 Echo Reply。第二份目的为 R 后面的 B，R 必须经过转发的跳数检查，不能把 TTL 用尽的包送出，可向 A 发送 Time Exceeded。两份返回都可能来自 R，只按来源统计“R 回包”会把两种现象合并。

细读返回内容即可区分。Echo Reply 带原 Echo 标识、序号和相应载荷；Time Exceeded 引用触发差错的包，外层目的为 A，引用部分的目的仍是 B。若过滤或限速使差错没能返回，A 只见超时。能推断的事实止于在当前观察点未得到反馈，不能据此断定 B 已经接到请求。见[第 14 章](../part01-fundamentals/14-packet-path-overview.md)。

## 4. Linux 实现概览

在 R 上同时抓入口和出口。若只在入口侧看到原请求和 R 生成的差错，检查跳数或[路径 MTU](28-fragmentation-pmtu-and-mss.md)。若原请求已从出口发出，继续检查 B 的接收与回程。若 A 在发送时就报告本地错误，先确认请求是否到过 R。

应用也可能通过套接字收到与原流量关联的错误。例如 B 收到发往无人监听端口的单播 UDP，且请求通过了接收策略，B 可向 A 返回 Port Unreachable。A 的 ICMP 处理读取引用部分的源、目的地址和 UDP 端口，尝试找到原发送套接字。应用若在相应地址族启用 `IP_RECVERR` 或 `IPV6_RECVERR`，可通过 `recvmsg(MSG_ERRQUEUE)` 读取扩展错误，区分本地错误、ICMPv4 和 ICMPv6。

应用收到的 `ECONNREFUSED` 属于套接字错误。抓包中的 Type、Code 和引用部分能进一步说明，报告来自远端 UDP 端口不可达，或路径中出现了其他差错。若引用长度不足以定位原套接字，线上抓到差错也不保证应用能收到它。

## 5. 内核源码索引

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`net/ipv4/ip_forward.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_forward.c?h=v6.1.194)、[`net/ipv6/ip6_output.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ip6_output.c?h=v6.1.194) | `ip_forward()` 与 `ip6_forward()` 中的跳数耗尽及出口过大分支 |
| [`net/ipv4/icmp.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/icmp.c?h=v6.1.194) | `__icmp_send()` 检查原报文类型和片偏移等条件。`icmp_rcv()` 处理入站 ICMP，结合 `icmp_unreach()` 阅读差错处理 |
| [`net/ipv6/icmp.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/icmp.c?h=v6.1.194) | `icmp6_send()` 检查发送条件，`icmpv6_rcv()` 分派消息，`icmpv6_notify()` 处理向上层传递的差错 |
| IPv4 的 [`udp.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/udp.c?h=v6.1.194)、IPv6 的 [`udp.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/udp.c?h=v6.1.194) | `__udp4_lib_err()`、`__udp6_lib_err()` 根据引用部分查找套接字，并在启用对应选项时调用错误队列入口 |
| [`include/uapi/linux/icmp.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/icmp.h?h=v6.1.194)、[`include/uapi/linux/icmpv6.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/icmpv6.h?h=v6.1.194) | 对照两套类型和代码常量，注意数字 3 在两种协议中的含义不同 |

## 6. 基础实验

按[双栈转发与故障定位实验](../labs/dual-stack-routing/README.md)步骤 A—C 操作。固定 A、B，先用初始跳数 8，再改成 1。按实验页停止抓包并清理。

**预期结果**为正常请求由 B 回答。跳数为 1 时两种请求都止于 R，分别收到 `11/0` 与 `3/0`。检查引用部分的目的地址仍为 B。验证状态为**未验证**。

## 7. 本章小结

读差错时先确认地址族、类型和代码，再将外层报告者与内层原流量对应起来。只有等待超时，无法推断丢包发生在哪一跳。

## 8. TODO

- [ ] 记录同一次探测的完整差错和被引用部分的实际长度，核对标识符、序号是否可见。

## 9. 参考资料

- [RFC 792](https://www.rfc-editor.org/rfc/rfc792.html)、[RFC 1812 第 4.3.2.3 节](https://www.rfc-editor.org/rfc/rfc1812.html#section-4.3.2.3)、[RFC 1812 第 4.3.2.7 节](https://www.rfc-editor.org/rfc/rfc1812.html#section-4.3.2.7) 说明 IPv4 差错内容与发送限制。
- [RFC 4443 第 2.4 节](https://www.rfc-editor.org/rfc/rfc4443.html#section-2.4)、[RFC 4443 第 3 节](https://www.rfc-editor.org/rfc/rfc4443.html#section-3)、[RFC 4443 第 4 节](https://www.rfc-editor.org/rfc/rfc4443.html#section-4) 说明 ICMPv6 差错处理、类型和回显。
- 套接字错误队列与接收标志见 [IP_RECVERR(2const)](https://man7.org/linux/man-pages/man2/IP_RECVERR.2const.html)、[IPV6_RECVERR(2const)](https://man7.org/linux/man-pages/man2/IPV6_RECVERR.2const.html) 和 [recvmsg(2)](https://man7.org/linux/man-pages/man2/recvmsg.2.html)。
- iputils [ping(8)](https://man7.org/linux/man-pages/man8/ping.8.html) 说明跳数、请求次数与超时参数。

2026-12-14 初查，2026-12-21 复核。核对范围见[内核资料](../references/kernel.md)、[协议资料](../references/rfcs.md)和[项目资料](../references/projects.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](26-arp-ndp-and-neighbors.md) · [下一章](28-fragmentation-pmtu-and-mss.md)
