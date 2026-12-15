# 第 123 章 交叉编译、Bootloader 与 BSP 适配

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：U-Boot `v2024.10` 文档，Linux `v6.1.194` arm64 启动约定。
> 实验状态：未验证，未交叉编译或启动开发板。

## 1. 概述

一份能在构建机上生成的镜像，到了板上可能停在引导器、根文件系统或网络驱动三个不同位置。板级支持包（BSP）要把启动固件、内核、设备树、驱动、根文件系统和板级补丁配成可追溯的一组。

## 2. 交叉编译要分清两种机器

构建机负责运行编译器和生成代码的辅助程序。目标机负责执行生成的内核和应用。以 AArch64 为例，Kbuild 用 `ARCH=arm64` 选择内核架构，用 `CROSS_COMPILE=aarch64-linux-gnu-` 指定工具名前缀。前缀取决于已安装的工具链。

| 产物 | 要核对的边界 |
| --- | --- |
| 内核 `Image` 和模块 | 架构、配置、符号版本、模块安装目录应来自同一套构建产物 |
| 设备树二进制（DTB） | 板型、硬件修订、引导器最终选择和修改的内容 |
| 用户程序 | 目标指令集、应用二进制接口（ABI）、动态加载器和目标库目录 |

即使两个工具链都能生成 AArch64 代码，链接到不同 C 库的动态程序也可能无法启动。先查 ELF 解释器在目标根文件系统中是否存在，再排查程序本身。

## 3. 从上电到能配网

以使用 U-Boot 的一种启动链为例。片上启动代码选择介质，前级固件准备内存，后续引导器装载内核、DTB 和可选初始内存盘。U-Boot 的 `booti` 可引导支持的 `Image`。按 arm64 启动约定，进入内核时 `x0` 传递内存中 DTB 的物理地址。其他镜像格式与平台可能走不同入口。

串口记录要跨过阶段边界。没有内核日志时先确认控制台、装载地址及映像选择。能看到内核但挂不上根分区时，核对根设备标识、存储和文件系统驱动是否在挂载前可用。进入用户空间后才用[第 128 章](128-device-tree-networking.md)的方法对照网络设备。

## 4. 基础验证

按[第 52 章](../part05-kernel-networking/52-kernel-source-reading.md)准备区分大小写的隔离 Linux 构建机、干净源码和交叉工具链。在内核根目录以普通用户运行，任一步失败即停止。下例只生成构建产物。

```sh
out=$(mktemp -d)
make O="$out" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- defconfig
make O="$out" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- Image dtbs
test -s "$out/arch/arm64/boot/Image"
test -s "$out/arch/arm64/boot/dts/mediatek/mt7622-bananapi-bpi-r64.dtb"
```

**预期结果**是启用 `CONFIG_ARCH_MEDIATEK` 后能找到对应 DTB。记录配置、编译器版本和摘要。检查生成文件未覆盖源码树后，只清理本次的独立输出目录。默认配置仍需按板级外设裁剪，生成成功不能证明能启动。

## 5. 本章小结

把最后一个有证据的启动阶段与下一个阶段所需的输入配对，能缩小串口无输出、根分区缺失和网口缺失的排查范围。

## 6. TODO

- [ ] 补一份脱敏启动记录，标出实际加载的 DTB、根分区选择与首个 MAC 驱动日志。

## 7. 参考资料

- Linux `v6.1.194` · [`Documentation/arm64/booting.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/arm64/booting.rst?h=v6.1.194#n161)、[`Documentation/kbuild/kbuild.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/kbuild/kbuild.rst?h=v6.1.194#n166)、[`arch/arm64/boot/dts/mediatek/Makefile`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/arch/arm64/boot/dts/mediatek/Makefile?h=v6.1.194#n9)、[`arch/arm64/configs/defconfig`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/arch/arm64/configs/defconfig?h=v6.1.194#n49)。
- U-Boot `v2024.10` · [U-Boot GCC 构建](https://docs.u-boot.org/en/v2024.10/build/gcc.html)、[U-Boot booti](https://docs.u-boot.org/en/v2024.10/usage/cmd/booti.html)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](122-router-soc-and-hardware-datapaths.md) · [下一章](124-buildroot-yocto-and-openwrt.md)
