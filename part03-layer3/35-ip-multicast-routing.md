# 第 35 章 IP 组播成员管理与组播路由基础

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已核对主机成员管理、组播转发缓存、入口检查和数据复制。
> 软件与文档版本：iproute2 `v6.1.0`，RFC 9776、RFC 9777、RFC 7761。
> 实验状态：未验证。

## 1. 概述

接收进程加入了 `239.1.2.3`，交换机的组播数据库也有对应端口，为什么另一网段的源仍然送不过来？沿途需要分别建立主机的接收状态、二层的端口状态和三层的组播转发状态。

## 2. 基本概念

组播（Multicast）使用组地址 G 表示一组接收者，源地址 S 标识发送者。IPv4 组播地址位于 `224.0.0.0/4`，IPv6 使用 `ff00::/8`。地址作用域和 TTL 或 Hop Limit 会限制传输范围，例如 `ff02::1` 的作用域值为 2，表示链路本地组播，不能转发到下一条链路。作用域由地址中的 4 位 Scope 字段决定，与相邻的组播标志位分别读取。

| 层次 | 记录什么 | 观察入口 |
| --- | --- | --- |
| 主机成员 | 哪个接口上有进程或协议需要接收某个组 | `ip maddr show dev a0`，还要核对接收进程的套接字 |
| 二层网桥 | 哪些端口对这个组感兴趣，可能还需区分 VLAN 和源 | `bridge mdb show`，见[第 21 章](../part02-layer2/21-multicast-snooping-and-mdb.md) |
| 三层路由器 | 某个源和组应从哪一侧进入，能复制到哪些出口 | `ip -4 mroute show`、`ip -6 mroute show` |

## 3. 工作原理

### 3.1 从套接字到链路上的成员报告

接收进程指定接口和组，若采用源过滤还须给出源集合。主机把同一接口上的接收需求汇总，对 IPv4 使用 IGMP，对 IPv6 使用 ICMPv6 承载的 MLD。查询和报告用来维护链路上的成员状态；路由器还需要独立的转发状态，才能把另一条链路上的源流量复制到这里。

IGMPv3 与 MLDv2 支持源过滤。对组 G，`INCLUDE {S1, S2}` 只接收列出的源，`EXCLUDE {S3}` 接收除 S3 外的源。`EXCLUDE {}` 表示接受任意源。主机会合并同一接口上的需求，某个进程退出后，另一个进程可能仍需要这个组。

例如同一接口上，一个套接字请求 `EXCLUDE {S1,S2}`，另一个请求 `INCLUDE {S2}`。接口汇总后可报告 `EXCLUDE {S1}`，这样链路仍保留第二个套接字所需的 S2。第一个套接字仍按自己的过滤条件处理，不会因接口报告的范围变大就接收 S2。若两个套接字都使用 INCLUDE，接口表达两者源列表的并集。

发送者可以向组地址发送数据而不加入该组。接收方还要满足 UDP 端口、套接字绑定和源过滤等条件。成员报告本身无法证明应用已经收到数据。

### 3.2 从最后一跳到跨网段的树

IGMP 和 MLD 描述本链路的接收需求。跨越多台路由器时，还要由静态配置或组播路由协议组织分发路径。例如协议无关组播稀疏模式（PIM-SM）可以围绕汇聚点（RP）建立共享树，再按需要建立特定源的树。

| 表达方式 | 含义 | 反向路径检查的参照 |
| --- | --- | --- |
| `(*,G)` | 组 G 的共享状态，不限定单个发送源 | 在 PIM-SM 的共享树上通常朝向 RP |
| `(S,G)` | 从源 S 发往组 G 的特定状态 | 在源树上通常朝向 S |

反向路径转发检查（RPF）用于判断组播数据是否从预期上游进入。假设一条 `(S,G)` 状态的上游是 `r0`，下游只有 `r1`、`r2`。从 `r0` 收到符合条件的数据后可以向两个出口各复制一份。从 `r1` 收到同一源组的数据时，不能按这条源树规则再次向下游扩散。

这里的上游由组播控制平面选定。它可以参考单播路由，也可能使用独立的组播路由信息。不要用[第 32 章](32-ecmp-and-path-symmetry.md)的 IPv4 单播 `rp_filter` 设置代替检查组播入口。

### 3.3 接收者只关心指定源时

任意源组播（Any-Source Multicast，ASM）允许应用先表达对组 G 的需求。在 PIM-SM 的 ASM 场景中，汇聚点有助于接收树找到发送源。源特定组播（Source-Specific Multicast，SSM）由接收者直接指定 `(S,G)`。例如对 IPv4 的 `232.1.2.3`，只申请接收 `198.51.100.2` 的流量，路由器据此朝 S 构建源树，无需借助 RP 发现发送者。源列表来自应用或业务控制面，IGMPv3 或 MLDv2 将需求通知本链路的组播路由器。

### 3.4 路由器为什么要先核对组播入接口

普通单播路由查目的，只选向前的一条路。组播可能要复制到多个分支。设源 S 的数据按既定树应从 `up0` 进入 R，出口集合为 `lan1` 和 `lan2`。匹配到 `(S,G)` 后还要核对父接口；若同一份流量从 `lan1` 绕回，仍盲目执行复制，就可能把副本再次送回树中。检查预期来向才能让复制遵循树的方向。

若路由调整后 S 实际改从 `up1` 抵达，而组播转发状态还指向 `up0`，两个 LAN 的成员报告可以完全正常，数据仍无法按原项向下游复制。诊断时把源、组、实际入接口、项中的父接口和出口集合并排看，然后再查末跳 VLAN 的 MDB。单播去 S 的可达性可以辅助解释来向选择，不能代替对组播项的核对。

## 4. Linux 实现概览

- IPv4 应用可通过 `IP_ADD_MEMBERSHIP` 申请加入。`ip maddr add` 只管理链路层组播地址，不能代替应用的 IP 加组请求。
- 普通单播转发开关无法独立建立组播转发缓存（Multicast Forwarding Cache，MFC）。Linux 需相应的组播路由支持，通常由用户空间路由程序设置组播接口及转发状态。
- 有组播路由控制程序和对应入口时，一个缺少缓存的源组数据流可以引发内核通知。控制程序根据拓扑和成员状态安装表项，内核再按输入接口、输出集合与跳数条件转发。等待安装期间可出现 `unresolved` 记录，缓存解析成功也需要在实际入口收到满足条件的数据。
- 用 `ip -4 -s mroute show` 和 `ip -6 -s mroute show` 核对源、组、入接口和出接口列表。对普通 `(S,G)` 路由，错误入接口计数增加时优先核对上游路径。包计数增加后，还要看出口抓包能否观察到实际复制。

## 5. 内核源码索引

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`net/ipv4/igmp.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/igmp.c?h=v6.1.194)、[`net/ipv6/mcast.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/mcast.c?h=v6.1.194) | `ip_mc_join_group()`、`ipv6_sock_mc_join()` 处理套接字加组，分别对照 `igmp_rcv()`、`igmp6_event_query()` |
| [`net/ipv4/ipmr.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ipmr.c?h=v6.1.194) | `MRT_ADD_MFC` 处理缓存配置，`ipmr_cache_unresolved()` 处理缺少缓存的情况，`ip_mr_input()` 与 `ip_mr_forward()` 处理查找、上游设备检查和复制 |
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
- SSM 的地址和订阅模型见 [RFC 4607](https://www.rfc-editor.org/rfc/rfc4607.html)。
- iproute2 `v6.1.0` 的 [ip-maddress(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-maddress.8?h=v6.1.0)、[ip-mroute(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-mroute.8?h=v6.1.0) 与 [`ip/ipmroute.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/ipmroute.c?h=v6.1.0) 说明链路层地址管理和缓存列举。

2026-12-14 初查，2026-12-21 复核。核对范围见[内核资料](../references/kernel.md)、[协议资料](../references/rfcs.md)和[项目资料](../references/projects.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](34-ipv6-ra-slaac-and-address-selection.md) · [下一章](36-dual-stack-routing-labs-and-troubleshooting.md)
