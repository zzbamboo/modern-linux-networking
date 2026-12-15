# 第 1 章 Linux 网络全景与全书学习路线

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`；Linux 6.1 系列文档作为辅助资料。
> 源码核对状态：已按发布包核对网络目录、设备和数据包缓冲对象的定义。
> 实验状态：本章 Linux 观察命令未运行，未验证。

## 1. 概述

Linux 网络涉及协议、内核、用户空间程序和硬件。本章先建立整体地图，后续学习持续围绕三个问题展开：**配置由谁维护、数据经过哪里、结果如何观察。**

同一台 Linux 机器可以同时运行应用、执行二层交换或 IP 转发、提供代理服务。理解这些角色的区别，有助于把协议现象、系统配置和具体实现联系起来。

## 2. 基本概念

| 概念 | 含义 |
| --- | --- |
| 网络协议 | 通信双方遵循的报文格式和交互规则，如 Ethernet、IP、TCP、UDP |
| 协议栈 | 协同处理协议的实现；Linux 内核提供常用 TCP/IP 协议栈，部分方案也在用户空间实现协议栈 |
| 数据平面（Data Plane） | 对实际流量进行接收、查找、过滤、排队、转发或交付 |
| 控制平面（Control Plane） | 建立和更新转发所需状态，例如路由守护进程计算路由并安装到内核 |
| 网络设备 | Linux 对物理接口及虚拟接口等对象的抽象，不等同于一张物理网卡 |
| 网络命名空间（Network Namespace） | 隔离接口、路由表、Socket 端口及防火墙规则等网络资源 |

用户空间与内核空间描述代码执行的位置，控制平面与数据平面描述功能职责。代理进程也处理实际流量，因此用户空间程序同样可以承担数据平面功能。

Socket 是应用使用网络协议栈的重要接口，见 [socket(7)](https://man7.org/linux/man-pages/man7/socket.7.html)。网络命名空间的隔离范围见 [network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html)。

## 3. 工作原理

下面是 Linux 常见内核网络路径的概念关系，箭头表示交互关系，不代表逐包执行顺序，也未列出全部旁路和硬件卸载路径。

```mermaid
flowchart TB
    subgraph U[用户空间]
        A[应用与代理程序]
        C[管理工具与路由守护进程]
    end
    subgraph K[内核空间]
        S[Socket 与 TCP/IP 协议处理]
        F[交换、路由、防火墙与队列]
        D[网络设备与驱动接口]
    end
    A <-->|Socket 接口| S
    C -. 配置、查询与事件 .-> F
    S <--> F
    F <--> D
    D <--> P[物理网络或虚拟网络对端]
```

以常见 TCP/UDP 通信为例，先区分三类典型的 IP 数据路径：

| 路径 | 概念流程 | 本机角色 |
| --- | --- | --- |
| 本地接收 | 入站设备 → IP 与传输层处理 → Socket → 应用 | 本机是通信终点 |
| 本地发送 | 应用 → Socket → 协议与路由处理 → 出站设备 | 本机是通信起点 |
| IP 转发 | 入站设备 → 路由与转发处理 → 出站设备 | 本机将流量送往其他节点 |

实际路径还可能涉及过滤、连接跟踪、地址转换和流量调度。二层 Bridge 主要依据 MAC 地址等二层状态转发；TCP 代理通常接收入站连接并另建出站连接。它们需要分别分析，不能仅凭“流量经过本机”推断处理方式。详细路径在[第 14 章](14-packet-path-overview.md)展开。

## 4. Linux 实现概览

| 技术层面 | 代表性机制或工具 | 学习时关注的问题 |
| --- | --- | --- |
| 接口与链路 | 网络设备、驱动、`ip link`、`ethtool` | 流量从哪里进入和离开，链路是否正常 |
| 二层交换 | Bridge、VLAN、FDB、`bridge` | 广播域如何划分，帧转发到哪个端口 |
| IP 网络 | IPv4/IPv6、Neighbor、FIB、`ip route` | 下一跳是什么，如何到达下一跳 |
| 路由器策略 | Netfilter、Conntrack、nftables | 哪些流量允许通过，连接及 NAT 状态如何维护 |
| 应用与虚拟网络 | Socket、TUN/TAP、网络命名空间 | 流量交给哪个程序或隔离网络环境 |
| 调度与观测 | TC、`ss`、`tcpdump`、内核 Tracepoint | 流量如何排队，现象和丢包从哪里观察 |

学习路线按七篇推进：

| 篇章 | 核心问题 |
| --- | --- |
| [第一篇](README.md) | 如何建立协议、接口、工具和实验方法的基础 |
| [第二篇](../part02-layer2/README.md) | Linux 如何完成二层交换与链路组织 |
| [第三篇](../part03-layer3/README.md) | IP 寻址、邻居发现和路由选择如何协同 |
| [第四篇](../part04-linux-router/README.md) | 如何将这些能力组成完整软件路由器 |
| [第五篇](../part05-kernel-networking/README.md) | 内核对象与执行路径如何实现上述行为 |
| [第六篇](../part06-advanced-networking/README.md) | 如何构建代理、异地组网及高级数据平面 |
| [第七篇](../part07-embedded-router/README.md) | 如何在具体硬件上完成系统集成和产品验证 |

配置与应用实践可以先学习前四篇，再按需要进入第六篇；源码问题查阅第五篇，平台和驱动研发进一步进入第七篇。各专题的内核入口可从 [Linux 6.1 网络文档](https://docs.kernel.org/6.1/networking/index.html)检索。

## 5. 内核源码索引

2026-12-15 按 Linux 6.1.194 发布包核对下列入口，链接固定到稳定树 Tag `v6.1.194`。发布 Commit 与归档核对依据见[版本基线](../docs/version-baseline.md)。

| 路径 | 用途 |
| --- | --- |
| [`net/`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net?h=v6.1.194)、[`net/Makefile`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/Makefile?h=v6.1.194#n9) | 从构建目标找到 `socket.o`、`core/` 和受 `CONFIG_INET` 控制的 `ipv4/` |
| [`include/linux/netdevice.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/netdevice.h?h=v6.1.194#n2042) | 网络设备对象 `struct net_device` 与设备操作表 `struct net_device_ops` |
| [`include/linux/skbuff.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/skbuff.h?h=v6.1.194#n851) | 数据包缓冲对象 `struct sk_buff`，可结合 `skb_is_nonlinear()` 判断是否有非线性数据 |

`struct sk_buff` 描述数据包元数据并关联实际数据缓冲，不宜简单理解为一段连续报文字节。网络设备和缓冲对象的生命周期分别留待[第 55 章](../part05-kernel-networking/55-net-device-lifecycle.md)与[第 56 章](../part05-kernel-networking/56-skbuff-page-pool-and-memory.md)学习。

## 6. 基础实验

目标：观察当前网络命名空间中的接口、地址、路由和监听 Socket，建立工具与对象的对应关系。

目标环境：运行 Linux 6.1.194 的自有或授权虚拟机，安装 iproute2。下面均为查询命令，不创建实验资源。本章尚未在该环境实际运行，不提供实测输出。macOS 编辑环境不能代替 Linux 验证环境。

```sh
# 运行中的内核版本
uname -r

# 接口与地址
ip -br link
ip -br address

# 当前命名空间主路由表中的 IPv4/IPv6 路由
ip -4 route show table main
ip -6 route show table main

# 监听中的 TCP Socket
ss -lnt
```

预期结果与检查方法：

- 对照接口列表和地址列表，区分链路状态与 IP 配置；没有地址不等于接口不存在。
- 查看主路由表是否包含直连或默认路由；某张表为空属于可能结果，策略路由还可能使用其他表。
- 观察监听地址与端口；没有 TCP 监听项也是可能结果，不能据此判定系统完全没有网络活动。
- 记录实际内核和 iproute2 版本，留待[第 5 章](05-network-lab-environment.md)建立统一实验环境。

清理：本节仅查询，无新增实验资源。命令含义参考 [ip(8)](https://man7.org/linux/man-pages/man8/ip.8.html)与 [ss(8)](https://man7.org/linux/man-pages/man8/ss.8.html)；手册查阅不等同于运行验证。

## 7. 本章小结

Linux 网络可以从协议、执行位置、功能平面和数据路径四个角度理解。先区分本地收发、二层交换、IP 转发和代理处理，再用配置及观测工具连接现象，最后进入源码与硬件实现。

## 8. TODO

- [ ] 在统一 Linux 实验环境运行观察命令，记录实际版本和现象。
- [x] 将全书内核基线固定为 Linux 6.1.194，并记录发布 Commit。
- [x] 按 Linux `v6.1.194` 复核本章源码入口，补充[术语表](../appendices/glossary.md)和[源码索引](../appendices/source-index.md)。
- [ ] 结合[第 14 章](14-packet-path-overview.md)的[单跳实验](../labs/ipv4-forwarding/README.md)，记录本地交付与转发的双侧抓包差异。

## 9. 参考资料

- [Linux 6.1 Networking](https://docs.kernel.org/6.1/networking/index.html)：网络子系统文档入口。
- [Linux 6.1 Network Devices](https://docs.kernel.org/6.1/networking/netdevices.html)：网络设备模型与生命周期。
- [Linux 稳定树 `v6.1.194`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/?h=v6.1.194)：全书固定的源码版本，具体入口及复核状态见第 5 节。
- [Linux 6.1.194 官方变更记录](https://cdn.kernel.org/pub/linux/kernel/v6.x/ChangeLog-6.1.194)：发布版本及 Commit 的核对依据。
- [socket(7)](https://man7.org/linux/man-pages/man7/socket.7.html)、[network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html)：查阅时标注 Linux man-pages 6.19，独立于内核版本。
- [ip(8)](https://man7.org/linux/man-pages/man8/ip.8.html)、[ss(8)](https://man7.org/linux/man-pages/man8/ss.8.html)：在线 iproute2 工具手册，所查页面未固定为实验安装版本。

以上资料首次查阅于 2026-12-11。补丁版本源码复核范围见[内核与系统接口资料](../references/kernel.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [下一章](02-network-models-and-encapsulation.md)
