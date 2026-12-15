# 第七篇：嵌入式 Linux 路由器研发与产品工程

## 本篇定位

完成从硬件平台、驱动和系统管理到网络功能集成、可靠升级及产品验证的研发知识体系。

## 前置知识

第四、五篇，以及产品所需的第六篇专题。

## 内容边界

本篇聚焦平台与产品工程，明确主线和厂商内核差异、硬件能力以及软件与硬件状态协同。

## 阅读入口

第 121—142 章共 22 章，均已建立 V0.2 知识笔记初稿。完整章序见[全书目录](../SUMMARY.md)。

从[第 121 章](121-embedded-router-architecture-and-platforms.md)的一台四 LAN、一 WAN 路由器开始，先读物理连接，再跟踪每种业务经过的处理位置，最后回到[第 142 章](142-embedded-router-integration-and-validation.md)检验最初的选型假设。

| 问题 | 阅读入口 |
| --- | --- |
| 同一颗交换芯片上的五个网口怎样连接主机 | [第 122 章](122-router-soc-and-hardware-datapaths.md)的端口图和[第 128 章](128-device-tree-networking.md)的设备树 |
| 固件里装了什么，为什么配置已保存却没有生效 | [第 125 章](125-openwrt-packages-and-firmware.md)的镜像清单、[第 126 章](126-uci-ubus-netifd-and-procd.md)的接口状态和[第 127 章](127-firewall4-and-policy-generation.md)的规则生成 |
| 链路正常，为什么主机仍抓不到包 | [第 129 章](129-ethernet-mac-driver-and-dma-debugging.md)的 DMA、[第 132 章](132-dsa-and-bridge-vlan-integration.md)的端口标签和[第 133 章](133-switchdev-devlink-and-offload-state.md)的卸载状态 |
| 加速后如何保留限速、访客隔离与代理策略 | [第 134 章](134-soc-flow-acceleration-and-hardware-qos.md)、[第 136 章](136-hostapd-wpa-supplicant-and-wifi.md)和[第 137 章](137-proxy-vpn-and-offload-integration.md)分别核对实际处理位置 |
| 远程变更或升级失败，设备由谁恢复 | [第 138 章](138-configuration-state-and-remote-operations.md)的确认期限、[第 139 章](139-firmware-partitions-and-reliable-upgrades.md)的试启动和[第 141 章](141-router-logging-and-hardware-software-debugging.md)的日志证据 |

板级与驱动示例取自 Linux `v6.1.194`。构建与管理示例采用 OpenWrt `v24.10.0`，其 MT7622 目标使用 Linux 6.6.73 和发行版补丁。两者的[版本与核对范围](../docs/version-baseline.md)分别记录。已运行三组离线算例及设备树只读检索，未交叉编译或执行[样机验证](../labs/router-validation/README.md)。

[返回项目首页](../README.md)
