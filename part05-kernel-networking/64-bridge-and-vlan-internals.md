# 第 64 章 Linux Bridge 与 VLAN 内核实现

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`，桥配置与抓包沿用二层实验。
> 实验状态：Linux 实验未验证。

## 1. 概述

[第 19 章](../part02-layer2/19-vlan-aware-bridge.md)的干道端口 `pb` 同时承载 VLAN 10 和 20。B 的两个 VLAN 接口可以共用一个 MAC，桥怎样把返回帧交给正确的网络？跟踪时要保存入口端口、分类得到的 VLAN 标识（VID）和当前报文的设备。

## 2. 两种 VLAN 操作发生在哪里

| 对象 | 内核入口 | 解决的问题 |
| --- | --- | --- |
| 802.1Q 虚拟接口 | `vlan_do_receive()` | 按下层设备、标签协议和 VID 查找 VLAN 设备，匹配后可改变 `skb->dev` 并重新分派 |
| 软件网桥与端口 | `struct net_bridge`、`struct net_bridge_port` | 哪些接口属于同一网桥，端口处在哪种状态 |
| 桥 VLAN 成员 | `struct net_bridge_vlan_group` | 同一 VID 在不同端口可以有不同属性。入口用成员资格和 PVID 给帧归类，出口查本端口对该 VID 的成员与去标签要求 |
| 转发数据库（FDB） | `struct net_bridge_fdb_key`、`struct net_bridge_fdb_entry` | 在这座桥上按 MAC 和 VID 查找本地项或目的端口 |

主机要用 `b0.10` 终结 VLAN 10，与网桥允许 VLAN 10 从 `pb` 带标签通过，是两处独立配置。桥只做二层转发时，无需为每个过桥 VID 在桥上创建 IP 接口。

## 3. 以普通软件桥单播为例

1. 加入端口时，`br_if.c` 用 `netdev_rx_handler_register()` 注册接收处理程序。普通软件端口可走 `br_handle_frame()`。保留链路本地地址等帧另有分支。
2. 在 `br_handle_frame_finish()`，先用 `br_allowed_ingress()` 判定准入。开启 VLAN 过滤后，无标签帧要取得有效 PVID。允许学习时，`br_fdb_update()` 才按源 MAC 与 VID 学习。学习状态的端口可以更新表项而不转发普通数据。
3. 目的 MAC 与 VID 命中本地项时可向桥设备上送。普通远端命中项选定端口，未知单播只向符合条件的端口泛洪。是否还要本地接收另看标志。
4. `should_deliver()` 检查回送限制、端口状态和出口成员资格等。`br_handle_vlan()` 按目标端口属性处理标签。查到 FDB 仍可能在出口被拒绝。

### 同一 MAC 在不同 VID 下如何区分

在实验的 `pa` 收到 A 的无标签请求时，入口用 PVID 得到 VID 10。桥学习 A 的源 MAC 和 VID 10，查询目的时也带 VID 10。`pb` 是 VID 10 的带标签成员，转发副本保留对应标签。B 的 `b0.10` 按[接收路径](61-packet-receive-path.md)接手该帧。应答进入 `pb` 时已带标签，桥可在 VID 10 下学习 B。与此同时，B 用相同 MAC 在 VID 20 通信时创建独立的 FDB 项。

| 只改一个条件 | 变化发生的位置 |
| --- | --- |
| 从 `pa` 移除 PVID | 无标签输入无法取得有效 VID，在入口准入时停止，旧 FDB 项无法参与这次决定 |
| 保留 `pa` 的 PVID，仅移除出口 `untagged` | A 的请求仍可进桥。返回 A 的副本带 VID 10，未配置对应逻辑接口的 A 无法按原路径接收 |
| 查到目的 MAC 对应本地 FDB 项 | 该分支调用本地上送逻辑，仍要检查桥设备自身的 VLAN 条件 |

优先级标签中的 VID 0 也需要入口 PVID 才能归类。软件网桥为其补入 VID 时保留优先级（PCP）。这给出了另一个检查顺序，先看入口 VID 与成员表，再看 FDB 和出口封装。

### 一份广播为什么需要不同的出口表示

设软件桥在入口把无标签帧按 PVID 10 分类，随后需要向两个允许转发的成员复制。一个出口约定 VID 10 无标签，另一个要求带 802.1Q 标签。桥内部选择复制范围时用同一个 VID；真正向各出口提交帧时，却需要依据各自的成员属性决定标签呈现。若在识别第一个出口后就把“无标签”当作全局属性，另一端就会丢失分类信息。

复制还涉及 skb 的共享边界：多个候选可以共享底层数据，但某个出口特有的首部或元数据变更不能破坏其余副本。理解路径时分开追入口分类、出口集合及每个出口的表示。看到一侧带标签另一侧无标签完全可能是正确行为，判断标准是两边重新分类后是否都进入预定 VLAN。见[第 19 章](../part02-layer2/19-vlan-aware-bridge.md)。

## 4. 内核源码索引与参考资料

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`br_handle_vlan()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_vlan.c?h=v6.1.194#n473)、[入口分类](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_vlan.c?h=v6.1.194#n534) | 出口去标签、无标签与 VID 0 的处理 |
| [`net/8021q/vlan_core.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/8021q/vlan_core.c?h=v6.1.194#n10)、[`net/bridge/br_private.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_private.h?h=v6.1.194#n260) | VLAN 上层设备、FDB 键及端口结构 |
| [`net/bridge/br_if.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_if.c?h=v6.1.194#n630)、[`net/bridge/br_input.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_input.c?h=v6.1.194#n76)、[`net/bridge/br_fdb.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_fdb.c?h=v6.1.194#n852) | 注册、准入、学习与目的查找 |
| [`net/bridge/br_vlan.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_vlan.c?h=v6.1.194#n534)、[`net/bridge/br_forward.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_forward.c?h=v6.1.194#n21) | PVID、出口资格及标签处理 |

## 5. 基础验证

按[二层交换与 VLAN 隔离实验](../labs/vlan-aware-bridge/README.md)步骤 4 和 6 操作。先让 B 的两个 VLAN 接口分别通信，按 VID 查 B 的 MAC。再只撤掉 `pa` 的 PVID，保留其 VLAN 10 成员与无标签出口设置。按步骤强制重新解析邻居。

**预期结果**为正常时 B 的同一 MAC 可分别出现在两个 VID 下。撤销 PVID 后，`pa` 仍可抓到无标签请求，`pb` 缺少相应请求。此时先查入口分类，即使 FDB 尚有旧项也无济于事。恢复 PVID、重测并按实验页清理。

## 6. 本章小结

先确定帧属于哪个 VLAN，再用 MAC 和 VID 选端口，最后按出口属性决定能否发送及如何携带标签。

## 7. TODO

- [ ] 比较目的为桥本机、普通已知单播和未知单播时的本地副本与出端口集合。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](63-segmentation-and-checksum-offloads.md) · [下一章](65-neighbor-state-machine.md)
