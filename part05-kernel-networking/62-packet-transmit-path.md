# 第 62 章 Linux 数据包发送路径

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：同版内核跟踪事件，实验工具沿用单跳转发实验。
> 实验状态：Linux 实验未验证。

## 1. 概述

R 已为报文选中 `r1`，为什么仍可能看不到网卡发送？从路由结果到驱动提交之间，要解决下一跳地址、发送队列、排队策略和设备能力。以下以普通 IPv4 单播经以太网输出为例。

## 2. 从下一跳到设备队列

1. `ip_finish_output2()` 根据路由找到下一跳邻居，调用 `neigh_output()`。有可用链路层头时可直接提交，地址未解析时可能先暂存原包并触发 ARP，见 [第 65 章](65-neighbor-state-machine.md)。
2. `dev_queue_xmit()` 进入 `__dev_queue_xmit()`。按配置可先经过 Netfilter 和流量控制的出口处理。若队列未提前指定，`netdev_core_pick_tx()` 选择设备发送队列，核心读取相应的排队规则（Qdisc）。
3. 有入队方法时进入 `__dev_xmit_skb()`，可能排队，也可能在满足条件时直接尝试发送。没有入队方法的设备走另一分支。[第 73 章](73-qdisc-internals.md)讨论调度与重排。
4. 真正提交前需要按设备能力检查报文，必要时软件分段、线性化或完成校验和。`dev_hard_start_xmit()` 可逐个处理一串 skb，经 `netdev_start_xmit()` 调用驱动的 `ndo_start_xmit`。

## 3. 同一条路径上有两种返回约定

| 边界 | 调用方能据此做什么 |
| --- | --- |
| 上层调用 `dev_queue_xmit()` | 无论返回值如何，传入的 skb 引用都已由下层消费。不能拿原指针直接重发 |
| 驱动返回 `NETDEV_TX_OK` | 驱动已接手 skb，负责后续释放。可能只是放入发送环 |
| 驱动返回 `NETDEV_TX_BUSY` | 驱动不得保留或释放该 skb，调度路径可处理未发送部分。正常驱动应提前停止拥塞子队列，资源恢复后唤醒 |

例如 Dummy 的 `dummy_xmit()` 更新统计并释放包，仍返回 `NETDEV_TX_OK`。真实网卡还要看描述符完成和对端证据。

## 4. 内核源码索引与参考资料

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`net/ipv4/ip_output.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_output.c?h=v6.1.194#n194)、[`include/net/neighbour.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/neighbour.h?h=v6.1.194#n536)、[`net/core/neighbour.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/neighbour.c?h=v6.1.194#n1548) | 邻居输出和缓存链路层头 |
| [`net/core/dev.c` 第 4318 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n4318)、[`net/core/dev.c` 第 3729 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n3729)、[`include/linux/netdevice.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/netdevice.h?h=v6.1.194#n4898) | 选队列、发送跟踪点和驱动回调 |
| [`net/sched/sch_generic.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/sched/sch_generic.c?h=v6.1.194#n356)、[`drivers/net/dummy.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/dummy.c?h=v6.1.194#n59)、[`Documentation/networking/driver.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/driver.rst?h=v6.1.194#n79) | 未发部分重排、虚拟设备消费和驱动约定 |

## 5. 基础验证

按[内核收发跟踪实验](../labs/kernel-tracing/README.md)的转发组，对照 `r1` 上的 `net_dev_queue`、`net_dev_start_xmit` 和 `net_dev_xmit`。再核对 B 的应答和 R 两侧抓包。

**预期结果**为正常转发时能看到出口提交活动。第一处事件在是否入队的判断之前，不能据它计算排队包数。后两处围绕驱动调用，时间差不包含完整的硬件发送过程。停止采集并按实验页清理。

## 6. 本章小结

路由选出方向，邻居准备二层信息，设备队列调度提交，驱动负责已接手的包。把返回值与它所属的接口放在一起读。

## 7. TODO

- [ ] 在同一拓扑对比无队列发送与启用排队规则后的事件次序，并检查是否发生重排。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](61-packet-receive-path.md) · [下一章](63-segmentation-and-checksum-offloads.md)
