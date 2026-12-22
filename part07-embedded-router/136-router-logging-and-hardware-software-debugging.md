# 第 136 章 路由器日志、软硬件调试与故障定位

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Linux `v6.1.194` 链路统计与 ramoops，iproute2 `v6.1.0`、ethtool 在线手册。
> 实验状态：未验证，未采集设备日志或触发故障重启。

## 1. 概述

用户说「路由器每晚断网一次」。如果安装了自动重启脚本，早上的系统日志可能只剩重启后的正常状态。排查要先把「整机重启」「接口重连」「业务超时」拆成可以分别验证的事件。本章看如何给证据标上同一轮启动和同一段时间。

## 2. 定位与设计目标

故障定位的前提是证据可对齐：同一时间、同一启动周期、同一采样位置。设计目标是把「发生了什么」拆成可独立验证的事件，并保留能排除相邻假设的对照——而不是在自动重启后只剩一段干净日志。

## 3. 软硬件分工与数据路径

### 给证据标上同一轮启动和同一段时间

记录设备代号、板修订、镜像摘要、配置代次、启动标识和采样位置。一次启动内用单调时间排序，跨设备比较时记录墙钟偏差和同步状态——刚联网完成校时可能让墙钟跳变。串口采集机另记接收时间，保留启动固件到用户空间的连续记录。

| 首个异常 | 优先找的证据 | 下一步对照 |
| --- | --- | --- |
| 整机重新出现启动日志 | 复位原因、上一次内核末尾信息、供电和温度记录 | 区分看门狗、异常退出和掉电，见[第 135 章](135-router-security-credentials-and-reliability.md) |
| 仅一个面板口载波变化 | 本端与对端的速率、协商和错误增量 | 线缆、PHY 和[第 125 章](125-phy-mdio-and-interface-timing.md)的板内时序 |
| 多个端口同时停流，载波稳定 | CPU 口、共享 DMA、队列及中断变化 | 对照[第 124 章](124-ethernet-mac-driver-and-dma-debugging.md)的接收补环与发送回收 |
| 地址仍在，仅部分业务失败 | 选路、连接状态、DNS、策略和硬件命中 | 固定目的地址与端口，分别验证直达、代理和隧道 |

## 4. 关键状态与生命周期

### 统计和重启记录的边界

`rtnl_link_stats64` 的 `rx_errors` 包含 CRC 等子项，不能把总数和各子项再次相加；`tx_packets` 增长可表示主机成功交给设备，远端收到多少仍要查对端。计数器清零、设备重建和回绕会使简单相减失效，应在断点重新采基线。

持久存储接口（pstore）可用 `ramoops` 把部分崩溃记录写入预留内存。先确认内核配置、保留区、记录类型和平台复位后内存是否保留；若已挂载，可在 `/sys/fs/pstore/` 查找 `dmesg-ramoops-*`。完全断电可能丢失内容，采集服务也可能已转存记录——**没有文件不能排除曾经崩溃**。

## 5. 观测、调试与验证入口

### 用同一窗口定位首个分歧

例如全屋报断网时，先核对启动标识是否变化：标识相同且同桥访问仍正常，说明至少那条二层路径可用；若本机网关探测也成功，再比较发往上联端点的请求与回包。没有出口请求时查路由、策略和发送队列，有出口请求但没有回包时查下一跳和回程。若关闭卸载后主机才出现预期抓包，结合端点计数判断原先是观测覆盖不足还是路径行为真的改变。

对同一接口记录采样起止值，以及每个计数器的来源和单位。故障报告标出最后一次正常样本、首次失败、恢复动作和稳定成功四个时间点。

## 6. 边界与失败模式

- **自动重启抹掉现场**：日志只剩重启后状态，要区分「重启」与「业务超时」是不同事件。
- **计数器清零/回绕/重建**：简单相减失效，需在断点重新采基线。
- **pstore 会丢失**：完全断电可能丢内容，没有文件不能证明没崩溃。
- **时钟跳变**：刚校时会使墙钟跳变，一次启动内用单调时间。

## 7. 基础验证

在[样机实验](../labs/router-validation/README.md)的独立控制台上，空载先记录 `ip -s -s link show`、`ethtool -S DEV` 与 `/proc/interrupts`；同时启动 `ip monitor link`，在端点连续发起带序号的探测；按实验只断开测试上联，恢复后再采一组。**预期结果**是管理控制台仍能记录上联变化，端点失败和恢复可与对应事件对齐。本实验未验证。

## 8. 本章小结

按首次异常所在层定位，保留能排除相邻假设的对照。重启前后的日志缺口、时钟跳变和计数器重置都应明示。

## 9. TODO

- [ ] 分别补一组载波中断与服务进程重启样本，验证日志限速、轮转和隐私过滤没有删掉关键事件。

## 10. 参考资料

- Linux `v6.1.194` · [`include/uapi/linux/if_link.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/if_link.h?h=v6.1.194#n42)、[`Documentation/networking/statistics.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/statistics.rst?h=v6.1.194)、[`Documentation/admin-guide/ramoops.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/admin-guide/ramoops.rst?h=v6.1.194#n138)、[`fs/pstore/ram.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/fs/pstore/ram.c?h=v6.1.194#n307)。
- 观测工具 · [`ip-monitor.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-monitor.8?h=v6.1.0)、[`ip-link.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0)、[ethtool(8)](https://man7.org/linux/man-pages/man8/ethtool.8.html)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](135-router-security-credentials-and-reliability.md) · [下一章](137-embedded-router-integration-and-validation.md)
