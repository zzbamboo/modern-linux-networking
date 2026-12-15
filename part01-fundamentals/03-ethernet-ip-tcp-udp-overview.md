# 第 3 章 Ethernet、IP、TCP 与 UDP 协议概览

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`；本章介绍协议职责与用户空间接口概览。
> 实验状态：未验证；报文长度为按首部格式推导的预期值。

## 1. 概述

Ethernet 负责当前以太网链路上的帧传送，IP 负责网络间的寻址与传送，TCP 和 UDP 为应用提供不同的传输服务。它们在同一报文中协作，但分别使用不同的地址、标识和状态。

本章建立协议之间的联系，掌握阅读抓包所需的基本首部和服务语义。封装模型见[第 2 章](02-network-models-and-encapsulation.md)，TCP 的连接、可靠传输和拥塞控制在[第 4 章](04-tcp-connections-and-congestion-control.md)展开。

## 2. 基本概念

| 协议 | 全称与职责 | 关键标识 | 数据单位 |
| --- | --- | --- | --- |
| Ethernet | 以太网，完成当前链路上的帧传送 | MAC 地址、`EtherType` | 帧 |
| IP | Internet Protocol，网际协议，提供尽力而为的包传送 | IP 地址、上层协议号 | IP 包或数据报 |
| TCP | Transmission Control Protocol，传输控制协议，提供可靠有序的字节流 | 端口、序号、确认号与连接状态 | 报文段 |
| UDP | User Datagram Protocol，用户数据报协议，提供数据报传送 | 端口、数据报长度 | UDP 数据报 |

媒体访问控制（Media Access Control，MAC）地址、IP 地址与端口属于不同的标识空间。端口需要结合传输协议理解，例如 TCP 端口号与相同数字的 UDP 端口号并不代表同一组端点。

## 3. 工作原理

### 3.1 从帧识别到应用端点

Ethernet II 首部的目的 MAC、源 MAC 和 `EtherType` 分别占 6、6、2 字节，合计 14 字节；VLAN 标签等额外封装另计。`EtherType = 0x0800` 表示承载 IPv4，`0x86DD` 表示承载 IPv6，分别见 [RFC 894](https://www.rfc-editor.org/rfc/rfc894.html) 与 [RFC 2464](https://www.rfc-editor.org/rfc/rfc2464.html)。

IPv4 的 `Protocol` 值 6 表示 TCP，17 表示 UDP。IPv6 通过 `Next Header` 链连接扩展首部和上层协议；基本首部中的 `Next Header` 不一定直接指向 TCP/UDP。[IANA 协议号表](https://www.iana.org/assignments/protocol-numbers)记录这些编号。

```mermaid
flowchart TB
    E[Ethernet II：EtherType] --> V4[IPv4：Protocol]
    E --> V6[IPv6：Next Header 链]
    V4 --> T[TCP：地址、端口与连接状态]
    V4 --> U[UDP：地址、端口与绑定状态]
    V6 --> T
    V6 --> U
    T --> A[对应 Socket 与应用]
    U --> A
```

图中仅表示 TCP/UDP 的逻辑分派。IP 还可以承载 ICMP 等协议，不能假设每个 IP 包都有 TCP/UDP 端口。

对于常见 TCP/UDP 流量，可以使用“协议、源 IP、源端口、目的 IP、目的端口”组成的五元组描述一条流。五元组有助于分析流量，但不等同于所有 Socket 的唯一匹配规则；未连接 UDP Socket 可以接收多个远端的数据，本地绑定和网络命名空间等上下文也参与端点区分。

### 3.2 IPv4 与 IPv6

IP 提供尽力而为的传送，不保证包一定到达，也不保证顺序或避免重复。需要可靠性时，应由传输层或上层协议提供相应机制。

| 项目 | IPv4 | IPv6 |
| --- | --- | --- |
| 地址长度 | 32 位 | 128 位 |
| 基本首部 | 至少 20 字节，选项使首部变长 | 固定 40 字节，附加信息使用扩展首部 |
| 长度字段 | `Total Length` 包含 IPv4 首部和载荷 | 普通报文的 `Payload Length` 不包含 40 字节基本首部，包含扩展首部 |
| 上层识别 | `Protocol` | `Next Header` 链 |
| 转发生命限制 | `TTL` | `Hop Limit` |
| IP 首部校验和 | 有，仅保护 IPv4 首部 | 基本首部没有该字段 |
| IP 分片 | 源端或路由器在允许且需要时分片 | 由源节点分片，转发路由器不执行 IP 分片 |

IPv4 基础格式依据 [RFC 791](https://www.rfc-editor.org/rfc/rfc791.html)，IPv6 依据 [RFC 8200](https://www.rfc-editor.org/rfc/rfc8200.html)。本章不讨论 IPv6 Jumbogram 等特殊长度语义。寻址、邻居发现、路由和分片分别在第三篇展开。

### 3.3 TCP 与 UDP

| 项目 | TCP | UDP |
| --- | --- | --- |
| 服务模型 | 面向连接、双向字节流 | 面向数据报的传送 |
| 应用数据边界 | 不保留应用每次写入的边界 | 保留数据报边界，接收缓冲不足可能截断 |
| 可靠性与顺序 | 通过确认、重传及排序等机制提供可靠有序传输 | 协议本身不保证送达、顺序与去重 |
| 流量与拥塞控制 | 由 TCP 提供相应机制 | UDP 本身不提供，上层按需求设计 |
| 首部长度 | 至少 20 字节，选项可扩展首部 | 固定 8 字节 |
| 应用仍需处理 | 消息定界、业务确认和错误 | 按业务需求处理丢失、乱序、重传和速率 |

TCP 首部中的端口定位通信端点，序号与确认号服务于字节流跟踪，窗口等字段参与流量控制。UDP 首部包含源端口、目的端口、长度与校验和四个字段；UDP 长度包含其 8 字节首部和载荷。规范分别见 [RFC 9293](https://www.rfc-editor.org/rfc/rfc9293.html) 和 [RFC 768](https://www.rfc-editor.org/rfc/rfc768.html)。

需要避免三个误解：

- TCP 一次 `send` 不保证对应一次 `recv`；应用需要定义消息格式与读取规则。
- TCP 可靠传输不等于对端业务已经成功执行，业务确认仍由应用协议定义。
- UDP 无连接描述的是协议服务。Linux 上可以用 `connect` 设置 UDP 默认对端，这不会建立 TCP 式握手或增加 UDP 重传机制，见 [udp(7)](https://man7.org/linux/man-pages/man7/udp.7.html)。上层也可以在 UDP 之上实现可靠传输。

## 4. Linux 实现概览

### 4.1 用户空间接口与工具

| 用户空间入口 | 用途 |
| --- | --- |
| `AF_INET`、`AF_INET6` | 选择 IPv4、IPv6 Socket 地址族 |
| TCP Socket：`SOCK_STREAM` | 使用流式接口进行普通 TCP 通信 |
| UDP Socket：`SOCK_DGRAM` | 使用数据报接口进行普通 UDP 通信 |
| `ip -4`、`ip -6` | 分别观察 IPv4、IPv6 地址与路由 |
| `ss -t`、`ss -u` | 分别观察 TCP、UDP Socket |
| `tcpdump`、Wireshark | 观察协议标识、首部字段和载荷 |

本表描述普通 IP Socket 使用方式，接口概念与[第 11 章](11-socket-programming-and-event-driven-io.md)衔接。Socket API 说明见 [socket(7)](https://man7.org/linux/man-pages/man7/socket.7.html)，在线手册版本独立于本书内核基线。

### 4.2 首部与接收分派源码索引

2026-12-15 按 Linux `v6.1.194` 发布包核对以下定义与本地交付入口。抓包字段的协议含义以对应规范为准。

| 协议 | 首部定义 | 阅读入口 |
| --- | --- | --- |
| Ethernet II | [`struct ethhdr`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/if_ether.h?h=v6.1.194#n173) | 从 `h_proto` 对照 [`eth_type_trans()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ethernet/eth.c?h=v6.1.194#n155) 对普通以太网帧的协议识别 |
| IPv4 | [`struct iphdr`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/ip.h?h=v6.1.194#n87) | `protocol` 对应的本地协议分派见 [`ip_protocol_deliver_rcu()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_input.c?h=v6.1.194#n187) |
| IPv6 | [`struct ipv6hdr`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/ipv6.h?h=v6.1.194#n118) | 从 `nexthdr` 追踪扩展首部与最终协议，见 [`ip6_protocol_deliver_rcu()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ip6_input.c?h=v6.1.194#n363) |
| TCP、UDP | [`struct tcphdr`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/tcp.h?h=v6.1.194#n25)、[`struct udphdr`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/udp.h?h=v6.1.194#n23) | 对照源端口和目的端口，再分别看 TCP 的 `seq`、`ack_seq` 和 UDP 的 `len`。IPv4 协议注册见 [`net/ipv4/af_inet.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/af_inet.c?h=v6.1.194#n2005) |

## 5. 基础实验：观察本地 UDP 数据报

目标：将一条应用消息与 UDP 首部长度、IPv4 包长度对应起来。

目标环境为 Linux 6.1.194，安装 Python 3 和 tcpdump。实验只使用本地回环地址 `127.0.0.1`，需要目标 UDP 端口 `39003` 未被占用，并拥有在 `lo` 抓包的权限。工具实际版本待运行时记录。

终端 A：先开始抓包，等待出现监听提示后再执行终端 B。

```sh
sudo tcpdump -i lo -nn -vv -X -s 0 -c 1 'udp and dst port 39003'
```

终端 B：绑定接收端，再从另一个 UDP Socket 发送一条消息。

```sh
python3 - <<'PY'
import socket

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as receiver:
    receiver.bind(("127.0.0.1", 39003))
    receiver.settimeout(2)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
        sender.sendto(b"hello-udp", ("127.0.0.1", 39003))
        data, peer = receiver.recvfrom(64)
        print("payload_bytes:", len(data), "payload:", data, "peer:", peer)
PY
```

预期观察与判断：

- 应用发送的 `hello-udp` 为 9 字节，在成功接收时应得到相同的载荷；发送端口由系统分配，不预设具体数值。
- UDP 首部的长度字段应为 `8 + 9 = 17` 字节。无 IPv4 选项时，IPv4 总长度应为 `20 + 17 = 37` 字节。
- tcpdump 文本中的某个 `length` 可能指 UDP 载荷长度，应结合字段标签确认含义，不能把它直接当成 UDP 首部中的长度字段。
- `lo` 是回环设备，抓包展示的链路首部不能用于证明真实 Ethernet 的 MAC 地址或线上 FCS。观察实际以太网封装时使用[第 2 章实验](02-network-models-and-encapsulation.md)。

若端口已占用，先选择空闲端口并同步修改两个终端的端口值。若接收超时或无抓包，先检查抓包是否已启动、过滤条件和本机策略。本机抓包显示校验和异常时，还需结合卸载与观察位置判断，不能仅据此认定线上报文错误。

本实验未执行，没有实测输出。Python Socket 的使用参考[官方接口文档](https://docs.python.org/3.9/library/socket.html)，抓包参数参考 [tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html)。程序退出时上下文管理器会关闭两个 Socket；tcpdump 捕获一包后退出，未捕获时用 `Ctrl+C` 停止。本节不修改网络配置或写入抓包文件。

## 6. 本章小结

Ethernet、IP、TCP 与 UDP 分别处理链路传送、跨网络传送和应用端点间的传输服务。读取抓包时，应先根据协议标识识别首部，再区分地址、端口、长度与载荷；TCP 字节流和 UDP 数据报还需要采用不同的应用读取方式。

## 7. TODO

- [ ] 在 Linux 6.1.194 环境运行 UDP 实验，记录工具版本和实际现象。
- [ ] 补充 IPv6 UDP 与 TCP 的最小观察案例。
- [x] 按稳定树 Tag `v6.1.194` 核对协议首部定义与接收分派的源码入口。
- [ ] 对照[第 4 章](04-tcp-connections-and-congestion-control.md)、[第 28 章](../part03-layer3/28-fragmentation-pmtu-and-mss.md)和[第 63 章](../part05-kernel-networking/63-segmentation-and-checksum-offloads.md)，记录连接状态、路径 MTU 与校验和卸载对抓包解读的影响。

## 8. 参考资料

- [RFC 894](https://www.rfc-editor.org/rfc/rfc894.html)、[RFC 2464](https://www.rfc-editor.org/rfc/rfc2464.html)：IPv4、IPv6 在 Ethernet 上的封装。
- [RFC 791](https://www.rfc-editor.org/rfc/rfc791.html)、[RFC 8200](https://www.rfc-editor.org/rfc/rfc8200.html)：IPv4 与 IPv6 的基本格式；RFC 8200 取代 RFC 2460。
- [RFC 9293](https://www.rfc-editor.org/rfc/rfc9293.html)：TCP 基础规范，取代 RFC 793，并更新 RFC 1122 的部分 TCP 要求。
- [RFC 768](https://www.rfc-editor.org/rfc/rfc768.html)：UDP 基本格式与服务。
- [IANA Protocol Numbers](https://www.iana.org/assignments/protocol-numbers)：IP 协议号与 IPv6 后续首部编号。
- [socket(7)](https://man7.org/linux/man-pages/man7/socket.7.html)、[udp(7)](https://man7.org/linux/man-pages/man7/udp.7.html)：Linux 用户空间接口。
- [tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html)、[Python 3.9 Socket 文档](https://docs.python.org/3.9/library/socket.html)：实验所用接口的参考资料，独立于实际运行版本。

协议和接口资料于 2026-12-11 查阅，源码入口于 2026-12-15 核对。后续专题继续核对相关 RFC 更新与勘误。统一索引见[协议资料](../references/rfcs.md)与[系统接口资料](../references/kernel.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](02-network-models-and-encapsulation.md) · [下一章](04-tcp-connections-and-congestion-control.md)
