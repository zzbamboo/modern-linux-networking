# 第七篇：嵌入式 Linux 路由器研发与产品工程

## 本篇定位

从路由器的实际数据路径出发，解释硬件选型、交换与卸载、网络功能集成、远程恢复及整机验收。

## 前置知识

第四、五篇，以及产品所需的第六篇专题。

## 内容边界

采用通用 Linux 接口和数据路径解释机制，具体板级描述与驱动只作为源码阅读例子。实际能力取决于设备、驱动和产品配置。

## 阅读入口

第 121—137 章共 17 章。完整章序和章首状态见[全书目录](../SUMMARY.md)所列各章。

从[第 121 章](121-embedded-router-architecture-and-platforms.md)的一台四 LAN、一 WAN 路由器开始，先读物理连接，再跟踪每种业务经过的处理位置，最后回到[第 137 章](137-embedded-router-integration-and-validation.md)检验最初的选型假设。

| 问题 | 阅读入口 |
| --- | --- |
| 同一颗交换芯片上的五个网口怎样连接主机 | [第 122 章](122-router-soc-and-hardware-datapaths.md)的端口图和[第 123 章](123-device-tree-networking.md)的设备树 |
| 链路正常，为什么主机仍抓不到包 | [第 124 章](124-ethernet-mac-driver-and-dma-debugging.md)的 DMA、[第 127 章](127-dsa-and-bridge-vlan-integration.md)的端口标签和[第 128 章](128-switchdev-devlink-and-offload-state.md)的卸载状态 |
| 加速后如何保留限速、访客隔离与代理策略 | [第 129 章](129-soc-flow-acceleration-and-hardware-qos.md)、[第 131 章](131-hostapd-wpa-supplicant-and-wifi.md)和[第 132 章](132-proxy-vpn-and-offload-integration.md)分别核对实际处理位置 |
| 远程变更或升级失败，设备由谁恢复 | [第 133 章](133-configuration-state-and-remote-operations.md)的确认期限、[第 134 章](134-firmware-partitions-and-reliable-upgrades.md)的试启动和[第 136 章](136-router-logging-and-hardware-software-debugging.md)的日志证据 |

板级与驱动示例取自 Linux `v6.1.194`，实际样机在[样机实验](../labs/router-validation/README.md)中记录其内核、驱动和固件。三组离线算例及设备树只读检索已运行，[样机验证](../labs/router-validation/README.md)未执行。

[返回项目首页](../README.md)
