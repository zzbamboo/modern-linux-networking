# 第 123 章 Device Tree 与板级网络硬件描述

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Linux `v6.1.194` 的 arm64 设备树与以太网绑定。
> 实验状态：已执行只读源码检索，运行时设备树未验证。

## 1. 概述

板上能找到以太网控制器，系统却没有预期的面板网口。先从设备树（Device Tree）沿着控制器、管理总线、交换芯片和 CPU 口追一遍引用。仅找到一个 `status = "okay"`，还缺少完整的连接关系。

## 2. 把两份源文件叠起来读

设备树源文件（DTS）常引入共享的 `.dtsi` 文件。以[第 122 章](122-router-soc-and-hardware-datapaths.md)的 BPI-R64 为例，先找 `mt7622.dtsi` 的 `eth: ethernet@1b100000`，再读板级 `&eth` 对同一节点的补充。运行中的设备树可能包含覆盖层和固件提供的板级信息，静态源码和运行树要分别对照。

| 节点或属性 | 在这块板上回答的问题 |
| --- | --- |
| `compatible`、`reg`、时钟和中断 | 哪个控制器、什么寄存器资源、依赖哪些时钟 |
| `mac@0` 的 `reg = <0>` | 以太网控制器下面的 MAC 编号 |
| `mdio-bus` 下的 `switch@0` | 管理总线地址 0 上的 MT7531，复位线由 `reset-gpios` 描述 |
| `port@6` 的 `ethernet = <&gmac0>` | 交换芯片的这个端口连接哪一个主机 MAC |

三个层级中的 `reg` 要按各自父节点解释。交换端口编号、总线地址和 MAC 编号各有命名空间。`label = "wan"` 给出端口标签，分区和防火墙仍由系统配置决定。

## 3. 检查链路两端

外接物理层收发器（PHY）时，可用 `phy-handle` 引用相应节点。`phy-mode` 描述接口类型。固定连接用 `fixed-link` 指明速率等参数。此处 `gmac0` 和 `port@6` 均写了 `2500base-x`、`speed = <2500>` 和全双工。不要拿同文件中 `gmac1` 的 `rgmii` 参数替代。

绑定文件描述允许的属性和结构。即使绑定检查通过，仍需对照原理图检查复位极性、时钟来源和管脚复用。厂商的私有属性要回到实际驱动核对。

按设备出现的先后定位缺口。整个以太网控制器都没探测到时，先比对运行树的 `status`、匹配字符串和驱动日志。主机 MAC 已出现、面板口都缺失时，检查下级管理总线、交换芯片及 CPU 口引用。面板口已出现但业务不通时，把设备树核对转向链路模式，再用[第 127 章](127-dsa-and-bridge-vlan-integration.md)的方法检查运行时桥和 VLAN。一次只对照一个缺失的对象，避免将网络配置故障归给板级描述。

## 4. 基础验证

在 Linux `v6.1.194` 源码根目录执行以下只读检索。

```sh
grep -nE 'eth: ethernet|mediatek,mt7622-eth"' arch/arm64/boot/dts/mediatek/mt7622.dtsi
grep -nE '&eth |gmac[01]:|switch@0|port@6|ethernet =|phy-mode|speed =' arch/arm64/boot/dts/mediatek/mt7622-bananapi-bpi-r64.dts
```

检索已定位上述控制器和端口引用。有样机时，在 `/proc/device-tree` 可用的前提下对照实际节点和驱动探测日志。**预期结果**是每个已启用的端口能追到对应控制器及链路描述。记录实板差异和来源，未上板时保留未验证状态。只读检索无需清理。

## 5. 本章小结

读板级网络描述时，既要顺着父子节点区分编号，也要顺着引用跨节点检查连接两端。

## 6. TODO

- [ ] 对一台样机保存静态设备树与运行树的网络节点差异。

## 7. 参考资料

- Linux `v6.1.194` 板级描述 · [`arch/arm64/boot/dts/mediatek/mt7622.dtsi`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/arch/arm64/boot/dts/mediatek/mt7622.dtsi?h=v6.1.194#n964)、[`arch/arm64/boot/dts/mediatek/mt7622-bananapi-bpi-r64.dts`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/arch/arm64/boot/dts/mediatek/mt7622-bananapi-bpi-r64.dts?h=v6.1.194#n122)。
- 同版绑定和运行树 · [`Documentation/devicetree/bindings/net/ethernet-controller.yaml`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/devicetree/bindings/net/ethernet-controller.yaml?h=v6.1.194#n107)、[`Documentation/devicetree/bindings/net/dsa/mediatek,mt7530.yaml`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/devicetree/bindings/net/dsa/mediatek,mt7530.yaml?h=v6.1.194)、[`Documentation/ABI/testing/sysfs-firmware-ofw`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/ABI/testing/sysfs-firmware-ofw?h=v6.1.194#n14)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](122-router-soc-and-hardware-datapaths.md) · [下一章](124-ethernet-mac-driver-and-dma-debugging.md)
