# 第四篇：Linux 软件路由器与网络服务

## 本篇定位

将交换、路由、防火墙、地址分配和 DNS 等服务组成通用 Linux 软件路由器。

## 前置知识

第二篇二层网络与第三篇双栈 IP 路由。

## 内容边界

本篇讲功能组合与配置验证；源码进入第五篇，代理与异地组网进入第六篇，OpenWrt 产品集成进入第七篇。

## 阅读入口

本篇第 37—51 章均已建立 V0.2 知识笔记初稿。章序与章节链接统一在[全书目录](../SUMMARY.md)维护。

从[第 37 章](37-linux-router-architecture.md)的 LAN/WAN 地址规划开始，沿同一条路径比较网关本机服务、跨网段转发与地址转换。[第 51 章](51-linux-router-integration-lab.md)配套的[软件路由器实验](../labs/linux-router/README.md)复用第三篇的双栈拓扑，增加访问控制、DNS 缓存和可选的地址伪装、软件流表对照。

Linux 网络实验均未验证。[第 43 章](43-dhcp-and-prefix-delegation.md)和[第 49 章](49-ipv6-router-and-transition.md)的离线地址计算已在 Python 3.9.6 上运行通过。

[返回项目首页](../README.md)
