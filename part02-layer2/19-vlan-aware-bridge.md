# 第 19 章 VLAN-aware Bridge 与局域网隔离

> 状态：V0.2 知识笔记初稿。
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

`pvid` 指定端口 VLAN 标识符（Port VLAN ID），解决入口无标签或只有优先级标签时的分类。`untagged` 决定某个 VLAN 从这个端口发出时是否去标签。一个端口只能有一个有效 PVID，却能是多个 VLAN 的成员。

## 3. 从一次 ARP 往返检查四个决定

1. **入口分类**。A 发来的 ARP 广播没有标签，在 `pa` 取得 PVID 10。若没有 PVID，这一帧会在入口被丢弃。
2. **学习与查表**。网桥在 VID 10 下学习 A 的 MAC。广播候选范围受成员表约束，`pc` 不属于 VLAN 10。
3. **出口封装**。`pb` 允许 VID 10 且没有对应的 `untagged` 标志，B 通过 `b0.10` 接收带标签链路上的请求。
4. **回程检查**。B 带 VID 10 从 `pb` 返回，入口按已有标签检查成员资格。查到 A 位于 `pa` 后，再按该口的 `untagged` 设置去标签发送。

一个常见错误是只在 `pa` 配置 `untagged`。这时 B 发来的 VLAN 10 流量仍可无标签发往 A，A 返回的无标签帧却缺少入口归属。反过来，只设 `pvid` 也不能保证 A 收到无标签帧。

## 4. Linux 配置中的三个边界

### 4.1 默认成员关系

启用 `vlan_filtering 1` 后，核对每个端口的实际成员表。Linux `v6.1.194` 初始化的默认 PVID 为 1，默认过滤协议为 `802.1Q`。仅添加 VID 10、20 可能留下原有的 VLAN 1 成员关系。共用实验建桥时指定 `vlan_default_pvid 0`，再逐口显式加入所需 VLAN。

对协议匹配、VID 非零的帧，入口检查该 VID 是否获准。`pvid untagged` 本身不禁止终端送来同一 VID 的带标签帧。若外层标签协议与 `vlan_protocol` 不同，基线软件网桥在本轮分类中保留原标签，按未携带本桥协议标签的情况查入口 PVID。没有 PVID 就丢弃。

### 4.2 网桥自身也可成为成员

`bridge vlan add dev pa vid 10 pvid untagged` 作用于桥端口。若还希望本机通过 `br0.10` 接入，需检查网桥本地成员关系，例如 `bridge vlan add dev br0 vid 10 self`，再在 `br0` 上建立对应的 VLAN 接口并配置地址。单独添加 `self` 不会创建接口或开启路由。

### 4.3 二层隔离与三层互访

A 发出的广播不到 C，不妨碍另设路由器在两个网段间转发 IP 包。双接入主机还可能因本机地址应答策略影响测试。因此实验用 C 独有的地址测试隔离，同时在 `pc` 抓包，不用 B 的另一个地址代替 C。跨网段访问控制见[第 39 章](../part04-linux-router/39-netfilter-packet-path.md)。

## 5. 内核源码索引

| Linux `v6.1.194` 入口 | 核对点 |
| --- | --- |
| [`net/bridge/Kconfig`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/Kconfig?h=v6.1.194) | `CONFIG_BRIDGE_VLAN_FILTERING` 对网桥和 `CONFIG_VLAN_8021Q` 的依赖 |
| [`br_vlan.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_vlan.c?h=v6.1.194) | `br_allowed_ingress()`、`__allowed_ingress()` 中的协议、PVID 和成员检查，`br_allowed_egress()` 与 `br_handle_vlan()` 的出口处理 |
| [`br_input.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_input.c?h=v6.1.194)、[`br_device.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_device.c?h=v6.1.194) | 端口收帧和本机经网桥发送时使用的 VLAN 表 |

## 6. 基础实验

按[实验页](../labs/vlan-aware-bridge/README.md)运行两组正向测试和一组隔离测试，再只移除 `pa` 的 PVID，保留 VID 10 成员和出口去标签标志，复测后恢复原配置。

**预期结果**是正常时 A、C 分别能与 B 的对应接口通信，A 对 C 的 ARP 广播不出 `pc`。故障期间即使 `pa` 仍显示 VID 10，A 的无标签请求也到不了 `pb`。**未验证**。按实验页恢复配置并清理。

## 7. 本章小结

按方向逐一确认入口归属、允许的出口和出口标签，再单独检查本机和三层路径。

## 8. TODO

- [ ] 记录仅缺 PVID 和仅缺出口去标签标志时的双向抓包差异。

## 9. 参考资料

- iproute2 `v6.1.0` [ip-link(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0) 的网桥全局属性和 [bridge(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/bridge.8?h=v6.1.0) 的 VLAN 对象。
- [IEEE 802.1Q-2022 项目说明](https://1.ieee802.org/maintenance/p802-1q-rev/)。内核阅读范围见[资料索引](../references/kernel.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](18-vlan-and-qinq.md) · [下一章](20-spanning-tree-and-loop-prevention.md)
