# 第 21 章 二层组播、MDB 与 IGMP/MLD Snooping

> 状态：V0.3 技术原理已完善。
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

- 接收进程把组与接口加入 Socket 成员状态。主机在接口上汇总本地接收需求，按适用的 IGMP/MLD 版本和定时规则发送报告。新增第二个本地订阅者不等于链路上必然多一份独立报告，只绑定 UDP 端口也不会发起入组。
- 查询器（Querier）发送查询（Query），让接收者报告仍然需要的组。主机离组、成员超时或新的报告都可能改变已有状态。
- 侦听网桥解析经过的控制报文，在组播数据库（Multicast Database，MDB）中维护组与成员端口的关系。连接组播路由器的端口也可能需要收到数据。
- 组播路由器负责跨三层网络转发，机制见[第 35 章](../part03-layer3/35-ip-multicast-routing.md)。网桥可以承担查询器角色，开启查询不会自动建立组播路由。

### 3.2 再看数据能去哪里

在 VLAN 10，若 `pa` 后面有多个接收者，只要还有一个需要该组，网桥就应保留通向它们的路径。一个主机离开时立即删掉整个端口的成员关系，可能误伤同口其他主机。启用快速离开（`fastleave`）前应确认下游结构。

按组订阅常记作 `(*,G)`，按源和组区分则记作 `(S,G)`。IGMPv3 和 MLDv2 能表达包含或排除特定源的需求。同一组的数据、查询和报告承担的任务不同，不能用一次报告的去向直接推断所有数据的出口。

例如，在支持源过滤的侦听配置中，A 可报告只需要从 B 的 `192.0.2.2` 发到 `239.1.2.3` 的数据，另一主机 D 报告接受这个组的所有发送源。B 发往该组时，A 和 D 都需要接收。把发送源换为同 VLAN 的另一地址，A 的端口不需要这一份，D 的端口仍需要。普通单播 FDB 即使已学到这两个发送方的位置，也无法描述这种接收需求。若 A、D 实际共享一个下游端口，网桥还要按端口汇总两者的需求。

### 3.3 最后一个接收者离开时，为什么可能还会转发

端口 `p2` 后面接一台下游交换机，主机 B、C 都加入组 G。桥从成员报告知道 G 在 `p2` 有接收者，但从一个端口表项无法推断后面恰有几台主机。若 B 离组就直接删去 `p2`，C 也会断流。查询者可发起针对该组的查询，在等待窗口内若 C 作出有效报告，桥就有理由继续向该端口复制。

反之，若该端口确实只接一个受控终端，快速离开可以缩短多余复制持续的时间，代价是依赖拓扑承诺。看故障时应区分主机已经更新本机接收过滤、桥仍保存出口成员关系以及查询时窗是否结束。即使抓到最后几份组播帧，还要检查应用是否实际收到。参见[第 35 章](../part03-layer3/35-ip-multicast-routing.md)的主机成员状态。

## 4. Linux 中有 MDB 项为何还可能泛洪

Linux `v6.1.194` 编入 `CONFIG_BRIDGE_IGMP_SNOOPING` 时，新桥初始化会启用组播侦听，初始桥侧 IGMP 版本为 2，支持 IPv6 时初始 MLD 版本为 1。侦听与主动查询分别由 `mcast_snooping` 和 `mcast_querier` 控制，后者默认关闭。主机实际发出的报告版本应看抓包。例如实验主机发出 IGMPv3 报告时，版本为 2 的桥仍可用报告中的组记录维护组级成员关系。桥侧设为 IGMPv3 或 MLDv2 时，数据查找会优先尝试匹配源和组，再尝试不带源的组项。

MDB 数据项按地址族、VID、组地址和可选的源地址区分。即使没打开 `mcast_vlan_snooping`，启用 VLAN 过滤的桥仍可在 MDB 中记录 VID。按 VLAN 启用侦听另有作用，可使查询器、路由器端口和计时器等状态按 VLAN 管理。

以编入侦听功能的软件桥接收普通 IPv4 组播数据为例，下表假定侦听开启、数据目的不在本地网络控制地址块 `224.0.0.0/24`，并暂时只关注端口间转发。

| MDB 与查询器状态 | 候选出口如何选 |
| --- | --- |
| MDB 命中，有有效查询器且已过等待期 | 按成员状态选择端口，也考虑组播路由器端口 |
| MDB 未命中，有有效查询器且已过等待期 | 这类 IPv4 数据可被标记为只送组播路由器端口，具体看该上下文是否有路由器口 |
| 没有有效查询器，或还在等待成员响应 | 进入普通组播泛洪路径，受出口 `mcast_flood`、VLAN 成员和端口状态约束 |

打开桥内建查询器后，可以在桥端口上观察查询和主机的应答。接收周期性外部查询也能维持查询器状态。等待成员响应这一阶段是为了给主机时间刷新记录，因此刚见到查询就读一次 MDB 或抓一个数据包，证据还不完整。IPv6 MLD 包含独立的查询器状态，使用内建查询器时还要确认桥能够选到可用于发送查询的 IPv6 源地址。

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

**预期结果**是报告到达后可在 VID 10 下找到对应 `pa` 的动态成员记录。退出时主机可能先清除本地成员关系，网桥还保留端口记录直到计时结束。当前拓扑可观测加入过程，验证选择性复制需要再有一个同 VLAN 的非成员端口。`pc` 属于 VLAN 20，已经在 VLAN 检查中被排除。**未验证**。关闭订阅进程后按实验页清理。

## 7. 本章小结

先核对主机是否加入正确接口，再沿报告、成员表、查询器、实际出口查到数据。单播 FDB 和组播 MDB 回答的是不同问题。

## 8. TODO

- [ ] 增加同 VLAN 的非成员观察口，比较有无查询器时组播数据的实际出口。
- [ ] 在 IPv6 环境中对照 MLD 报告、查询和成员过期。

## 9. 参考资料

- [RFC 1112](https://www.rfc-editor.org/rfc/rfc1112.html)、[RFC 2464](https://www.rfc-editor.org/rfc/rfc2464.html) 的以太网组地址映射和 [RFC 4541](https://www.rfc-editor.org/rfc/rfc4541.html) 的侦听交换机建议。
- [RFC 9776](https://www.rfc-editor.org/rfc/rfc9776.html) 与 [RFC 9777](https://datatracker.ietf.org/doc/html/rfc9777) 用于 IGMPv3、MLDv2 协议语义。基线内核的行为以上列源码为准。
- iproute2 `v6.1.0` [bridge(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/bridge.8?h=v6.1.0) 和 Linux [IP_ADD_MEMBERSHIP(2const)](https://man7.org/linux/man-pages/man2/IP_ADD_MEMBERSHIP.2const.html)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](20-spanning-tree-and-loop-prevention.md) · [下一章](22-bonding-and-lacp.md)
