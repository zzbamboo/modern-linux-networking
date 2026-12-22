# 第 127 章 DSA 交换芯片驱动与 Bridge/VLAN 协同

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Linux `v6.1.194` 的 DSA 与 MT753x 驱动，iproute2 `v6.1.0`。
> 实验状态：未验证，未在硬件交换机上配置 VLAN。

## 1. 概述

为什么一颗交换芯片只接一个主机 MAC，Linux 却能分别配置 `lan0`、`lan1` 和 `wan`？分布式交换架构（DSA）把可管理的用户端口呈现为网络设备，同时保留交换芯片在内部直接转发的能力。本章看 DSA 如何把 Linux 的桥/VLAN 配置同步到芯片。

## 2. 定位与设计目标

交换芯片有一个 CPU 口、多个用户口，但只通过一个主机 MAC 与 SoC 相连。DSA 的设计目标是：让每个用户口在 Linux 里表现为一个独立 netdev（可用 `ip`、`bridge` 配置），同时让「同芯片内部」的转发尽量留在硬件交换矩阵里，不经过主机。

## 3. 软硬件分工与数据路径

### 区分三种端口

- 用户端口连接终端或上级网络。DSA 框架的 `dsa_slave_create()` 为用户端口建立对应设备。本版源码使用 `slave` 和 `master` 术语。
- CPU 口连接主机 MAC，主机侧网络设备承载多个用户端口和 CPU 之间的报文，通常不再为 CPU 口创建用户端口设备。
- 级联口连接交换芯片；单交换芯片的[第 122 章](122-router-soc-and-hardware-datapaths.md)示例不需要级联口。

在 MediaTek 的标签路径中，`mtk_tag_xmit()` 编入目标端口信息，`mtk_tag_rcv()` 解析来源并找到对应的用户设备。DSA 标签帮助主机识别交换端口，802.1Q 标签表示业务 VLAN，两者语义不同。

### 从桥配置追到芯片

假设 `lan0`、`lan1` 是 VLAN 10 接入口，`lan2` 属于 VLAN 20，网桥已启用 VLAN 过滤。端口入桥时关注 `dsa_port_bridge_join()`，VLAN 对象添加时查 `dsa_slave_vlan_add()`；芯片驱动通过交换操作表提供入桥、VLAN 和转发表回调。

| 配置 | 在 `mt7530.c` 中核对 | 容易出现的故障 |
| --- | --- | --- |
| 端口加入同一网桥 | `mt7530_port_bridge_join()` | 物理链路正常却不在同一转发域 |
| 启用 VLAN 过滤 | `mt7530_port_vlan_filtering()` | 端口成员与过滤状态不一致 |
| 入口默认 VLAN（PVID）与出口去标签 | `mt7530_port_vlan_add()` 分开处理两个标志 | 未标记入帧被分到错误网络，或终端收到带标签帧 |

## 4. 关键状态与生命周期

芯片上要同步的状态有三类：**桥成员关系**（哪些端口在同一转发域）、**VLAN 成员与 PVID/去标签标志**（入口归类和出口处理）、**转发表（FDB）**（目的 MAC 对应哪个端口）。它们由 Linux 配置驱动，经 DSA 框架下发给芯片。

### 用同一个 VID 验证三次交付

从 `lan0` 进入的未标记帧先归入 PVID 10。目的在同 VLAN 的 `lan1` 时，成员关系允许交付，出口按去标签方式发送；目的在 VLAN 20 时，二层查找不能跨越 VLAN，跨网访问应另经网关路由和策略；本机需要在 VLAN 10 回应时，则要匹配桥的本地成员与对应三层接口。

注意：网桥的 `self` 成员、主机 MAC、交换芯片 CPU 口分属不同对象，不应把三者都当作普通接入口配置。若两个终端可互访但都无法访问网关，先比较本地路径与同桥路径所需的成员关系。

## 5. 观测、调试与验证入口

先看[第 19 章](../part02-layer2/19-vlan-aware-bridge.md)的软件桥，再在样机的已配置测试口只读执行 `bridge link show`、`bridge vlan show` 和 `bridge fdb show`。让两个 VLAN 10 端点互访，第三个端点在 VLAN 20 观察测试广播，用同 VLAN 接收方作正对照。

**预期结果**是 VLAN 10 内可达，VLAN 20 端点收不到该二层广播。主机没有捕获到已知单播时，还要检查硬件转发。

## 6. 边界与失败模式

- **`self`/主机 MAC/CPU 口不是一回事**：本地网关参与 VLAN 时要单独配置桥的本地成员与三层接口。
- **带标签上联规则不同**：将 `lan1` 换成通往另一交换机的带标签上联时，出口应保留业务标签，不能用面板口接入规则替代。
- **CPU 口标签方式由驱动处理**：MT753x 驱动为 CPU 口选择的标签方式与面板口不同。

## 7. 基础验证

按[样机实验](../labs/router-validation/README.md)在已配置测试口只读执行 `bridge link show`、`bridge vlan show` 和 `bridge fdb show`，让两个 VLAN 10 端点互访、第三个端点在 VLAN 20 观察测试广播。结束抓包和测试流，恢复接线。本实验未验证。

## 8. 本章小结

DSA 让面板口成为 Linux 可配置的对象。控制路径能到达驱动，实际数据仍可能全程留在交换矩阵中。

## 9. TODO

- [ ] 在同一板上对照接入口和带标签上联，记录本地网关参与前后的端口成员变化。

## 10. 参考资料

- Linux `v6.1.194` · [`Documentation/networking/dsa/dsa.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/dsa/dsa.rst?h=v6.1.194)、[`net/dsa/dsa2.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/dsa/dsa2.c?h=v6.1.194#n609)、[`net/dsa/dsa.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/dsa/dsa.c?h=v6.1.194#n216)、[`net/dsa/tag_mtk.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/dsa/tag_mtk.c?h=v6.1.194#n21)、[`net/dsa/slave.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/dsa/slave.c?h=v6.1.194#n570)、[`drivers/net/dsa/mt7530.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/dsa/mt7530.c?h=v6.1.194#n1896)、[`drivers/net/dsa/mt7530.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/dsa/mt7530.c?h=v6.1.194#n3443)。
- Linux `v6.1.194` 入桥及属性同步 · [`net/dsa/port.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/dsa/port.c?h=v6.1.194#n479)。
- iproute2 `v6.1.0` · [`bridge.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/bridge.8?h=v6.1.0)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](126-phylib-phylink-and-link-management.md) · [下一章](128-switchdev-devlink-and-offload-state.md)
