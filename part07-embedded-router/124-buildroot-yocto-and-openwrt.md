# 第 124 章 Buildroot、Yocto 与 OpenWrt 构建体系

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Buildroot 2026.11 手册，Yocto Project 5.0.5 手册，OpenWrt `v24.10.0`。
> 实验状态：已比对 OpenWrt 发布版软件源记录，三套系统的构建未验证。

## 1. 概述

同样是给路由器加一个诊断程序，工程师要同时回答三个问题。源码由谁获取，依赖在哪里声明，谁保证程序最终进了指定板型的镜像？三套构建系统把这些决策放在不同位置。

## 2. 从一个软件包追到镜像

| 系统 | 描述程序和依赖 | 选择与交付 |
| --- | --- | --- |
| Buildroot | `Config.in` 暴露配置项，包的 `.mk` 描述来源和构建规则 | 以板级 `defconfig` 为起点，按配置生成工具链、根文件系统等，查看 `output/images/` |
| Yocto Project 的 OpenEmbedded 构建系统 | 元数据层（Layer）容纳配方 `.bb`、追加文件 `.bbappend` 和类，BitBake 解析任务依赖 | 机器与发行策略各自配置，在镜像配方或包组中选择运行包，核对部署目录及镜像清单 |
| OpenWrt | 软件源（Feed）提供包定义，包 `Makefile` 声明编译和安装规则 | 选择目标、子目标和设备配置，再决定哪些包进入根文件系统，见[第 125 章](125-openwrt-packages-and-firmware.md) |

在 Yocto 中，编译时依赖和目标机运行时依赖分别考虑 `DEPENDS` 与 `RDEPENDS`。在 Buildroot 中，用 `make savedefconfig` 保存偏离默认值的配置，同时保留产生这些默认值的源码版本。三个系统都可能成功编译一个从未被装入发布镜像的程序。

## 3. 管理板型差异

若只更换设备树和启动参数，把差异放在板级定义。若客户要求不同服务组合，单独维护镜像选择和默认配置。让通用驱动保留一份，板级补丁记录适用范围。共享缓存可以缩短重建时间，复现时仍需保存输入。

一份可复查的构建记录至少包括源码提交、外部层或软件源的提交、补丁顺序、完整配置、构建环境和交付物摘要。比较两次结果时先找清单差异，再看时间戳、路径、压缩与签名导致的二进制差异。

## 4. 基础验证

在 OpenWrt `v24.10.0` 的只读源码副本中，把 `feeds.conf.default` 和 MT7622 发布目录的 `feeds.buildinfo` 对照。以两文件路径为参数运行 `diff -u feeds.conf.default feeds.buildinfo`，文件位置按下载目录调整。

本次查阅的两个文件内容一致，均列出 `packages`、`luci`、`routing` 和 `telephony` 的固定提交。**预期结果**是换用跟随分支的源后，即使沿用同一配置，也可能解析出不同依赖。只读比较，无构建环境需要清理。

## 5. 本章小结

选择构建体系时，从板型数量、产品差异、包维护方式和版本复现成本出发。能找到输入、规则和最终交付物，才便于判断一次变更影响哪些设备。

## 6. TODO

- [ ] 为同一小程序记录三套系统的构建依赖、镜像选择与最终文件清单。

## 7. 参考资料

- 构建手册 · [Buildroot 用户手册](https://buildroot.org/downloads/manual/manual.html)、[Yocto 5.0.5 构建概念](https://docs.yoctoproject.org/5.0.5/overview-manual/concepts.html)、[Yocto 5.0.5 变量表](https://docs.yoctoproject.org/5.0.5/ref-manual/variables.html)。
- OpenWrt `v24.10.0` · [`feeds.conf.default`](https://raw.githubusercontent.com/openwrt/openwrt/v24.10.0/feeds.conf.default)、[发布版 feeds.buildinfo](https://downloads.openwrt.org/releases/24.10.0/targets/mediatek/mt7622/feeds.buildinfo)、[`include/toplevel.mk`](https://raw.githubusercontent.com/openwrt/openwrt/v24.10.0/include/toplevel.mk)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](123-cross-compilation-bootloader-and-bsp.md) · [下一章](125-openwrt-packages-and-firmware.md)
