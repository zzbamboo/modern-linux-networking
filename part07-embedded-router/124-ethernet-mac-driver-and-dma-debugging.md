# 第 124 章 Ethernet MAC 驱动与 DMA 收发调试

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Linux `v6.1.194` 的 `mtk_eth_soc`，iproute2 `v6.1.0` 和 ethtool 在线手册。
> 实验状态：已核对驱动分支，实板收发未验证。

## 1. 概述

在面板口观察到收包，应用却没收到数据。除了检查交换芯片有没有把帧交给主机，还要看 MAC 驱动是否取走了描述符、能否补回缓冲区，以及有没有把包交给协议栈。直接内存访问（DMA）和描述符环的通用原理见[第 59 章](../part05-kernel-networking/59-network-driver-dma-and-rings.md)。

## 2. 多个 MAC 能否独立启停

在 MediaTek 驱动中，`mtk_add_mac()` 为 MAC 准备网络设备。`mtk_open()` 先尝试连接链路管理对象，首次打开共享资源时启动 DMA、启用 NAPI 轮询和相关中断，后续打开会增加 `dma_refcnt`。`mtk_stop()` 也要考虑剩余使用者。

这解释了为什么重启一个接口不一定重建整个收发环。排查多个端口同时卡住时，应记录它们是否共享主机 MAC、DMA 或轮询上下文，避免按面板口数推断有几套队列。

## 3. 顺着描述符定位丢包

| 阶段 | 该版本的检查位置 | 可以区分的现象 |
| --- | --- | --- |
| 接收完成 | `mtk_rx_get_desc()` 检查 `RX_DMA_DONE` | 硬件尚未交还描述符，或软件尚未消费 |
| 普通接收分支 | `mtk_poll_rx()` 为替换缓冲做 DMA 映射，构造 `skb` | 映射失败会增加 `rx_dropped`，即使线侧没有校验错误 |
| 上送和补环 | 查 `napi_gro_receive()`、`release_desc` 和 `mtk_update_rx_cpu_idx()` | 已经处理的描述符数与成功上送包数可能不同 |
| 发送及回收 | `mtk_start_xmit()`、`mtk_tx_map()`、`mtk_poll_tx()` | 区分提交、停止队列和回收完成 |

例如发送环可用描述符不足时，驱动可以停队并返回 `NETDEV_TX_BUSY`。映射失败则走释放并增加 `tx_dropped` 的路径，最终仍可返回 `NETDEV_TX_OK`。这个返回值说明驱动已消费该请求，无法证明对端收到帧。另有快速数据路径（XDP）等分支，阅读时先确认运行配置。

### 用三个观测点区分接收失败

先发一个目的为网关 MAC 的受控流，并确认面板口收到。若主机 MAC 没有对应接收变化，先查交换成员和 CPU 口交付。主机收到但上层少收时，再查 NAPI 消费、RX 丢弃和协议栈。在所引驱动的非 Page Pool 分支，替换缓冲映射失败会释放新缓冲并重新使用旧的 DMA 缓冲，仍会推进描述符索引。若新缓冲已就绪但构造 `skb` 失败，驱动丢弃旧数据并装入新缓冲。因此描述符可以持续回收，应用仍可能少收到包。

故障出现在负载停止后时，继续采样完成回收与队列状态。满队列通常要等完成通知后恢复发送，应用收发成功与队列唤醒之间还隔着对端交付。把低速重复、单口高负载和两口并行三轮放在同一个计数口径下，可缩小共享资源故障的范围。

## 4. 基础验证

在[样机实验](../labs/router-validation/README.md)中先选必须到达路由器本机的流量。找出真实主机 MAC 名称，用它替换下例的 `eth0`，在空载、固定负载和停流后各采一次。

```sh
ip -s -s link show dev eth0
ethtool -S eth0
cat /proc/interrupts
```

**预期结果**是可比较接收、丢弃和中断增量。中断合并及轮询会改变每次中断处理的包数。私有统计若不支持，保留该事实，不能记为零。停止测试流，无需复位网卡。

## 5. 本章小结

从面板口到应用分段核对。描述符完成、软件上送和业务交付分别计数，才能区分设备停滞、补环失败和上层丢弃。

## 6. TODO

- [ ] 在有驱动跟踪能力的板上对齐停队、完成回收、队列唤醒与另一 MAC 的业务时间线。

## 7. 参考资料

- Linux `v6.1.194` · [`drivers/net/ethernet/mediatek/mtk_eth_soc.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/mediatek/mtk_eth_soc.c?h=v6.1.194#n2992)、[`drivers/net/ethernet/mediatek/mtk_eth_soc.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/mediatek/mtk_eth_soc.c?h=v6.1.194#n1789)、[`drivers/net/ethernet/mediatek/mtk_eth_soc.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/mediatek/mtk_eth_soc.c?h=v6.1.194#n1369)、[`drivers/net/ethernet/mediatek/mtk_eth_soc.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/mediatek/mtk_eth_soc.c?h=v6.1.194#n2095)、[`Documentation/networking/statistics.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/statistics.rst?h=v6.1.194)。
- 观测工具 · [`ip-link.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0)、[ethtool(8)](https://man7.org/linux/man-pages/man8/ethtool.8.html)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](123-device-tree-networking.md) · [下一章](125-phy-mdio-and-interface-timing.md)
