# 第五篇：Linux 网络子系统与内核实现

## 本篇定位

通过核心对象、执行上下文和数据包路径理解 Linux 网络子系统，建立可追溯的源码索引。

## 前置知识

前四篇的行为模型，以及 C 语言、内存管理和内核开发基础；具体源码版本须按技术基线记录。

## 内容边界

本篇讲通用内核机制；不重复协议配置，不展开具体 SoC 寄存器、板级适配或厂商专有驱动。

## 阅读入口

本篇第 52—74 章已完成 V0.3 技术原理扩写和复核。章序与章节链接见[全书目录](../SUMMARY.md)。

首次阅读可从[第 52 章](52-kernel-source-reading.md)准备 Linux `v6.1.194` 源码，先查对象归属和回调注册，再沿一条具体路径追踪。各章源码表直接链接到稳定树对应文件，核对范围见[内核资料](../references/kernel.md)。

如果从现象入手，可以用 R 收到的同一个 IPv4 请求串起四个问题。

| 问题 | 阅读入口 |
| --- | --- |
| 接收时谁能接管这个包 | [第 61 章](61-packet-receive-path.md)的设备处理与协议分派 |
| R 自己应答还是把包转出去 | [第 66 章](66-ipv4-stack-internals.md)的目的对象与[第 68 章](68-fib-and-ip-forwarding-internals.md)的查找结果 |
| 选定出口之后还要等什么 | [第 65 章](65-neighbor-state-machine.md)的邻居解析与[第 62 章](62-packet-transmit-path.md)的发送队列 |
| 如何确认在哪一步出现差异 | [第 74 章](74-kernel-network-debugging-and-regression.md)与[内核收发跟踪实验](../labs/kernel-tracing/README.md) |

复核以 Linux `v6.1.194` 发布包为依据，已完成书稿、示例语法、离线算例及跟踪脚本模拟检查。Linux 内核构建、物理网卡收发及网络实验均未验证。核对范围见[版本基线](../docs/version-baseline.md)，运行条件与清理步骤见[实验索引](../labs/README.md)。

[返回项目首页](../README.md)
