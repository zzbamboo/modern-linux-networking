# 第 61 章 Linux 数据包接收路径

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：跟踪事件取自同版内核，iproute2 和抓包工具沿用单跳转发实验。
> 实验状态：Linux 实验未验证。

## 1. 概述

同一个 Echo 请求从 R 的 `r0` 进入，抓包程序看到了它，IPv4 协议栈就一定收到了吗？沿公共接收路径查找三个位置，分别确认初始设备、可能提前接管报文的处理程序和最终协议接收者。

## 2. 多种入口汇入公共接收代码

| 来源 | 典型入口 | 对观察的影响 |
| --- | --- | --- |
| `igb` 普通接收 | `eth_type_trans()` 识别以太网协议，驱动调用 `napi_gro_receive()` | 通用接收聚合（GRO）可能暂存多个段，随后批量上送 |
| Veth 对端 | `veth_forward_skb()` 根据条件进入 NAPI 或 `__netif_rx()` | 可经过每 CPU 的待处理队列（backlog），没有物理网卡的 DMA 完成 |
| 单包与批量接收 | 可分别进入 `__netif_receive_skb_one_core()` 和 `__netif_receive_skb_list_core()` | 都可调用 `__netif_receive_skb_core()`，最终交给协议的方式有别 |

接收包引导（Receive Packet Steering，RPS）还可把后续处理排到另一 CPU 的 backlog。分析一组事件时，不能只筛选最初处理队列的 CPU。

## 3. 在公共函数中标出分岔

以下按普通以太网收包时的相对顺序阅读。每一步先记下当前 `skb->dev`，再问处理者是让包继续、把它重新交给另一设备，还是已消费它。接收分派可以重复进入，抓包程序获得副本也不意味着原 skb 一定抵达 IP 层。

1. 记录初始设备 `orig_dev`。每轮用当前设备的接口号更新 `skb->skb_iif`，按需执行通用 XDP（eXpress Data Path）程序、把帧内 VLAN 标签转换成元数据。
2. 处理面向所有协议的接收者（`ptype_all`），其中可能有抓包套接字。随后可执行流量控制入口和 Netfilter 入口。抓包成功后，策略仍可能丢弃原包。
3. 若 `vlan_do_receive()` 匹配 VLAN 设备，可更换 `skb->dev` 并回到 `another_round`。设备的 `rx_handler` 可消费包、要求再走一轮或让它继续。[第 64 章](64-bridge-and-vlan-internals.md)以桥端口为例。
4. 按 `skb->protocol` 匹配协议处理者。普通 IPv4 单包可交给 `ip_rcv()`，列表路径可调用 `ip_list_rcv()`。最后一个处理者可由外层调用，不能只在公共函数内搜索直接调用。

`trace_netif_receive_skb()` 位于 `another_round` 之前，故一次函数内部重走不会自动产生第二条同名事件。

### 用一帧 VLAN 单播定位分派层次

取[二层实验](../labs/vlan-aware-bridge/README.md)中 B 接收的 VID 10 IPv4 单播。源设备为 `b0`。若标签仍在帧数据里，公共接收核心先把它移出首部并放入 VLAN 元数据。若设备已提供标签元数据，后续匹配同样使用标签协议和 VID。找到 `b0.10` 后，`skb->dev` 改为该逻辑设备，公共函数重新执行对应入口判断。当前接口号随之更新，`orig_dev` 仍记录最初的 `b0`。

| 只改变一项 | 在哪个边界看到差异 |
| --- | --- |
| VID 10 的标签和逻辑设备匹配 | 可以在 `b0.10` 的视角观察上送，继续按内层协议分派 |
| 标签仍为 VID 10，设备找不到该 VLAN 接口，且无其他处理程序接管 | 继续按当前设备处理。对普通未匹配的非零 VID，核心可标记 `PACKET_OTHERHOST`，IPv4 常规入口会丢弃该类包 |
| 入接口挂载了接管帧的桥处理程序 | 桥可能消费或另行上送该帧。入口事件只记录到达核心的设备，需结合[桥转发路径](64-bridge-and-vlan-internals.md)判断 |

列表入口按协议处理者和原设备整理可一起交付的 skb。有列表回调时，可能直接使用 `ip_list_rcv()`。观察单个 `ip_rcv()` 的命中情况时，要先排除批量交付这一分支。

### 为什么一次物理接收可以出现两次逻辑入口

考虑从带标签端口进入本机 VLAN 设备的一帧。驱动交给网络核心时，当前设备可能还是下层物理接口，VID 可能已由硬件放入元数据。VLAN 处理找到对应的上层逻辑设备后，可改变 skb 的当前设备并重新进入接收分派。随后看到的 IPv4 包属于上层 VLAN 设备的上下文，而网卡只接收过一次这份帧。

因此，统计“经过接收循环几次”与统计物理帧数口径不同。核对时保留初始设备、当前设备、VID 和上层包标识。若硬件未剥标签，早期观察可看到报文字节中的标签；若已剥离，就要结合元数据。缺少第二次逻辑入口时，检查该 VID 的接收归属和是否有桥等处理者接管，不能直接归因于网卡漏包。

## 4. 内核源码索引与参考资料

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [当前设备、VLAN 和接收处理程序](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n5449)、[列表分派](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n5704) | 接收核心各阶段的可见位置与处理单位 |
| [`drivers/net/veth.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/veth.c?h=v6.1.194#n289)、[`net/ethernet/eth.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ethernet/eth.c?h=v6.1.194#n155) | 虚拟对端分支、以太网协议识别 |
| [`net/core/gro.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/gro.c?h=v6.1.194#n697)、[`include/net/gro.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/gro.h?h=v6.1.194#n436) | 聚合入口和普通列表提交 |
| [`net/core/dev.c` 第 5449 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n5449)、[`net/core/dev.c` 第 5704 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n5704) | 公共接收、再入、协议匹配和列表交付 |
| [`net/ipv4/af_inet.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/af_inet.c?h=v6.1.194#n1957) | IPv4 单包与批量处理者 |

## 5. 基础验证

按[内核收发跟踪实验](../labs/kernel-tracing/README.md)分别采集发给 R 和经 R 转发的请求。先只看 `netif_receive_skb` 事件中的接口名，再与 R 两侧抓包对照。

**预期结果**为两种请求都能在 `r0` 观察到接收活动，但只有转发组应在 `r1` 出现对应的 Echo 请求。该事件没有 ICMP 序号，不能独自确认某一包完成了协议分派。按实验页清理独立跟踪实例和拓扑。

## 6. 本章小结

从最初设备追到当前设备，再查谁有权接管报文。入口事件只证明经过该位置，协议交付需要后续证据。

## 7. TODO

- [ ] 为同一 VLAN 帧记录物理口和逻辑口的观察差异，核对实际走单包还是列表分派。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](60-interrupts-softirqs-and-napi.md) · [下一章](62-packet-transmit-path.md)
