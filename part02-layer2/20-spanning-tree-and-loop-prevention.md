# 第 20 章 STP、RSTP、MSTP 与二层环路防护

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：IEEE 802.1w、802.1s 项目说明，Cisco 的 RSTP、MSTP 技术说明，iproute2 `v6.1.0`。
> 实验状态：未验证。

## 1. 概述

三台交换机两两相连，看起来每条链路都有备用路径。若同一个 VLAN 中三条链路都双向转发，一次 ARP 广播就可能绕回出发点。普通以太网帧没有逐桥递减的跳数，桥接也不递减 IP 的 TTL。持续复制可能引起广播风暴，回来的副本还会让源 MAC 在不同端口间反复移动。

生成树协议（Spanning Tree Protocol，STP）的目标是保留物理冗余，在正常转发的数据路径上消除环路。链路故障后，再调整参与转发的端口。

## 2. 如何选出一棵树

网桥交换桥协议数据单元（Bridge Protocol Data Unit，BPDU），通告它认为的根、到根的路径开销以及发送桥和端口的标识。经典 STP 可以从三个层次理解。

1. **选根桥**。比较桥标识，较小者优先。优先级相同时还要比较地址。
2. **各非根桥选根端口**。比较通往根的候选路径，先看根标识，再看加上本地入口开销后的总开销。平局时继续比较发送桥、发送端口，必要时还要比较本地接收端口的标识。
3. **每个网段选指定端口**。能在该段通告更优根路径的端口胜出。稳定后，根端口和指定端口承担转发，其他冗余方向受限。

以点到点三角形为例，假设三条边开销相等，桥标识依次为 R、X、Y，R 最小。X 和 Y 都选直连 R 的端口为根端口。在 X—Y 这条边上，两者到根的开销相同，X 的桥标识更小，X 侧成为指定端口，Y 侧阻塞。**阻塞一端就足以切断数据环路**。若 R—Y 断开，Y 可在重新收敛后经 X 到达 R。

也可以只改开销来改变主路径。假设两跳 R—X—Y 的每段开销均为 10，把 Y 侧直连 R 的端口开销设为 30。Y 收到 R 的 BPDU 后算出的直连总开销为 30，经 X 则为 20，所以 Y 改选面向 X 的口为根端口。此时 R 在 R—Y 链路上仍通告最优路径，Y 侧阻塞。这解释了为什么物理上直连根桥的端口也可能不转发数据。

## 3. 协议、角色和状态

| 协议 | 如何处理冗余 | 观察重点 |
| --- | --- | --- |
| 经典 STP | 依靠 BPDU 和计时器逐步开放转发 | 根桥、路径开销、监听与学习阶段 |
| 快速生成树（RSTP） | 在合格的点到点链路上使用提议与同意，让下游先同步相关端口状态、切断潜在环路，再允许新链路快速转发；替代端口可保留另一条根路径 | 先看角色和握手条件，再判断是否仍受兼容模式计时影响 |
| 多生成树（MSTP） | 在同一区域内把多组 VLAN 映射到不同生成树实例（MSTI），让不同流量走不同的无环路径 | 区域名称、修订号、VLAN 到实例的映射，以及每个实例的端口状态 |

角色说明端口在树中的用途，状态说明它此刻能做什么。经典 STP 的阻塞（blocking）和监听（listening）阶段既不从普通数据帧学习源地址，也不转发这些帧。学习（learning）阶段可学习源地址，转发（forwarding）阶段才允许普通数据通过。RSTP 用丢弃（discarding）、学习和转发三种状态描述数据处理，替代端口是角色。

### 3.1 从链路恢复到业务恢复

经典 STP 的选路依据来自 BPDU。根路径变化后，端口即使已经有载波，也要等状态机允许转发。以内核 STP 默认配置为例，新选定的转发端口通常在监听和学习各停留一个转发延迟，默认每段为 15 秒。此外，失去邻桥的 BPDU 与底层直接报告链路断开，触发重新计算的时间可能不同。进入转发后，仍要确认学到的是新路径上的 MAC。拓扑变化会影响动态 FDB 的老化，见[第 17 章](17-bridge-fdb.md)。

RSTP 在双方支持快速协商的点到点链路上，可以先确保非边缘端口同步到安全状态，再回应提议，使新方向较快开放。已配置为边缘的终端口也可快速开启。混有仅支持经典 STP 的邻桥时，部分链路仍可能按兼容模式工作。比较收敛时，分别记录控制面看到的角色变化和首个成功往返的业务帧。

### 3.2 同一条线可以承载两棵树

在一个多生成树区域内，可令 VID 10 映射到实例 1、VID 20 映射到实例 2，为两者配置不同根路径。例如让实例 1 通过 R—X 和 R—Y，让实例 2 通过 R—X 和 X—Y。X—Y 在实例 1 有一侧丢弃、在实例 2 可以转发。这样的规划要求区域名称、修订号和 VLAN 到实例的映射一致。不同区域之间通过公共和内部生成树（CIST）衔接，不能从邻桥的实例编号直接推断本区域的路径。

### 3.3 为什么要在新路径上先学习再转发

仍以 R、X、Y 组成的三角形为例。若 Y 一旦听不到直连根桥的通告，就立即打开原先受限的端口，而邻桥仍使用旧拓扑，一份广播可能被复制并绕回。先让控制报文确定新的树，限制普通帧的通行，再在学习阶段根据新入口建立源位置，可以把拓扑计算与数据开放分开。等树稳定之后，最初的未知单播仍可能泛洪，范围已受无环拓扑约束。

可以按时间分别问三个问题。Y 什么时候发现旧根路径失效，新端口什么时候能承载普通帧，第一份发给目标 MAC 的单播什么时候送对？缩短发现时间只改变第一个时点。控制协议角色已切换而旧 FDB 尚未更新时，业务恢复仍可能较晚。判断收敛应选择能标识同一实例和 VLAN 的端口状态与业务帧。

## 4. Linux 6.1.194 中谁做决定

- **经典 STP**。新建 Linux Bridge 初始关闭 STP。设置 `stp_state 1` 时，初始网络命名空间会尝试调用 `/sbin/bridge-stp`。辅助程序成功时由用户空间接管，否则使用内核 STP。本篇实验的非初始命名空间跳过该辅助程序，走内核分支。
- **RSTP 和 MSTP**。部署时应单独确认负责协议计算的用户空间实现及其控制接口。`stp_state 1` 不能证明已启用 RSTP。基线内核能维护 VLAN 到 MSTI 的映射和实例端口状态，这与自动交换 MSTP 报文、计算整棵树是两项能力。所用 iproute2 `v6.1.0` 未提供 `bridge mst` 子命令。
- **边缘保护**。在内核经典 STP 路径中，`guard on` 可在收到符合该路径检查的 BPDU 后禁用端口。`root_block on` 限制端口成为根端口，其他合法角色仍由生成树决定。这两个开关分别保护终端边缘和根路径边界，效果取决于负责计算的协议实现。

## 5. 内核源码索引

| Linux `v6.1.194` 入口 | 核对点 |
| --- | --- |
| [`br_stp_if.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_stp_if.c?h=v6.1.194)、[`br_private.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_private.h?h=v6.1.194) | `br_stp_start()` 对命名空间、`BR_STP_PROG` 和控制模式的选择 |
| [`br_stp.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_stp.c?h=v6.1.194)、[`br_stp_timer.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_stp_timer.c?h=v6.1.194) | `br_should_become_root_port()`、指定端口选择、`br_port_state_selection()` 与转发延迟计时 |
| [`br_stp_bpdu.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_stp_bpdu.c?h=v6.1.194)、[`br_mst.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_mst.c?h=v6.1.194) | `br_stp_rcv()` 的协议版本和保护检查，`br_mst_vlan_set_msti()`、`br_mst_set_state()` 的映射与状态设置 |

## 6. 基础实验

按[共用实验](../labs/vlan-aware-bridge/README.md)最后的单桥观察步骤，在没有环路的拓扑中启用内核 STP，重新启用 `pc`，多次读取端口状态，待转发后复测 C 到 B。

**预期结果**是有载波的端口可能仍处于监听或学习阶段。比较 C 到 B 的首个成功往返与 `pc` 进入转发的时间。单桥拓扑只提供经典 STP 的端口过渡观测。**未验证**。按实验页恢复和清理。

## 7. 本章小结

判断环路要画出同一 VLAN 或实例的有效转发路径。看到阻塞端口时，先判断它是否正好切断了冗余路径，再检查根桥和开销是否符合规划。

## 8. TODO

- [ ] 记录基线环境的 BPDU、端口状态时间线与首次通信恢复时刻。
- [ ] 后续固定用户空间生成树实现的版本，再核对 RSTP 协商和 MSTI 状态下发。

## 9. 参考资料

- IEEE [802.1w](https://www.ieee802.org/1/pages/802.1w.html) 和 [802.1s](https://www.ieee802.org/1/pages/802.1s.html) 项目说明分别介绍快速重配置和多实例的设计目标。后续整合规范见 [IEEE 802.1Q-2022](https://1.ieee802.org/maintenance/p802-1q-rev/)。
- Cisco [RSTP](https://www.cisco.com/c/en/us/support/docs/lan-switching/spanning-tree-protocol/24062-146.html) 与 [MSTP](https://www.cisco.com/c/en/us/support/docs/lan-switching/spanning-tree-protocol/24248-147.html) 技术说明用于角色、握手和区域示例。
- iproute2 `v6.1.0` [bridge(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/bridge.8?h=v6.1.0) 的端口保护选项及 [`bridge/bridge.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/bridge/bridge.c?h=v6.1.0) 的命令入口。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](19-vlan-aware-bridge.md) · [下一章](21-multicast-snooping-and-mdb.md)
