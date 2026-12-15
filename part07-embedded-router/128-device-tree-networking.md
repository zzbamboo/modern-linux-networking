# 第 128 章 Device Tree 与板级网络硬件描述

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Linux `v6.1.194` 的 arm64 设备树与以太网绑定。
> 实验状态：已执行只读源码检索，DTB 构建、绑定检查及上板未验证。

## 1. 概述

板上能找到以太网控制器，系统却没有预期的面板网口。先从设备树（Device Tree）沿着控制器、管理总线、交换芯片和 CPU 口追一遍引用。仅找到一个 `status = "okay"`，还缺少完整的连接关系。

## 2. 把两份源文件叠起来读

设备树源文件（DTS）常引入共享的 `.dtsi` 文件。以[第 122 章](122-router-soc-and-hardware-datapaths.md)的 BPI-R64 为例，先找 `mt7622.dtsi` 的 `eth: ethernet@1b100000`，再读板级 `&eth` 对同一节点的补充。编译后的 DTB 交给引导程序，还可能叠加覆盖层或被启动固件修改。

| 节点或属性 | 在这块板上回答的问题 |
| --- | --- |
| `compatible`、`reg`、时钟和中断 | 哪个控制器、什么寄存器资源、依赖哪些时钟 |
| `mac@0` 的 `reg = <0>` | 以太网控制器下面的 MAC 编号 |
| `mdio-bus` 下的 `switch@0` | 管理总线地址 0 上的 MT7531，复位线由 `reset-gpios` 描述 |
| `port@6` 的 `ethernet = <&gmac0>` | 交换芯片的这个端口连接哪一个主机 MAC |

三个层级中的 `reg` 要按各自父节点解释。交换端口编号、总线地址和 MAC 编号各有命名空间。`label = "wan"` 给出端口标签，分区和防火墙仍由系统配置决定。

## 3. 检查链路两端

外接物理层收发器（PHY）时，可用 `phy-handle` 引用相应节点。`phy-mode` 描述接口类型。固定连接用 `fixed-link` 指明速率等参数。此处 `gmac0` 和 `port@6` 均写了 `2500base-x`、`speed = <2500>` 和全双工。不要拿同文件中 `gmac1` 的 `rgmii` 参数替代。

绑定文件描述允许的属性和结构。即使 `make dtbs_check` 通过，仍需对照原理图检查复位极性、时钟来源和管脚复用。厂商的私有属性要回到实际驱动核对。

## 4. 基础验证

在 Linux `v6.1.194` 源码根目录执行以下只读检索。

```sh
grep -nE 'eth: ethernet|mediatek,mt7622-eth"' arch/arm64/boot/dts/mediatek/mt7622.dtsi
grep -nE '&eth |gmac[01]:|switch@0|port@6|ethernet =|phy-mode|speed =' arch/arm64/boot/dts/mediatek/mt7622-bananapi-bpi-r64.dts
```

检索已定位上述控制器和端口引用。按[第 123 章](123-cross-compilation-bootloader-and-bsp.md)构建后，在具备设备树校验依赖的同一输出目录配置下执行 `dtbs_check`。上板后对照 `/proc/device-tree` 下的实际节点。**预期结果**是引用关系与所选板型相符，差异可追到覆盖层或引导修改。只读检索无需清理，构建目录按前章处理。

## 5. 本章小结

读板级网络描述时，既要顺着父子节点区分编号，也要顺着引用跨节点检查连接两端。

## 6. TODO

- [ ] 对同一板型保存一次构建 DTB 与运行树的差异，核实引导阶段修改了哪些网络属性。

## 7. 参考资料

- Linux `v6.1.194` 板级描述 · [`arch/arm64/boot/dts/mediatek/mt7622.dtsi`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/arch/arm64/boot/dts/mediatek/mt7622.dtsi?h=v6.1.194#n964)、[`arch/arm64/boot/dts/mediatek/mt7622-bananapi-bpi-r64.dts`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/arch/arm64/boot/dts/mediatek/mt7622-bananapi-bpi-r64.dts?h=v6.1.194#n122)。
- 同版绑定和检查目标 · [`Documentation/devicetree/bindings/net/ethernet-controller.yaml`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/devicetree/bindings/net/ethernet-controller.yaml?h=v6.1.194#n107)、[`Documentation/devicetree/bindings/net/dsa/mediatek,mt7530.yaml`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/devicetree/bindings/net/dsa/mediatek,mt7530.yaml?h=v6.1.194)、[`Makefile`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Makefile?h=v6.1.194#n1515)、[`Documentation/ABI/testing/sysfs-firmware-ofw`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/ABI/testing/sysfs-firmware-ofw?h=v6.1.194#n14)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](127-firewall4-and-policy-generation.md) · [下一章](129-ethernet-mac-driver-and-dma-debugging.md)
