# 第三篇：Linux IP 网络与路由机制

## 本篇定位

建立 IPv4/IPv6 寻址、邻居发现、路由选择和转发模型，理解多路由域与路径问题。

## 前置知识

第一篇基础与第二篇的以太网及广播域概念。

## 内容边界

本篇讲 IP 与路由行为；动态路由服务进入第四篇，FIB 和协议栈源码进入第五篇。

## 阅读入口

本篇第 24—36 章均已完成 V0.3 技术原理扩写与复核。章序与章节链接统一在[全书目录](../SUMMARY.md)维护。

可先用[IPv4 路由查找实验](../labs/routing-lookup/README.md)比较前缀、策略表和多路径选择，再用[双栈转发与故障定位实验](../labs/dual-stack-routing/README.md)对照请求与应答，按[第 36 章](36-dual-stack-routing-labs-and-troubleshooting.md)定位故障。[第 33 章](33-vrf.md)另有重叠前缀与查表回退的 VRF 实验。源码按 Linux `v6.1.194` 复核，Linux 网络实验均未验证。

[返回项目首页](../README.md)
