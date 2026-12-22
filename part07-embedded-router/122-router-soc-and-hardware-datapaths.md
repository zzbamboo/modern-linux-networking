# 第 122 章 路由器 SoC、交换芯片与软硬件数据路径

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Linux `v6.1.194` 的 MT7622、MT7531 与 MediaTek 以太网驱动。
> 实验状态：已核对设备树，实板路径未验证。

## 1. 概述

一次从 `lan0` 发往 `lan1` 的传输和一次发往 `wan` 的上网请求，都可能经过同一颗交换芯片。决定负载落点的是目的地址、端口策略、转发项与卸载状态。本章以 BPI-R64（MT7622 + MT7531）为例，说明三条软硬件数据路径。

## 2. 定位与设计目标

嵌入式路由器把「交换」和「路由」两件事放在同一块板上：交换芯片负责同网段二层转发，SoC 的 CPU 负责跨网段三层路由和策略。两者通过一个「CPU 口」相连。设计目标是让不需要主机的流量尽量留在交换矩阵里，需要策略的流量才经过 CPU，从而在有限的 CPU 算力下维持线速。

## 3. 软硬件分工与数据路径

下图按 BPI-R64 的设备树画出连接关系，箭头表示物理连接，实际转发路径取决于下面的条件：

```mermaid
flowchart LR
    L["lan0 至 lan3 · 端口 1 至 4"] <--> S["MT7531 交换矩阵"]
    W["wan · 端口 0"] <--> S
    S <--> P["CPU 口 6"]
    P <-->|2500BASE-X| M["MT7622 gmac0"]
```

CPU 口是交换芯片朝向主机的一端，SoC 一侧由以太网 MAC 收发，该板两端都声明固定的 2500 Mbit/s 全双工链路。拔掉一条 LAN 网线只改变相应外部链路，不能用 CPU 口载波判断所有插口状态。

| 条件 | 数据路径 | 验证线索 |
| --- | --- | --- |
| 同一 VLAN、已知单播、桥转发已卸载 | 交换矩阵按转发表选择出口 | 两个面板口计数增加，主机可能看不到副本 |
| 目的为网关 MAC，普通软件路由 | 交换芯片送 CPU 口，主机完成路由与策略，再经 CPU 口送回芯片 | 主机收发、路由和策略计数可交叉核对 |
| 符合加速条件的已建流 | 初始报文经过软件，后续可能由 SoC 包处理引擎匹配并改写 | 查流状态与两端报文，见[第 129 章](129-soc-flow-acceleration-and-hardware-qos.md) |

## 4. 关键状态与生命周期

决定包走哪条路径的关键状态是**转发项与卸载状态**：交换芯片的转发表（FDB）、主机的邻居表与路由表，以及加速引擎的流表。它们各有生命周期——首包先走软件，建立状态后，后续包才可能被硬件接管。

### 从第一个广播追到稳定单播

在同桥组让 A 首次访问 C：地址解析请求是广播，交换芯片按 VLAN 成员关系复制，也可能上送主机；等邻居表和交换转发表都已建立，再测连续的已知单播。对照组把目的换成另一个网段的 B：A 先解析网关地址，后续发出的帧以网关 MAC 为目的，路由器重新选择出接口和下一跳并构造新的二层头。即使出入口最后落在同一 MT7531 上，这个三层决定也要在主机或具有相应规则的加速引擎中执行。

## 5. 观测、调试与验证入口

排查时把面板端口计数、主机 MAC 统计和两端交付划到同一时间窗。只看到面板口计数增加时，先排除广播、复制和后台业务；能建立稳定的双端对照后，再用主机计数和[第 129 章](129-soc-flow-acceleration-and-hardware-qos.md)的卸载状态区分主机收发和包处理引擎（PPE）转发。

设备树只证明连接描述，不能凭连接图推导当前快路径——实际走哪条路要看转发项与卸载状态，而非物理连线。

## 6. 边界与失败模式

- **全双工预算逐方向相加**：若两个面板口间单向业务以 900 Mbit/s 经主机路由，CPU 链路两个方向各承担约 900 Mbit/s；反向也有同等业务时每方向约 1800 Mbit/s。
- **加速引擎位置**：即使 CPU 核心不再逐包处理，也要看 PPE 位于共享链路的哪一侧，它本身仍是共享资源。
- **广播/复制误导**：面板口计数增加不等于业务转发，可能只是广播、镜像或后台流量。

## 7. 基础验证

按[样机实验](../labs/router-validation/README.md)比较同桥互访和跨网转发。固定帧长与方向，预热邻居和转发表后，分别计算面板口、主机 MAC 和接收端的计数增量。**预期结果**是纯硬件交换可使主机采样显著少于端点，背景广播、镜像和统计归属会影响差值。本实验未验证。

## 8. 本章小结

先画出物理通道，再叠加每种业务的转发决定。CPU 使用率、CPU 口带宽和面板口速率应分别记录。

## 9. TODO

- [ ] 对照原理图与运行设备树标注实际板修订版、端口丝印和计数器来源。

## 10. 参考资料

- Linux `v6.1.194` · [`arch/arm64/boot/dts/mediatek/mt7622-bananapi-bpi-r64.dts`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/arch/arm64/boot/dts/mediatek/mt7622-bananapi-bpi-r64.dts?h=v6.1.194#n122)、[`drivers/net/ethernet/mediatek/mtk_eth_soc.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/mediatek/mtk_eth_soc.c?h=v6.1.194#n4290)、[`drivers/net/dsa/mt7530.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/dsa/mt7530.c?h=v6.1.194#n3443)、[`Documentation/networking/dsa/dsa.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/dsa/dsa.rst?h=v6.1.194)、[`drivers/net/ethernet/mediatek/mtk_ppe_offload.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/mediatek/mtk_ppe_offload.c?h=v6.1.194#n190)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](121-embedded-router-architecture-and-platforms.md) · [下一章](123-device-tree-networking.md)
