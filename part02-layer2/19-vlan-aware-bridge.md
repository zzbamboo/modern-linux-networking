# 第 19 章 VLAN-aware Bridge 与局域网隔离

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：IEEE 802.1Q-2022 项目说明、iproute2 `v6.1.0`。
> 实验状态：未验证。

## 1. 概述

A 和 C 都发无标签帧，B 用一条链路同时接入两个局域网。要求 A 和 C 各自能访问 B 的对应接口，同时收不到对方的广播。支持 VLAN 过滤的网桥（VLAN-aware Bridge）可以在一台桥上完成这些工作。

## 2. 先写端口表

下表是[本篇实验](../labs/vlan-aware-bridge/README.md)的目标配置。接入口（Access）面向无标签终端，干道口（Trunk）在这里承载两个带标签的 VLAN。这两个名称概括了多项配置。

| 桥端口 | 连接对象 | 允许的 VID | 无标签帧的入口归属 | 出口封装 |
| --- | --- | --- | --- | --- |
| `pa` | A 的 `a0` | 10 | 10 | 去掉 VLAN 10 标签 |
| `pb` | B 的 `b0` | 10、20 | 无，丢弃 | 两个 VLAN 都保留标签 |
| `pc` | C 的 `c0` | 20 | 20 | 去掉 VLAN 20 标签 |

`pvid` 指定端口 VLAN 标识符（Port VLAN ID），解决入口无标签或只有优先级标签时的分类。`untagged` 决定某个 VLAN 从这个端口发出时是否去标签。一个端口只能有一个有效 PVID，却能是多个 VLAN 的成员。两端都要独立决定自己的入口分类和出口封装。

## 3. 从一次 ARP 往返检查四个决定

1. **入口分类**。A 发来的 ARP 广播没有标签，在 `pa` 取得 PVID 10。若没有 PVID，这一帧会在入口被丢弃。
2. **学习与查表**。网桥在 VID 10 下学习 A 的 MAC。广播候选范围受成员表约束，`pc` 不属于 VLAN 10。
3. **出口封装**。`pb` 允许 VID 10 且没有对应的 `untagged` 标志，B 通过 `b0.10` 接收带标签链路上的请求。
4. **回程检查**。B 带 VID 10 从 `pb` 返回，入口按已有标签检查成员资格。查到 A 位于 `pa` 后，再按该口的 `untagged` 设置去标签发送。

保留三个端口的成员关系，每次只修改 `pa` 的一个标志。以下假定普通数据帧和其余转发条件均符合实验配置。

| `pa` 在 VID 10 的标志 | A 发来的无标签帧 | 已选定从 `pa` 发出的 VID 10 帧 |
| --- | --- | --- |
| `pvid untagged` | 归入 VID 10 | 无标签 |
| 只有 `untagged` | 无 PVID，入口丢弃 | 无标签 |
| 只有 `pvid` | 归入 VID 10 | 带 VID 10 标签，A 的普通无标签接口可能无法交给上层 |

`pa` 抓到 B 的标签帧和 A 的 IPv4 协议栈收到它是两项证据。仅缺 `untagged` 时，A 的 ARP 请求可先到 B，应答可带标签回到 `pa`。A 没有匹配的 VLAN 接口，普通接收路径把带非零 VID 的这帧标记为 `PACKET_OTHERHOST`，ARP 处理会跳过它。仅缺 PVID 时，请求在软件桥入口就停下，`pb` 看不到该帧。两者都可能表现为 A 的邻居解析失败。

### 错配干道的无标签业务会产生怎样的单向故障

设两座桥通过一条干道相连。左端把 VID 10 以无标签形式发出，而右端把无标签入口归入 PVID 20，两边也都允许各自对应的 VLAN。左侧 VID 10 的 ARP 请求能穿过链路，在右端却以 VID 20 学习和查找。此时接口计数增长、线上也有广播，而右侧 VID 10 的目标主机始终收不到。若 VID 20 有另一台主机应答，还可能形成跨域的错误交付。

把两端观察列成一行即可定位丢失的语义：左桥内部 VID 10 → 线上无标签 → 右桥内部 VID 20。修复时须让线上编码与两端分类约定一致，例如让该 VID 在两端都带标签。只修改右侧目标端口的出口去标签行为，并不能修正已经发生的入口分类。

## 4. Linux 配置中的三个边界

### 4.1 默认成员关系

启用 `vlan_filtering 1` 后，核对每个端口的实际成员表。Linux `v6.1.194` 初始化的默认 PVID 为 1，默认过滤协议为 `802.1Q`。仅添加 VID 10、20 可能留下原有的 VLAN 1 成员关系。共用实验建桥时指定 `vlan_default_pvid 0`，再逐口显式加入所需 VLAN。

对协议匹配、VID 非零的帧，入口检查该 VID 是否获准。`pvid untagged` 本身不禁止终端送来同一 VID 的带标签帧。若外层标签协议与 `vlan_protocol` 不同，基线软件网桥在本轮分类中保留原标签，按未携带本桥协议标签的情况查入口 PVID。没有 PVID 就丢弃。

例如，使用 `802.1Q` 的实验桥在 `pa` 收到普通 `0x8100`、VID 20 的数据帧，会因 `pa` 没有 VID 20 成员资格而丢弃。若改为同协议的优先级标签，VID 为 0，则按 PVID 得到 VID 10，分类时保留 TCI 中原有的优先级位。若收到外层为 `0x88a8` 的帧，桥不能把里面的数值直接用作本桥的 VLAN 分类。与设备选型和外层封装相关的判断可对照[第 18 章](18-vlan-and-qinq.md)。

### 4.2 网桥自身也可成为成员

`bridge vlan add dev pa vid 10 pvid untagged` 作用于桥端口。若还希望本机通过 `br0.10` 接入，先给网桥设备本身添加 VID 10，例如 `bridge vlan add dev br0 vid 10 self`，再在 `br0` 上建立对应的 VLAN 接口并配置地址。保留本地 VID 10 的标签，使收到的本机副本能够匹配 `br0.10`，发出的业务也能用同一个 VID 进入软件桥。端口之间能转发只需对应桥端口具有成员资格，本实验因此无需配置 `self`。

### 4.3 二层隔离与三层互访

A 发出的广播不到 C，不妨碍另设路由器在两个网段间转发 IP 包。双接入主机还可能因本机地址应答策略影响测试。因此实验用 C 独有的地址测试隔离，同时在 `pc` 抓包，不用 B 的另一个地址代替 C。跨网段访问控制见[第 39 章](../part04-linux-router/39-netfilter-packet-path.md)。

## 5. 内核源码索引

| Linux `v6.1.194` 入口 | 核对点 |
| --- | --- |
| [`net/bridge/Kconfig`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/Kconfig?h=v6.1.194) | `CONFIG_BRIDGE_VLAN_FILTERING` 对网桥和 `CONFIG_VLAN_8021Q` 的依赖 |
| [`br_vlan.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_vlan.c?h=v6.1.194) | `br_allowed_ingress()`、`__allowed_ingress()` 中的协议、PVID 和成员检查，`br_allowed_egress()` 与 `br_handle_vlan()` 的出口处理 |
| [`br_input.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_input.c?h=v6.1.194)、[`br_device.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_device.c?h=v6.1.194) | 端口收帧和本机经网桥发送时使用的 VLAN 表 |
| [`net/core/dev.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194)、[`net/ipv4/arp.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/arp.c?h=v6.1.194) | `__netif_receive_skb_core()` 处理未匹配 VLAN 接口的非零 VID，`arp_rcv()` 忽略 `PACKET_OTHERHOST` |

## 6. 基础实验

按[实验页](../labs/vlan-aware-bridge/README.md)运行两组正向测试和一组隔离测试。步骤 6 先只移除 `pa` 的 PVID，恢复后再按可选对照只移除出口去标签标志。

**预期结果**是正常时 A、C 分别能与 B 的对应接口通信，A 对 C 的 ARP 广播不出 `pc`。缺 PVID 时，即使 `pa` 仍显示 VID 10，A 的无标签请求也到不了 `pb`。缺出口去标签标志时，`pb` 可看到往返，`pa` 上的应答带 VID 10。**未验证**。按实验页恢复配置并清理。

## 7. 本章小结

PVID 决定无标签来帧在桥内属于哪个 VLAN，端口成员关系限制它可以去哪里，出口的 untagged 属性决定离开时如何编码。沿干道还需把对端入口分类接在这三步之后；两端 PVID 不一致，线上相同的无标签帧就可能进入不同的广播域。

## 8. TODO

- [ ] 记录仅缺 PVID 和仅缺出口去标签标志时的双向抓包差异。

## 9. 参考资料

- iproute2 `v6.1.0` [ip-link(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0) 的网桥全局属性和 [bridge(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/bridge.8?h=v6.1.0) 的 VLAN 对象。
- [IEEE 802.1Q-2022 项目说明](https://1.ieee802.org/maintenance/p802-1q-rev/)。内核阅读范围见[资料索引](../references/kernel.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](18-vlan-and-qinq.md) · [下一章](20-spanning-tree-and-loop-prevention.md)
