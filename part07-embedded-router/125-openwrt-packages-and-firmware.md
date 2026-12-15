# 第 125 章 OpenWrt 软件架构、软件包与固件定制

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：OpenWrt `v24.10.0`，`mediatek/mt7622` 目标采用带发行版补丁的 Linux 6.6.73。
> 实验状态：已核对配方与发布清单，镜像生成和上板未验证。

## 1. 概述

镜像构建报告里有无线服务，设备上却找不到预期的控制命令。排查时要从板型、包变体和安装规则逐层看，不能只搜索一个进程名。

## 2. 从源码树到目标设备

| 入口 | 解决的问题 |
| --- | --- |
| `target/linux/mediatek/Makefile` 与 `include/kernel-6.6` | 该目标选用 6.6 系列，此 Tag 对应 6.6.73，还需计入发行版补丁 |
| `target/linux/mediatek/image/mt7622.mk` | `Device/bananapi_bpi-r64` 选择设备树、覆盖层、附加包与镜像处理步骤 |
| `package/` 与引入的 Feeds | 定义包依赖、构建变体和安装内容 |
| 根文件系统中的 `/etc/config/` 与 `/etc/init.d/` | 分开保存服务配置和启动逻辑，运行管理见[第 126 章](126-uci-ubus-netifd-and-procd.md) |

完整构建适合改内核和驱动。软件开发套件（SDK）用于为匹配的目标构建包。镜像生成器（ImageBuilder）用预编译包组合固件。对可选的三态包，`y` 表示选入固件，`m` 表示单独构建包，最终以解析依赖后的镜像清单为准。

## 3. 一个包如何提供多个命令

该版 MT7622 的目标清单列有 `opkg`、`firewall4` 和 `wpad-basic-mbedtls`。查 `package/network/services/hostapd/Makefile`，`Package/wpad/install` 把 `hostapd` 和 `wpa_supplicant` 链到 `wpad`。控制客户端另有 `hostapd-utils` 和 `wpa-cli` 安装规则。仅凭守护进程可用，不能推断客户端或完整认证功能已装好。

同一发布目录里，`sdcard.img.gz`、`initramfs-recovery.itb` 与 `squashfs-sysupgrade.itb` 的启动介质和使用阶段不同。先按配方确认目标和镜像用途，再看[第 139 章](139-firmware-partitions-and-reliable-upgrades.md)的升级约束。目标级清单也不能代替定制镜像的逐机记录。

## 4. 基础验证

在隔离 Linux 构建机为本版 MT7622 准备独立的 ImageBuilder 副本和匹配的软件仓库。先查看可用设备名，再为相同设备计算两套包清单。

```sh
make info
make manifest PROFILE=bananapi_bpi-r64
make manifest PROFILE=bananapi_bpi-r64 PACKAGES="wpa-cli"
```

**预期结果**是第三步清单包含所选客户端。若原本已安装，差异可以为空。检查缺包、变体冲突和依赖解析日志。仅在本次副本内操作，用后清理副本与临时缓存，不写入设备。

## 5. 本章小结

用设备配置找到打包入口，用安装规则确认程序来源，再用镜像清单和运行设备核实交付内容。

## 6. TODO

- [ ] 对照一份定制镜像解包结果，记录无线变体、内核模块依赖和剩余空间。

## 7. 参考资料

- OpenWrt `v24.10.0` · [`target/linux/mediatek/Makefile`](https://raw.githubusercontent.com/openwrt/openwrt/v24.10.0/target/linux/mediatek/Makefile)、[`include/kernel-6.6`](https://raw.githubusercontent.com/openwrt/openwrt/v24.10.0/include/kernel-6.6)、[`target/linux/mediatek/image/mt7622.mk`](https://raw.githubusercontent.com/openwrt/openwrt/v24.10.0/target/linux/mediatek/image/mt7622.mk)、[`target/imagebuilder/files/Makefile`](https://raw.githubusercontent.com/openwrt/openwrt/v24.10.0/target/imagebuilder/files/Makefile)、[`package/network/services/hostapd/Makefile`](https://raw.githubusercontent.com/openwrt/openwrt/v24.10.0/package/network/services/hostapd/Makefile)。
- 发布物 · [OpenWrt 24.10.0 发布目录](https://downloads.openwrt.org/releases/24.10.0/targets/mediatek/mt7622/)、[MT7622 软件清单](https://downloads.openwrt.org/releases/24.10.0/targets/mediatek/mt7622/openwrt-24.10.0-mediatek-mt7622.manifest)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](124-buildroot-yocto-and-openwrt.md) · [下一章](126-uci-ubus-netifd-and-procd.md)
