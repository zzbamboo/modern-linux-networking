# 第 122 章 路由器 SoC、交换芯片与软硬件数据路径

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Linux `v6.1.194` 的 MT7622、MT7531 与 MediaTek 以太网驱动。
> 实验状态：已核对设备树，实板路径未验证。

## 1. 概述

一次从 `lan0` 发往 `lan1` 的传输和一次发往 `wan` 的上网请求，都可能经过同一颗交换芯片。决定负载落点的是目的地址、端口策略、转发项与卸载状态。

## 2. 读懂 CPU 口

下图按 BPI-R64 的设备树画出连接关系。箭头表示物理连接，实际转发路径取决于下文列出的条件。

```mermaid
flowchart LR
    L["lan0 至 lan3 · 端口 1 至 4"] <--> S["MT7531 交换矩阵"]
    W["wan · 端口 0"] <--> S
    S <--> P["CPU 口 6"]
    P <-->|2500BASE-X| M["MT7622 gmac0"]
```

CPU 口是交换芯片朝向主机的一端。SoC 一侧由以太网媒体访问控制器（MAC）收发。该板两端都声明固定的 2500 Mbit/s 全双工链路。拔掉一条 LAN 网线只改变相应外部链路，不能用 CPU 口载波判断所有插口状态。

## 3. 同一块板上的三条路

| 条件 | 数据路径 | 验证线索 |
| --- | --- | --- |
| 同一 VLAN、已知单播、桥转发已卸载 | 交换矩阵按转发表选择出口 | 两个面板口计数增加，主机可能看不到副本 |
| 目的为网关 MAC，普通软件路由 | 交换芯片送 CPU 口，主机完成路由与策略，再经 CPU 口送回芯片 | 主机收发、路由和策略计数可交叉核对 |
| 符合加速条件的已建流 | 初始报文经过软件，后续可能由 SoC 包处理引擎匹配并改写 | 查流状态与两端报文，见[第 134 章](134-soc-flow-acceleration-and-hardware-qos.md) |

若两个面板口间的单向业务以 900 Mbit/s 经主机路由，忽略额外标签与封装，CPU 链路的两个方向各承担约 900 Mbit/s。若反向也有同等业务，每个方向约为 1800 Mbit/s。全双工预算要逐方向相加。即使 CPU 核心不再逐包处理，也要看加速引擎位于共享链路的哪一侧。

## 4. 基础验证

按[样机实验](../labs/router-validation/README.md)比较同桥互访和跨网转发。固定帧长与方向，预热邻居和转发表后，分别计算面板口、主机 MAC 和接收端的计数增量。**预期结果**是纯硬件交换可使主机采样显著少于端点，背景广播、镜像和统计归属会影响差值。停止负载并恢复接线。

## 5. 本章小结

先画出物理通道，再叠加每种业务的转发决定。CPU 使用率、CPU 口带宽和面板口速率应分别记录。

## 6. TODO

- [ ] 对照原理图与运行设备树标注实际板修订版、端口丝印和计数器来源。

## 7. 参考资料

- Linux `v6.1.194` · [`arch/arm64/boot/dts/mediatek/mt7622-bananapi-bpi-r64.dts`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/arch/arm64/boot/dts/mediatek/mt7622-bananapi-bpi-r64.dts?h=v6.1.194#n122)、[`drivers/net/ethernet/mediatek/mtk_eth_soc.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/mediatek/mtk_eth_soc.c?h=v6.1.194#n4290)、[`drivers/net/dsa/mt7530.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/dsa/mt7530.c?h=v6.1.194#n3443)、[`Documentation/networking/dsa/dsa.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/dsa/dsa.rst?h=v6.1.194)、[`drivers/net/ethernet/mediatek/mtk_ppe_offload.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/mediatek/mtk_ppe_offload.c?h=v6.1.194#n190)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](121-embedded-router-architecture-and-platforms.md) · [下一章](123-cross-compilation-bootloader-and-bsp.md)
