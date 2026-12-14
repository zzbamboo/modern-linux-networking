# 第 35 章 IP 组播成员管理与组播路由基础

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`，RFC 9776、RFC 9777、RFC 7761。
> 实验状态：未验证。

## 1. 概述

接收进程加入了 `239.1.2.3`，交换机的组播数据库也有对应端口，为什么另一网段的源仍然送不过来？沿途需要分别建立主机的接收状态、二层的端口状态和三层的组播转发状态。

## 2. 基本概念

组播（Multicast）使用组地址 G 表示一组接收者，源地址 S 标识发送者。IPv4 组播地址位于 `224.0.0.0/4`，IPv6 使用 `ff00::/8`。地址作用域和 TTL 或 Hop Limit 会限制传输范围，例如 `ff02::/16` 中的链路本地组播不能经普通路由转发到下一条链路。

| 层次 | 记录什么 | 观察入口 |
| --- | --- | --- |
| 主机成员 | 哪个接口上有进程或协议需要接收某个组 | `ip maddr show dev a0`，还要核对接收进程的套接字 |
| 二层网桥 | 哪些端口对这个组感兴趣，可能还需区分 VLAN 和源 | `bridge mdb show`，见[第 21 章](../part02-layer2/21-multicast-snooping-and-mdb.md) |
| 三层路由器 | 某个源和组应从哪一侧进入，能复制到哪些出口 | `ip -4 mroute show`、`ip -6 mroute show` |

## 3. 工作原理

### 3.1 从套接字到链路上的成员报告

接收进程指定接口和组地址申请加入。IPv4 使用互联网组管理协议（IGMP），IPv6 使用由 ICMPv6 承载的组播侦听者发现（MLD）。路由器发送查询，主机报告成员状态。主机还可以在状态变化时主动报告。

IGMPv3 与 MLDv2 支持源过滤。对组 G，`INCLUDE {S1, S2}` 只接收列出的源，`EXCLUDE {S3}` 接收除 S3 外的源。`EXCLUDE {}` 表示接受任意源。主机会合并同一接口上的需求，某个进程退出后，另一个进程可能仍需要这个组。

发送者可以向组地址发送数据而不加入该组。接收方还要满足 UDP 端口、套接字绑定和源过滤等条件。成员报告本身无法证明应用已经收到数据。

### 3.2 从最后一跳到跨网段的树

IGMP 和 MLD 描述本链路的接收需求。跨越多台路由器时，还要由静态配置或组播路由协议组织分发路径。例如协议无关组播稀疏模式（PIM-SM）可以围绕汇聚点（RP）建立共享树，再按需要建立特定源的树。

| 表达方式 | 含义 | 反向路径检查的参照 |
| --- | --- | --- |
| `(*,G)` | 组 G 的共享状态，不限定单个发送源 | 在 PIM-SM 的共享树上通常朝向 RP |
| `(S,G)` | 从源 S 发往组 G 的特定状态 | 在源树上通常朝向 S |

反向路径转发检查（RPF）用于判断组播数据是否从预期上游进入。假设一条 `(S,G)` 状态的上游是 `r0`，下游只有 `r1`、`r2`。从 `r0` 收到符合条件的数据后可以向两个出口各复制一份。从 `r1` 收到同一源组的数据时，不能按这条源树规则再次向下游扩散。

这里的上游由组播控制平面选定。它可以参考单播路由，也可能使用独立的组播路由信息。不要用[第 32 章](32-ecmp-and-path-symmetry.md)的 IPv4 单播 `rp_filter` 设置代替检查组播入口。

## 4. Linux 实现概览

- IPv4 应用可通过 `IP_ADD_MEMBERSHIP` 申请加入。`ip maddr add` 只管理链路层组播地址，不能代替应用的 IP 加组请求。
- 普通单播转发开关无法独立建立组播转发缓存（Multicast Forwarding Cache，MFC）。Linux 需相应的组播路由支持，通常由用户空间路由程序设置组播接口及转发状态。
- `ip mroute show` 用于查看内核组播路由缓存。排查某一数据流时，对照源、组、入接口和出接口列表。还要在对应接口抓取数据包，区分控制报文、数据到达和实际复制。

## 5. 内核源码索引

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`net/ipv4/igmp.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/igmp.c?h=v6.1.194)、[`net/ipv6/mcast.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/mcast.c?h=v6.1.194) | `ip_mc_join_group()`、`ipv6_sock_mc_join()` 处理套接字加组，分别对照 `igmp_rcv()`、`igmp6_event_query()` |
| [`net/ipv4/ipmr.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ipmr.c?h=v6.1.194) | `MRT_ADD_MFC` 处理缓存配置，`ip_mr_input()` 与 `ip_mr_forward()` 处理查找、上游设备检查和复制 |
| [`net/ipv6/ip6mr.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ip6mr.c?h=v6.1.194) | 对照 `MRT6_ADD_MFC`、`ip6_mr_input()` 与 `ip6_mr_forward()` 的 IPv6 路径 |

## 6. 基础实验

复用[二层交换与 VLAN 隔离实验](../labs/vlan-aware-bridge/README.md)的拓扑和步骤 7。记录加入前、程序运行期间、退出后三个时点的 `a0` 组成员、IGMP 报告和网桥 MDB。不要重复启动加组程序。

若实验内核还启用了 `CONFIG_IP_MROUTE`，在程序运行期间于管理终端补查以下两处。

```sh
sudo ip -n mln-l2a -4 mroute show
sudo ip -n mln-sw -4 mroute show
```

**预期结果**为主机和网桥分别出现 `239.1.2.3` 的成员与端口信息。此拓扑没有组播路由程序，加组不会自动创建跨网段的 MFC。命令不受支持时记录为缺少条件，不能据此判定缓存为空。程序退出后按实验页清理。验证状态为**未验证**，本例未搭建 PIM 邻接或跨网段数据流。

## 7. 本章小结

沿接收方向分别查应用是否加入、交换设备是否知道端口、路由器是否接受上游并向下游复制。每种状态只回答其中一个问题。

## 8. TODO

- [ ] 在单独的组播路由拓扑核对 `(S,G)` 的入接口、出口集合、数据包计数及错误入口计数。

## 9. 参考资料

- [RFC 1112](https://www.rfc-editor.org/rfc/rfc1112.html)、[RFC 4291 第 2.7 节](https://www.rfc-editor.org/rfc/rfc4291.html#section-2.7) 说明主机组播模型及 IPv6 组播作用域。
- [RFC 9776](https://www.rfc-editor.org/rfc/rfc9776.html)、[RFC 9777](https://www.rfc-editor.org/rfc/rfc9777.html) 说明成员与源过滤，[RFC 7761](https://www.rfc-editor.org/rfc/rfc7761.html) 说明 PIM-SM 的分发树及 RPF。协议模型与具体内核实现分别核对。
- iproute2 `v6.1.0` 的 [ip-maddress(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-maddress.8?h=v6.1.0)、[ip-mroute(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-mroute.8?h=v6.1.0) 与 [`ip/ipmroute.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/ipmroute.c?h=v6.1.0) 说明链路层地址管理和缓存列举。

查阅日期为 2026-12-14。核对范围见[内核资料](../references/kernel.md)、[协议资料](../references/rfcs.md)和[项目资料](../references/projects.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](34-ipv6-ra-slaac-and-address-selection.md) · [下一章](36-dual-stack-routing-labs-and-troubleshooting.md)
