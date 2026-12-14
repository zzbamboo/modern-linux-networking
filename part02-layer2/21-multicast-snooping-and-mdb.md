# 第 21 章 二层组播、MDB 与 IGMP/MLD Snooping

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：RFC 1112、2464、4541、9776、9777，iproute2 `v6.1.0`，Linux man-pages 6.20。
> 实验状态：未验证。

## 1. 概述

B 向一个组播地址发送数据。A 订阅了这个组，同一 VLAN 的其他终端没有订阅。网桥从帧的源 MAC 可以学到 B 在哪里，却无法从中得知谁想接收。二层组播侦听（Multicast Snooping）利用主机与组播路由器交换的成员管理报文补上这部分信息。

## 2. 一个组播 MAC 可能对应多个 IP 组

| 网络层 | 以太网目的地址映射 | 成员管理协议 |
| --- | --- | --- |
| IPv4 | 将组地址低 23 位放入 `01:00:5e:00:00:00` 的低 23 位 | 互联网组管理协议（IGMP） |
| IPv6 | `33:33` 后接组地址低 32 位 | 组播侦听者发现协议（MLD），使用 ICMPv6 |

例如 `239.1.2.3` 和 `239.129.2.3` 都映射为 `01:00:5e:01:02:03`。仅用目的 MAC 无法区分这两个组。排查 IP 组播时需要记录地址族、组地址、VLAN 和端口，启用源过滤时还要记录发送源。

## 3. 报告如何影响后面的数据

### 3.1 先区分四个参与者

- 接收主机通过 Socket 加入组，在相应接口发出成员报告（Report）。应用只绑定一个 UDP 端口不会自动完成订阅。
- 查询器（Querier）发送查询（Query），让接收者报告仍然需要的组。主机离组、成员超时或新的报告都可能改变已有状态。
- 侦听网桥解析经过的控制报文，在组播数据库（Multicast Database，MDB）中维护组与成员端口的关系。连接组播路由器的端口也可能需要收到数据。
- 组播路由器负责跨三层网络转发，机制见[第 35 章](../part03-layer3/35-ip-multicast-routing.md)。网桥可以承担查询器角色，开启查询不会自动建立组播路由。

### 3.2 再看数据能去哪里

在 VLAN 10，若 `pa` 后面有多个接收者，只要还有一个需要该组，网桥就应保留通向它们的路径。一个主机离开时立即删掉整个端口的成员关系，可能误伤同口其他主机。启用快速离开（`fastleave`）前应确认下游结构。

按组订阅常记作 `(*,G)`，按源和组区分则记作 `(S,G)`。IGMPv3 和 MLDv2 能表达包含或排除特定源的需求。同一组的数据、查询和报告承担的任务不同，不能用一次报告的去向直接推断所有数据的出口。

## 4. Linux 中有 MDB 项为何还可能泛洪

Linux `v6.1.194` 编入 `CONFIG_BRIDGE_IGMP_SNOOPING` 时，新桥初始化会启用组播侦听，初始桥侧 IGMP 版本为 2、MLD 版本为 1。侦听与主动查询分别由 `mcast_snooping` 和 `mcast_querier` 控制。主机实际发出的报告版本应看抓包。

以普通入站 IP 组播数据为例，省略保留组、控制报文和本机副本。网桥会查询 MDB，匹配后还要检查相应协议的查询器状态，包括等待计时。满足条件时可以按成员与组播路由器端口复制。未命中或查询器条件不满足时，可能进入普通组播泛洪路径，受 `mcast_flood`、VLAN 成员和端口状态约束。

| 观察点 | 可以确认什么 | 还缺什么证据 |
| --- | --- | --- |
| A 的 `ip maddr show dev a0` | 接口上的组地址 | 网桥是否收到报告 |
| 交换节点的 `bridge -d -s mdb show` | 成员端口、VID、计时及路由器端口信息 | 查询器和实际数据出口 |
| 成员口、同 VLAN 非成员口抓包 | 数据是否真的被选择性复制 | 主机 Socket 是否交付成功 |

## 5. 内核源码索引

| Linux `v6.1.194` 入口 | 核对点 |
| --- | --- |
| [`br_multicast.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_multicast.c?h=v6.1.194) | `br_multicast_ctx_init()`、`br_multicast_rcv()` 的 IPv4/IPv6 分派，`br_mdb_get()` 按组及可选源查找 |
| [`br_private.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_private.h?h=v6.1.194)、[`br_input.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_input.c?h=v6.1.194) | `br_multicast_querier_exists()` 和入站组播路径选择 |
| [`br_forward.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_forward.c?h=v6.1.194)、[`br_mdb.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_mdb.c?h=v6.1.194) | `br_multicast_flood()` 合并成员与路由器端口，`br_mdb_dump()` 返回表项 |

## 6. 基础实验

按[共用实验](../labs/vlan-aware-bridge/README.md)的组播步骤，让 A 通过 `IP_ADD_MEMBERSHIP` 加入 `239.1.2.3`，在加入前、持有 Socket 期间和关闭后分别观察 `pa` 的 IGMP 与桥上 MDB。

**预期结果**是报告到达后可在 VID 10 下找到对应 `pa` 的动态成员记录。退出时记录未必立即消失。**未验证**。实验没有同 VLAN 的第三个接收端，`pc` 属于 VLAN 20，不能拿它收不到数据来证明侦听剪枝有效。关闭订阅进程后按实验页清理。

## 7. 本章小结

先核对主机是否加入正确接口，再沿报告、成员表、查询器、实际出口查到数据。单播 FDB 和组播 MDB 回答的是不同问题。

## 8. TODO

- [ ] 增加同 VLAN 的非成员观察口，比较有无查询器时组播数据的实际出口。
- [ ] 在 IPv6 环境中对照 MLD 报告、查询和成员过期。

## 9. 参考资料

- [RFC 1112](https://www.rfc-editor.org/rfc/rfc1112.html)、[RFC 2464](https://www.rfc-editor.org/rfc/rfc2464.html) 的以太网组地址映射和 [RFC 4541](https://www.rfc-editor.org/rfc/rfc4541.html) 的侦听交换机建议。
- [RFC 9776](https://www.rfc-editor.org/rfc/rfc9776.html) 与 [RFC 9777](https://www.rfc-editor.org/rfc/rfc9777.html) 用于 IGMPv3、MLDv2 协议语义，不据此推定基线内核实现了全部要求。
- iproute2 `v6.1.0` [bridge(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/bridge.8?h=v6.1.0) 和 Linux [IP_ADD_MEMBERSHIP(2const)](https://man7.org/linux/man-pages/man2/IP_ADD_MEMBERSHIP.2const.html)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](20-spanning-tree-and-loop-prevention.md) · [下一章](22-bonding-and-lacp.md)
