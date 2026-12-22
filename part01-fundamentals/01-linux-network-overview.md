# 第 1 章 Linux 网络全景与全书学习路线

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`；Linux 6.1 系列文档作为辅助资料。
> 源码核对状态：已按发布包核对网络对象、路由 Netlink 和 IPv4 入站选路入口。
> 实验状态：本章 Linux 观察命令未运行，未验证。

## 1. 概述

在一台 Linux 路由器的入接口抓包，能看到客户端发来的两种请求。一种发给路由器自己的地址，另一种发给它后面的主机。两个请求从同一个接口进入，为什么一个由路由器回答，另一个却从另一侧发出？

同一台 Linux 机器可以是通信端点、二层交换机、IP 路由器或代理。要确定某次通信中它扮演什么角色，可以先问三个问题：**谁维护配置和运行状态？报文在哪一步被交付或转发？哪个观察点能验证这一步？**

## 2. 基本概念

| 概念 | 含义 |
| --- | --- |
| 网络协议 | 通信双方遵循的报文格式和交互规则，如 Ethernet、IP、TCP、UDP |
| 协议栈 | 协同处理协议的实现；Linux 内核提供常用 TCP/IP 协议栈，部分方案也在用户空间实现协议栈 |
| 数据平面（Data Plane） | 对当前这份帧或数据包执行查找和交付。路由程序预先安装下一跳，实际转发时使用这个结果；代理进程读入和转交应用字节时也在数据平面上工作 |
| 控制平面（Control Plane） | 建立和更新转发所需状态，例如路由守护进程计算路由并安装到内核 |
| 网络设备 | Linux 对物理网卡接口、Veth、Loopback 等接口的统一抽象 |
| 网络命名空间（Network Namespace） | 隔离接口、路由表、Socket 端口及防火墙规则等网络资源 |

用户空间与内核空间描述代码执行的位置，控制平面与数据平面描述功能职责。代理进程也处理实际流量，因此用户空间程序同样可以承担数据平面功能。

Socket 是应用使用网络协议栈的重要接口，见 [socket(7)](https://man7.org/linux/man-pages/man7/socket.7.html)。网络命名空间的隔离范围见 [network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html)。

## 3. 工作原理

### 3.1 配置怎样成为转发依据

管理员用 `ip` 配置地址和路由，路由守护进程也可以安装选出的路由。路由 Netlink 将这些请求送到内核，内核保存接口、地址和路由状态。后续收发使用已经安装的状态。管理工具退出后，配置仍可被使用，直到相应条目被更新、删除或其生命周期结束。配置接口见[第 7 章](07-iproute2-and-network-configuration.md)，消息机制见[第 12 章](12-netlink-fundamentals.md)。

有些状态随流量产生。路由查找选出 Ethernet 出口和下一跳后，邻居子系统在该接口上解析下一跳的链路层地址。以 IPv4 为例，缺少可用映射时，内核可以发出地址解析协议（Address Resolution Protocol，ARP）请求，学习应答中的 MAC 地址，并维护缓存及可达状态。拥有一条路由后，仍需要该下一跳能够通过当前链路交付。详见[第 26 章](../part03-layer3/26-arp-ndp-and-neighbors.md)。[RFC 826](https://www.rfc-editor.org/rfc/rfc826.html)

下图描述普通软件路径中各组件的交互关系。实际设备还可能通过驱动和硬件卸载处理一部分流量，具体范围见[第 122 章](../part07-embedded-router/122-router-soc-and-hardware-datapaths.md)。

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
    C -. 路由 Netlink 等接口 .-> F
    S <--> F
    F <--> D
    D <--> P[物理网络或虚拟网络对端]
```

### 3.2 同一入接口上的两条路径

沿用[单跳转发实验](../labs/ipv4-forwarding/README.md)的拓扑。主机 A（`192.0.2.1`）连到路由器 R 的 `r0`（`192.0.2.254`），R 的 `r1` 连到另一网段的主机 B（`198.51.100.2`）。A 有一条经 R 到 B 所在网段的路由，B 也有回到 A 所在网段的路由。假设链路和邻居可用，策略允许这些 ICMP Echo 报文，R 已开启 IPv4 转发。

1. **A 请求 `192.0.2.254`。** R 在 `r0` 收到请求，入站路由判断目的地址属于本机。请求走本地交付，R 的 ICMP 处理生成一份应答，再由本地发送路径经 `r0` 发回 A。预期只在 `r0` 看到这组请求和应答。
2. **A 请求 `198.51.100.2`。** A 仍把帧交给 R 的 `r0`，因为 R 是去 B 的下一跳。R 看到目的 IP 属于另一网段，选 `r1` 转发，B 收到后生成应答。预期在 `r0` 和 `r1` 都能找到同一个请求。如何对照两个帧，见[第 2 章](02-network-models-and-encapsulation.md)。
3. **关闭 R 的 `r0` 入站 IPv4 转发。** 其余条件保持一致时，发给 R 的请求仍可在本地交付。发给 B 的请求在 `r0` 仍可见，`r1` 则不会发出对应的转发请求。因此，能收到网关自己的 Echo 应答，只能验证这次到网关的往返。

这两组请求体现了三类常见 IP 路径。ICMP 可由内核处理，普通 TCP/UDP 应用经 Socket 收发。

| 路径 | 概念流程 | 本机角色 |
| --- | --- | --- |
| 本地接收 | 入站设备 → IP 本地交付 → ICMP 处理或传输层与 Socket | 本机是通信终点 |
| 本地发送 | 本机内核协议或应用 Socket → IP 输出处理 → 出站设备 | 本机是通信起点 |
| IP 转发 | 入站设备 → 路由与转发处理 → 出站设备 | 本机将流量送往其他节点 |

实际路径还可能涉及过滤、连接跟踪、地址转换和流量调度。[二层网桥](../part02-layer2/16-linux-bridge.md)根据二层转发数据库（Forwarding Database，FDB）中的 MAC 地址等信息选端口。[普通 TCP 代理](../part06-advanced-networking/82-proxy-architecture-and-tls.md)接收入站连接，并另建一条出站连接。看到报文经过本机时，可用目的 IP、出入接口和 Socket 状态区分这些角色。详细路径在[第 14 章](14-packet-path-overview.md)展开。

### 3.3 让一次请求贯穿控制平面和数据平面

假设 A 发往 B 的第一个请求没有得到应答。先固定观察对象为 A 发出的那一个 Echo 请求，记下源、目的、标识符和序号。在 A 查到经 R 的路由，只能推导 A 将尝试把包送给 R。若 A 反复询问 R 的 MAC，R 却始终收不到 IP 请求，阻塞点还在第一条链路；此时更改 R 到 B 的路由无法让等待解析的包越过这一跳。

再设 R 已在两个接口看见同一请求，B 也收到，但 A 没有看见应答。这组条件已排除去程的两次链路交付。下一项有区分力的观察是 B 有没有生成应答、把它交给哪个下一跳。正向抓包中的源地址成为回程的查找目标。把学习顺序放在这次故障上，先用第二、三篇解释包到了哪里，再用第四、五篇说明谁作出决定，就能避免在尚未经过的组件里找原因。

## 4. Linux 实现概览

| 技术层面 | 代表性机制或工具 | 学习时关注的问题 |
| --- | --- | --- |
| 接口与链路 | 网络设备、驱动、`ip link`、`ethtool` | 流量从哪里进入和离开，链路是否正常 |
| 二层交换 | Bridge、VLAN、FDB、`bridge` | 广播域如何划分，帧转发到哪个端口 |
| IP 网络 | IPv4/IPv6、邻居表、转发信息库（Forwarding Information Base，FIB） | `ip route get` 查路径，`ip neigh` 查出口接口上的下一跳映射 |
| 路由器策略 | Netfilter、Conntrack、nftables | 哪些流量允许通过，连接及 NAT 状态如何维护 |
| 应用与虚拟网络 | Socket、TUN/TAP、网络命名空间 | 流量交给哪个程序或隔离网络环境 |
| 调度与观测 | TC、`ss`、`tcpdump`、内核 Tracepoint | 流量如何排队，现象和丢包从哪里观察 |

先建立协议、工具与实验基础，再按要解决的问题选择后续篇章。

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

按 Linux 6.1.194 发布包核对下列入口，链接固定到稳定树 Tag `v6.1.194`。发布 Commit 与归档核对依据见[版本基线](../docs/version-baseline.md)。

| 路径 | 用途 |
| --- | --- |
| [`net/`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net?h=v6.1.194)、[`net/Makefile`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/Makefile?h=v6.1.194#n9) | 从构建目标找到 `socket.o`、`core/` 和受 `CONFIG_INET` 控制的 `ipv4/` |
| [`include/linux/netdevice.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/netdevice.h?h=v6.1.194#n2042) | 网络设备对象 `struct net_device` 与设备操作表 `struct net_device_ops` |
| [`include/linux/skbuff.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/skbuff.h?h=v6.1.194#n851) | 数据包缓冲对象 `struct sk_buff`，可结合 `skb_is_nonlinear()` 判断是否有非线性数据 |
| [`net/core/rtnetlink.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/rtnetlink.c?h=v6.1.194#n6060) | `rtnetlink_rcv_msg()` 按消息类型与协议族选择处理入口 |
| [`net/ipv4/route.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/route.c?h=v6.1.194#n2384) | `ip_route_input_slow()` 的查找结果可进入 `RTN_LOCAL` 分支，其后才检查转发条件 |

`struct sk_buff` 描述数据包元数据并关联实际数据缓冲，不宜简单理解为一段连续报文字节。网络设备和缓冲对象的生命周期分别留待[第 55 章](../part05-kernel-networking/55-net-device-lifecycle.md)与[第 56 章](../part05-kernel-networking/56-skbuff-page-pool-and-memory.md)学习。

## 6. 基础实验

目标：观察当前网络命名空间中的接口、地址、路由和监听 Socket，建立工具与对象的对应关系。

目标环境为运行 Linux 6.1.194 的自有或授权虚拟机，安装 iproute2。命令选项按 iproute2 `v6.1.0` 手册核对，Linux 实验环境中的实际安装版本待记录。以下操作只查询当前状态，尚未在目标环境运行。[工具资料](../references/projects.md)

```sh
# 运行中的内核版本
uname -r

# 接口与地址
ip -br link
ip -br address

# 当前命名空间主路由表中的 IPv4/IPv6 路由
ip -4 route show table main
ip -6 route show table main

# IPv4 策略规则与当前邻居缓存
ip -4 rule show
ip -4 neigh show

# 监听中的 TCP Socket
ss -lnt
```

预期结果与检查方法：

- 对照接口列表和地址列表，区分链路状态与 IP 配置；没有地址不等于接口不存在。
- 查看主路由表是否包含直连或默认路由；某张表为空属于可能结果，策略路由还可能使用其他表。
- 用 `ip -4 neigh show` 观察网关等邻居的接口、链路层地址和状态。刚启动或未与邻居通信时，缓存可以为空。区分配置查询和真实流量时，在[单跳转发实验](../labs/ipv4-forwarding/README.md)中先查路径，再对照 `r0`、`r1` 的抓包。
- 观察监听地址与端口；没有 TCP 监听项也是可能结果，不能据此判定系统完全没有网络活动。
- 记录实际内核和 iproute2 版本，留待[第 5 章](05-network-lab-environment.md)建立统一实验环境。

清理：本节仅查询，无新增实验资源。命令含义参考 [ip(8)](https://man7.org/linux/man-pages/man8/ip.8.html)与 [ss(8)](https://man7.org/linux/man-pages/man8/ss.8.html)；手册查阅不等同于运行验证。

## 7. 本章小结

两个请求都可以进入 R 的 `r0`，接下来的路径由目的 IP 和 R 的入站路由结果决定。网关可应答发给自己的请求。转发到 B 还需要入接口允许转发、出口路径和下一跳可用。用路由和邻居查询查依据，再用 `r0`、`r1` 的抓包查结果。

## 8. TODO

- [ ] 在统一 Linux 实验环境运行观察命令，记录实际版本和现象。
- [x] 将全书内核基线固定为 Linux 6.1.194，并记录发布 Commit。
- [x] 按 Linux `v6.1.194` 复核本章源码入口，补充[术语表](../appendices/glossary.md)和[源码索引](../appendices/source-index.md)。
- [ ] 运行[单跳转发实验](../labs/ipv4-forwarding/README.md)，记录本地交付与转发在两个接口上的实际差异。

## 9. 参考资料

- [Linux 6.1 Networking](https://docs.kernel.org/6.1/networking/index.html)：网络子系统文档入口。
- [Linux 6.1 Network Devices](https://docs.kernel.org/6.1/networking/netdevices.html)：网络设备模型与生命周期。
- [Linux 稳定树 `v6.1.194`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/?h=v6.1.194)：全书固定的源码版本，具体入口及复核状态见第 5 节。
- [Linux 6.1.194 官方变更记录](https://cdn.kernel.org/pub/linux/kernel/v6.x/ChangeLog-6.1.194)：发布版本及 Commit 的核对依据。
- [socket(7)](https://man7.org/linux/man-pages/man7/socket.7.html)、[network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html)：查阅时标注 Linux man-pages 6.19，独立于内核版本。
- [ip(8)](https://man7.org/linux/man-pages/man8/ip.8.html)、[ss(8)](https://man7.org/linux/man-pages/man8/ss.8.html)：在线 iproute2 工具手册，所查页面未固定为实验安装版本。
- [RFC 826](https://www.rfc-editor.org/rfc/rfc826.html)、[RFC 1812 第 5.2.3 节](https://www.rfc-editor.org/rfc/rfc1812.html#section-5.2.3)：链路地址解析与 IPv4 路由器的本地交付判断。

资料于 2026-12-11 首次查阅，2026-12-17 补查入站路由、邻居和工具入口。补丁版本源码复核范围见[内核与系统接口资料](../references/kernel.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [下一章](02-network-models-and-encapsulation.md)
