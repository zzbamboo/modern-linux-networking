# 第 124 章 Ethernet MAC 驱动与 DMA 收发调试

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Linux `v6.1.194` 的 `mtk_eth_soc`，iproute2 `v6.1.0` 和 ethtool 在线手册。
> 实验状态：已核对驱动分支，实板收发未验证。

## 1. 概述

在面板口观察到收包，应用却没收到数据。除了检查交换芯片有没有把帧交给主机，还要看 MAC 驱动是否取走了描述符、能否补回缓冲区，以及有没有把包交给协议栈。本章以 MediaTek `mtk_eth_soc` 为观察实例，讲清 MAC 驱动与 DMA 收发在各环节的分工，以及如何分段定位丢包。DMA 与描述符环的通用原理见[第 59 章](../part05-kernel-networking/59-network-driver-dma-and-rings.md)。

## 2. 定位与设计目标

MAC 控制器是 SoC 与 PHY 之间的帧收发引擎，负责以太网帧的封装、校验和线速收发。它的设计目标是把「CPU 逐字节搬运帧」这个低效路径，换成「硬件按描述符环直接读写内存、CPU 只管理描述符」的 DMA 方案：

- **硬件（MAC + DMA）**：按描述符指定的地址把帧写入/读出内存，完成后写回状态位，向 CPU 发中断或由 NAPI 轮询。
- **驱动（CPU）**：准备描述符与缓冲区、映射 DMA 地址、构造 `sk_buff`、上送协议栈，并把消费完的缓冲补回环上。

一个容易忽略的约束是**多 MAC 可能共享一套 DMA/NAPI/中断上下文**。在 `mtk_eth_soc` 中，多个逻辑 MAC 复用同一个主机 MAC 与 DMA 引擎，因此不能用「面板口数量」推断有几套独立的收发环。

## 3. 软硬件分工与数据路径

本节沿 `mtk_eth_soc` 描述收发路径。`mtk_*` 函数与 `RX_DMA_DONE` 等标志属于 MediaTek 驱动的私有命名，`napi_gro_receive()` 等才是通用内核接口——阅读时不要把私有函数当成通用机制。

一次收包的完整路径是：PHY 收到帧 → MAC 校验 → DMA 把帧写入描述符指向的主机内存 → 写回 `RX_DMA_DONE` 完成标志 → 驱动在 NAPI 轮询里读取描述符 → 替换接收缓冲 → 构造 `skb` → `napi_gro_receive()` 上送协议栈。

一次发包的路径是：协议栈把 `skb` 交给 `mtk_start_xmit()` → `mtk_tx_map()` 做 DMA 映射并填入发送描述符 → DMA 从内存读出帧交给 MAC 发到 PHY → `mtk_poll_tx()` 回收完成的描述符。

**关键分工**：硬件只负责「按描述符搬运帧」，驱动负责「描述符生命周期、缓冲所有权、skb 构造与上送」。因此「描述符被硬件完成」和「包到达应用」之间隔着驱动消费、补环和协议栈交付多个阶段。

### 多个 MAC 能否独立启停

在 MediaTek 驱动中，`mtk_add_mac()` 为 MAC 准备网络设备；`mtk_open()` 先尝试连接链路管理对象，首次打开共享资源时启动 DMA、启用 NAPI 轮询和相关中断，后续打开只增加 `dma_refcnt`；`mtk_stop()` 也要考虑剩余使用者。这解释了为什么重启一个接口不一定重建整个收发环——排查多个端口同时卡住时，应记录它们是否共享主机 MAC、DMA 或轮询上下文。

## 4. 关键状态与生命周期

描述符环是本章最核心的状态，由驱动和硬件协同维护：

| 状态 | 谁维护 | 何时变化 |
| --- | --- | --- |
| 描述符所有权位 / `RX_DMA_DONE` | 硬件写、驱动读 | 帧写入内存后置位，驱动消费后清除 |
| 环的 head/tail 索引 | 驱动 | 消费完补环时推进（`mtk_update_rx_cpu_idx()`） |
| 缓冲与 DMA 映射 | 驱动 | 每轮接收替换新缓冲；映射失败走特殊分支 |
| 队列停/起 | 驱动 | 发送环可用描述符不足时停队返回 `NETDEV_TX_BUSY`，完成回收后唤醒 |

描述符回收与业务交付是两个阶段：驱动可能持续回收描述符，应用仍可能少收到包（见 6 的补环失败分支）。理解这段生命周期，才能解释「计数在涨、应用没数据」。

## 5. 观测、调试与验证入口

顺着描述符定位丢包，每个阶段有对应的检查位置：

| 阶段 | 该版本的检查位置 | 可以区分的现象 |
| --- | --- | --- |
| 接收完成 | `mtk_rx_get_desc()` 检查 `RX_DMA_DONE` | 硬件尚未交还描述符，或软件尚未消费 |
| 普通接收分支 | `mtk_poll_rx()` 为替换缓冲做 DMA 映射，构造 `skb` | 映射失败会增加 `rx_dropped`，即使线侧没有校验错误 |
| 上送和补环 | 查 `napi_gro_receive()`、`release_desc` 和 `mtk_update_rx_cpu_idx()` | 已经处理的描述符数与成功上送包数可能不同 |
| 发送及回收 | `mtk_start_xmit()`、`mtk_tx_map()`、`mtk_poll_tx()` | 区分提交、停止队列和回收完成 |

表中 `mtk_*` 与 `release_desc` 是 MediaTek 驱动的私有函数，`napi_gro_receive()` 是通用内核接口；实际板级驱动不同时，对应的检查入口也要换成该驱动的命名。

### 用三个观测点区分接收失败

先发一个目的为网关 MAC 的受控流，并确认面板口收到：

1. 若主机 MAC 没有对应接收变化，先查交换成员和 CPU 口交付；
2. 主机收到但上层少收，再查 NAPI 消费、RX 丢弃和协议栈；
3. 故障出现在负载停止后，继续采样完成回收与队列状态。

实板观测用真实接口名替换 `eth0`，在空载、固定负载和停流后各采一次：

```sh
ip -s -s link show dev eth0
ethtool -S eth0
cat /proc/interrupts
```

**预期结果**是可比较接收、丢弃和中断增量。中断合并及轮询会改变每次中断处理的包数；私有统计若不支持，保留该事实、不能记为零。

## 6. 边界与失败模式

- **发送环满**：可用描述符不足时停队返回 `NETDEV_TX_BUSY`，需等完成通知后恢复；满队列通常要等回收才继续发送。
- **映射失败**：走释放并增加 `tx_dropped` 的路径，最终仍可返回 `NETDEV_TX_OK`——这个返回值只说明驱动已消费该请求，**无法证明对端收到帧**。
- **补环失败的特殊分支**：在所引驱动的非 Page Pool 分支，替换缓冲映射失败会释放新缓冲并重新使用旧的 DMA 缓冲，仍会推进描述符索引；若新缓冲已就绪但构造 `skb` 失败，驱动丢弃旧数据并装入新缓冲。因此描述符可以持续回收，应用仍可能少收到包。
- **共享资源故障**：多 MAC 共享 DMA/NAPI/中断时，单个端口的问题可能牵连整组，重启一个接口不重建整套环。
- **观测口径**：中断合并与轮询会改变「每次中断的包数」，中断计数不能直接换算成包速率。

把低速重复、单口高负载和两口并行三轮放在同一个计数口径下，可缩小共享资源故障的范围。另有快速数据路径（XDP）等分支，阅读时先确认运行配置。

## 7. 基础验证

按[样机实验](../labs/router-validation/README.md)先选必须到达路由器本机的流量，用真实主机 MAC 名称替换 `eth0`，在空载、固定负载和停流后各采一次上面的观测命令，比较接收、丢弃和中断增量。停止测试流，无需复位网卡。本实验未验证。

## 8. 本章小结

从面板口到应用分段核对：描述符完成、软件上送和业务交付分别计数，才能区分设备停滞、补环失败和上层丢弃。软硬件分工清楚后，丢包定位就变成「沿描述符环逐段找第一个不一致」。

## 9. TODO

- [ ] 在有驱动跟踪能力的板上对齐停队、完成回收、队列唤醒与另一 MAC 的业务时间线。

## 10. 参考资料

- Linux `v6.1.194` · [`drivers/net/ethernet/mediatek/mtk_eth_soc.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/mediatek/mtk_eth_soc.c?h=v6.1.194#n2992)、[`drivers/net/ethernet/mediatek/mtk_eth_soc.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/mediatek/mtk_eth_soc.c?h=v6.1.194#n1789)、[`drivers/net/ethernet/mediatek/mtk_eth_soc.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/mediatek/mtk_eth_soc.c?h=v6.1.194#n1369)、[`drivers/net/ethernet/mediatek/mtk_eth_soc.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/mediatek/mtk_eth_soc.c?h=v6.1.194#n2095)、[`Documentation/networking/statistics.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/statistics.rst?h=v6.1.194)。
- 观测工具 · [`ip-link.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0)、[ethtool(8)](https://man7.org/linux/man-pages/man8/ethtool.8.html)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](123-device-tree-networking.md) · [下一章](125-phy-mdio-and-interface-timing.md)
