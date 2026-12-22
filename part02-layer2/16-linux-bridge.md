# 第 16 章 Linux Bridge 交换模型与端口管理

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0` 的 `ip-link(8)` 和 `bridge(8)`，IEEE 802.1Q-2022 项目说明。
> 实验状态：未验证。

## 1. 概述

把两对 [Veth](../part01-fundamentals/09-veth-dummy-loopback.md)的一端放进同一个网络命名空间，两台对端主机仍然各接一条独立链路。要让它们像接在同一台交换机上，需要把本端接口加入同一个 Linux 网桥（Linux Bridge），并让相关端口具备转发条件。

## 2. 网桥设备和桥端口

在交换节点 `mln-sw` 内，`pa`、`pb` 对应收发帧的端口，`br0` 管理它们的桥接关系，并向本机协议栈提供一个逻辑网络设备。帧从 `pa` 进入，桥可以选择 `pb` 作为出口，也可以将它交给 `br0` 的本地接收路径。端口加入桥后仍保留各自的设备名、链路状态和计数，两端口之间的转发不要求本机配置 IP 地址。

下图是对象关系示意图，端口之间能否互通还取决于 VLAN 和端口状态。

```mermaid
flowchart TB
    H["交换节点的本机协议栈"] --- BR["网桥设备 br0"]
    BR --- P["桥端口 pa"] --- A["主机 A 的 a0"]
    BR --- Q["桥端口 pb"] --- B["主机 B 的 b0"]
    BR --- R["桥端口 pc"] --- C["主机 C 的 c0"]
```

纯二层转发可以让 `br0` 和三个桥端口都不配置业务 IP。交换节点无需打开 `ip_forward`。若交换节点自己需要接入一个普通无标签网络，通常将该网段的地址配在 `br0`。启用 VLAN 过滤后还要安排本机的 VLAN 成员关系，见[第 19 章](19-vlan-aware-bridge.md)。

## 3. 一帧可能有几条去路

| 帧从哪里来、要去哪里 | 网桥如何处理 | 观察位置 |
| --- | --- | --- |
| A 经 `pa` 到 B | 入口检查通过并查到 B 在 `pb` 后，再检查 `pb` 是否允许发出 | `pa` 入站、`pb` 出站 |
| A 到交换节点本机 | 目的命中网桥的本地表项，进入 `br0` 的本地接收路径。本地 VLAN 资格仍影响交付 | `pa` 与 `br0` |
| 交换节点本机到 A | 本机协议栈从 `br0` 发帧，软件桥依据本地 VLAN 配置和目的地址选择出口 | `br0` 出站、`pa` 出站 |

同一帧也可以同时走两条路径。比如 A 的 ARP 广播可以从 `pb` 发出，同时网桥尝试交一个副本给本机。在本实验中 `br0` 自身没有 VLAN 10 的成员项，普通模式的本地副本不能通过该成员检查，端口间副本仍可按 `pa`、`pb` 的配置转发。

因此，在 `br0` 上抓到本机流量不能说明每一个桥端口都转发了它。要确认 A 到 B 的路径，应分别在 `pa` 和 `pb` 核对同一帧。抓包启用混杂模式还会影响交给本机的副本，参见[第 13 章](../part01-fundamentals/13-network-observation-and-packet-capture.md)。

### 两个目的端都在同一个桥端口后面

假设一个下游交换机经 `p1` 连到 Linux 网桥，A 和 B 都接在这个下游。桥曾从 `p1` 收到它们各自发出的帧，两个 FDB 表项自然都指向 `p1`。现在一份源为 A、目的为 B 的普通单播从 `p1` 进入，即使目的查表成功，普通转发仍要检查选中的出口是否就是入口。默认不会沿原端口折回；下游交换机本来就有机会在本段完成交付。

若端口后面是要求上游代为交换的接入结构，同口回送才有意义。Linux 的 hairpin 模式改变的是这个出口资格判断，VLAN 成员和端口状态仍要满足。可分别问“目的在哪个端口”和“允许从这个入口送到该端口吗”，这样能区分查不到位置与查到了却受转发约束。[Linux `v6.1.194` 的桥转发判定](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_forward.c?h=v6.1.194)

## 4. 用两个工具管理同一台网桥

`ip link` 负责设备创建、上下级关系和管理状态，`bridge` 展示或修改桥端口与转发表属性。下表使用实验中的设备名，变更操作由实验搭建块统一完成。

| 操作片段 | 作用或要核对的问题 |
| --- | --- |
| `ip link add name br0 type bridge` | 创建网桥设备，端口需要另行加入 |
| `ip link set dev pa master br0` | 在同一命名空间中建立从属关系，`pa` 的对端仍属于 A |
| `ip link set dev pa nomaster` | 让端口脱离网桥，保留接口。重新加入后需复查端口配置 |
| `ip link show master br0` | 哪些设备实际属于这台桥？ |
| `bridge -d link show dev pa` | 桥端口处于什么状态，学习、泛洪、回送等开关如何？ |

设备的管理状态 `UP` 表示接口已启用，载波状态（carrier）反映底层链路是否就绪，桥端口的 `forwarding` 表示端口状态允许转发。即使 Veth 两端都已启用，处于 `learning` 的端口也只能学习普通数据帧的源地址，尚不能转发这类数据。

设 A 和 B 其实接在 `pa` 后的同一台下游设备，网桥收到从 A 到 B 的一帧，查表发现出口就是 `pa`。默认不会将这一帧发回入口。开启回送模式（Hairpin）仅解除同口限制，帧还要满足 VLAN 和其他出口条件。端口隔离（`isolated`）约束同一桥上两个隔离端口之间的直接转发。隔离口与非隔离口之间仍按其他转发条件处理，不能从一个端口上的此标志推导整条 VLAN 的边界。

## 5. 内核源码索引

以下入口按 Linux `v6.1.194` 核对，详细数据路径留给[第 64 章](../part05-kernel-networking/64-bridge-and-vlan-internals.md)。

| 入口 | 核对点 |
| --- | --- |
| [`br_if.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_if.c?h=v6.1.194) | `br_add_if()` 注册收帧处理并建立主从关系，`br_del_if()` 解除端口关系 |
| [`br_input.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_input.c?h=v6.1.194)、[`br_device.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_device.c?h=v6.1.194) | `br_pass_frame_up()` 的本地接收与 `br_dev_xmit()` 的本机发送 |
| [`br_forward.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_forward.c?h=v6.1.194) | `should_deliver()` 综合检查原入端口、端口状态、VLAN 和端口隔离等条件 |

## 6. 基础实验

完成[共用实验](../labs/vlan-aware-bridge/README.md)的搭建和状态检查。在 `mln-sw` 中列出网桥下的设备，再到 A 中确认 `a0` 的归属。最后让 A 访问 B，比较 `pa` 的接收和 `pb` 的发送计数变化。

**预期结果**是 `br0` 下只有 `pa`、`pb`、`pc`，A 的 `a0` 不在其中。交换节点无需配置业务 IP 就能转发。计数可能包含其他协议流量，应结合抓包判断。**未验证**。按实验页清理四个命名空间。

## 7. 本章小结

先确认接口归属、主从关系和端口状态，再分析具体帧。本机收发和端口间转发可以共用一台网桥，观察位置各不相同。

## 8. TODO

- [ ] 在实验中对照 Veth 对端关闭前后的 carrier、端口状态和动态转发表变化。

## 9. 参考资料

- [IEEE 802.1Q-2022 项目说明](https://1.ieee802.org/maintenance/p802-1q-rev/)界定桥接网络与 VLAN 的范围。
- iproute2 `v6.1.0` [ip-link(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0) 与 [bridge(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/bridge.8?h=v6.1.0) 分别给出设备关系、端口状态和属性的配置接口。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](15-ethernet-and-layer2-forwarding.md) · [下一章](17-bridge-fdb.md)
