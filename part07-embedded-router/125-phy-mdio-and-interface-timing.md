# 第 125 章 PHY、MDIO 与以太网接口时序

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Linux `v6.1.194` PHY 文档、以太网绑定和 MDIO 总线实现，ethtool 在线手册。
> 实验状态：未验证，未测量信号时序。

## 1. 概述

网线两端协商出了千兆，全速传输却出现校验错误。协商能说明外部物理链路的一部分状态，MAC 和 PHY 之间的板内接口仍可能采样不稳。本章把「管理通道」「数据通道」「接口时序」分开看。

## 2. 定位与设计目标

物理层收发器（PHY）处理介质侧信号；管理数据输入输出总线（MDIO）由管理时钟 MDC 配合传输寄存器访问，负责配置与读取状态；以太网帧则走 MAC 与 PHY 之间独立的数据接口。三者的定位不同：能读出 PHY 标识只说明管理访问有响应，不能证明数据通道的时序正确。

## 3. 软硬件分工与数据路径

Linux 的通用入口 `mdiobus_read()` 在总线锁保护下访问设备；MediaTek 驱动里的 `mtk_mdio_init()` 注册读写回调。总线地址、复位释放、参考时钟和引脚复用都可能影响探测。排查时先按原理图和[第 123 章](123-device-tree-networking.md)核实目标是独立 PHY 还是整个交换芯片。

### RGMII 的延迟由谁提供

精简千兆介质独立接口（RGMII）在千兆模式下使用 125 MHz 时钟，两个边沿传数据。该版 PHY 文档说明时钟相对数据通常需要约 1.5 至 2 ns 的偏移，以满足接收采样窗口；实际允许范围由器件手册、板级走线和工作条件决定。

| `phy-mode` | 按本版约定由 PHY 插入的内部延迟 |
| --- | --- |
| `rgmii` | 两个方向均不插入，核对 MAC 或电路板走线 |
| `rgmii-id` | TX 和 RX 两个方向 |
| `rgmii-txid` | 仅 TX 信号组 |
| `rgmii-rxid` | 仅 RX 信号组 |

沿 TXD/TXC、RXD/RXC 两组网名逐项列出发送侧、走线和接收侧贡献，漏加或重复加入都可能让采样偏离窗口。该表不适用于[第 122 章](122-router-soc-and-hardware-datapaths.md)的 2500BASE-X 串行链路。

## 4. 关键状态与生命周期

这里的关键状态有两层：**MDIO 寄存器里的 PHY 状态**（协商结果、速率、双工）和**板内接口的时序配置**（`phy-mode` 决定的延迟插入）。前者随链路协商动态变化，后者在启动时由设备树与驱动确定，但可能被驱动重设——检查启动时硬件默认值是否又被驱动改写。

### 从错误的接收位置反查信号组

假设从网线进入 PHY 的业务在本端 MAC 出现接收错误，而相反方向正常。板内由 PHY 到 MAC 的 RX 信号组是候选故障点，线缆、对端发送和介质侧 PHY 也可能造成同一现象。先换已知正常的对端或线缆并重复同方向负载，再核对计数是由哪一端、哪一层产生。

## 5. 观测、调试与验证入口

选用确实采用 RGMII 的隔离样机，准备已知正常的对端和线缆。用 `ethtool eth0` 核对双方速率、双工和协商状态（设备名按板替换），对照两端 `ethtool -S eth0`，分方向传输相同负载，记录接收端循环冗余校验（CRC）及丢弃增量，再用另一条合格线缆复测。

**预期结果**是错误跟随接收方向、负载或温度的规律可以缩小范围。仅凭「千兆出错、低速正常」仍不能确认板级延迟。

## 6. 边界与失败模式

- **协商只覆盖介质链路的一部分**：千兆协商成功不代表板内接口时序正确。
- **延迟配置易错**：漏加、重复加或驱动重设默认值都会让采样偏离窗口。
- **`phy-mode` 语义有边界**：RGMII 的延迟约定不适用于 2500BASE-X 等串行链路。
- **现象多源**：同一接收错误可能来自本端 RX 信号组、对端发送或介质侧 PHY。

## 7. 基础验证

按上面的观测方法，分方向传输相同负载并记录 CRC/丢弃增量，再用合格线缆复测。**预期结果**是错误跟随接收方向、负载或温度的规律可以缩小范围。停止流量，恢复原线缆，不改 PHY 寄存器。本实验未验证。

## 8. 本章小结

先确认管理访问，再确认介质协商，最后核对板内两组信号的时序预算。每一步都需要独立证据。

## 9. TODO

- [ ] 基于一套可公开的原理图和器件手册，补充两个方向的延迟预算及测量条件。

## 10. 参考资料

- Linux `v6.1.194` · [`Documentation/networking/phy.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/phy.rst?h=v6.1.194#n72)、[`Documentation/devicetree/bindings/net/ethernet-controller.yaml`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/devicetree/bindings/net/ethernet-controller.yaml?h=v6.1.194#n77)、[`drivers/net/phy/mdio_bus.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/phy/mdio_bus.c?h=v6.1.194#n884)、[`drivers/net/ethernet/mediatek/mtk_eth_soc.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/mediatek/mtk_eth_soc.c?h=v6.1.194#n665)。
- 工具 · [ethtool(8)](https://man7.org/linux/man-pages/man8/ethtool.8.html)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](124-ethernet-mac-driver-and-dma-debugging.md) · [下一章](126-phylib-phylink-and-link-management.md)
