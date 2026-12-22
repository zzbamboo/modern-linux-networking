# 第 3 章 Ethernet、IP、TCP 与 UDP 协议概览

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已核对首部定义、双栈本地分派及 IPv4 TCP/UDP 接收入口。
> 实验状态：未验证。报文长度和 UDP 截断结果均为预期值。

## 1. 概述

一个包已经到达目的主机，目的端口是 `39003`，主机也有程序绑定了这个端口。内核还需要知道什么，才能确定由谁接收？如果应用的读缓冲区只有 4 字节，一条 9 字节的消息会怎样交付？

Ethernet 与 IP 将报文送到目的主机，TCP 或 UDP 再按各自的端点和服务语义交付数据。封装和长度口径见[第 2 章](02-network-models-and-encapsulation.md)，TCP 的连接、可靠传输和拥塞控制在[第 4 章](04-tcp-connections-and-congestion-control.md)展开。

## 2. 基本概念

| 协议 | 全称与职责 | 关键标识 | 数据单位 |
| --- | --- | --- | --- |
| Ethernet | 以太网，完成当前链路上的帧传送 | MAC 地址、`EtherType` | 帧 |
| IP | Internet Protocol，网际协议，提供尽力而为的包传送 | IP 地址、上层协议号 | IP 包或数据报 |
| TCP | Transmission Control Protocol，传输控制协议，提供可靠有序的字节流 | 端口、序号、确认号与连接状态 | 报文段 |
| UDP | User Datagram Protocol，用户数据报协议。保留每次发送的消息边界，协议自身不确认投递或重传 | 源/目的端口、长度、校验和 | UDP 数据报 |

媒体访问控制（Media Access Control，MAC）地址、IP 地址与端口属于不同的标识空间。端口需要结合传输协议理解，例如 TCP 端口号与相同数字的 UDP 端口号并不代表同一组端点。

## 3. 工作原理

### 3.1 从帧识别到应用端点

Ethernet II 首部的目的 MAC、源 MAC 和 `EtherType` 分别占 6、6、2 字节，合计 14 字节；VLAN 标签等额外封装另计。`EtherType = 0x0800` 表示承载 IPv4，`0x86DD` 表示承载 IPv6，分别见 [RFC 894](https://www.rfc-editor.org/rfc/rfc894.html) 与 [RFC 2464](https://www.rfc-editor.org/rfc/rfc2464.html)。

IPv4 的 `Protocol` 值 6 表示 TCP，17 表示 UDP。IPv6 通过 `Next Header` 链连接扩展首部和上层协议；基本首部中的 `Next Header` 不一定直接指向 TCP/UDP。[IANA 协议号表](https://www.iana.org/assignments/protocol-numbers)记录这些编号。

```mermaid
flowchart TB
    E[Ethernet II：EtherType] -->|0x0800| V4[IPv4：Protocol]
    E -->|0x86DD| V6[IPv6：Next Header 链]
    V4 -->|6| T[TCP：地址、端口与连接状态]
    V4 -->|17| U[UDP：地址、端口与绑定状态]
    V6 -->|6| T
    V6 -->|17| U
    T --> A[对应 Socket 与应用]
    U --> A
```

图中是目的主机的 TCP/UDP 逻辑分派。IPv4 的 `Protocol = 1` 表示 ICMP，此时 IP 载荷按 ICMP 格式解释。对于 IP 分片，非首片的载荷从原始数据靠后的位置开始。读取 TCP/UDP 端口时应定位首片中的传输层首部，或观察重组后的报文。分片规则见[第 28 章](../part03-layer3/28-fragmentation-pmtu-and-mss.md)。

例如，B 收到 A 发来的未分片帧。`EtherType = 0x0800` 让接收端按 IPv4 解析，`Protocol = 17` 让本地交付进入 UDP。此时才把 UDP 首部中的数字解释为源端口和目的端口。目的主机可以用“协议、源 IP、源端口、目的 IP、目的端口”的五元组来描述这条流，例如 `UDP, 192.0.2.1:41000 → 198.51.100.2:39003`。Socket 匹配还要考虑本地绑定、网络命名空间和协议自己的端点状态。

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

用一包 IPv6 对照分派过程。若 IPv6 基本首部的 `Next Header = 60`，接下来是目的选项首部（Destination Options Header）。若该首部的 `Next Header = 17`，接收端在处理完这个扩展首部后才读取 UDP。此时 IPv6 的 `Payload Length` 包含目的选项首部和 UDP 数据报，UDP 的 `Length` 只计 UDP 首部及其数据。抓包遇到 IPv6 时，应沿 `Next Header` 链定位端口字段。[RFC 8200 第 3、4 节](https://www.rfc-editor.org/rfc/rfc8200.html#section-4)

### 3.3 TCP 与 UDP

| 项目 | TCP | UDP |
| --- | --- | --- |
| 服务模型 | 面向连接、双向字节流 | 面向数据报的传送 |
| 应用数据边界 | 不保留应用每次写入的边界 | 保留数据报边界，接收缓冲不足可能截断 |
| 可靠性与顺序 | 通过确认、重传及排序等机制提供可靠有序传输 | 协议本身不保证送达、顺序与去重 |
| 流量与拥塞控制 | 由 TCP 提供相应机制 | UDP 本身不提供，上层按需求设计 |
| 首部长度 | 至少 20 字节，选项可扩展首部 | 固定 8 字节 |
| 应用仍需处理 | 消息定界、业务确认和错误 | 按业务需求处理丢失、乱序、重传和速率 |

TCP 首部中的端口定位通信端点，序号与确认号服务于字节流跟踪，窗口参与流量控制。TCP 的数据偏移（`Data Offset`）用 4 字节为单位给出首部长度，可据此跳过选项、找到数据起点。UDP 的四个字段是源端口、目的端口、长度与校验和。UDP 长度包含 8 字节首部和载荷。IPv4 中 UDP 校验和字段为零表示省略校验和，普通 IPv6 UDP 通信要求计算并验证校验和。两种 IP 版本的伪首部都为校验和提供地址等信息。规范分别见 [RFC 9293 第 3.1 节](https://www.rfc-editor.org/rfc/rfc9293.html#section-3.1)、[RFC 768](https://www.rfc-editor.org/rfc/rfc768.html)和 [RFC 8200 第 8.1 节](https://www.rfc-editor.org/rfc/rfc8200.html#section-8.1)。

### 3.4 端口绑定与应用读取是两个判断

仍以发给 B 的 UDP `39003` 为例。假设报文有效，已通过本地过滤策略，且所有 Socket 都在 B 收包的网络命名空间内。只改变 B 的端点配置，就能得到三种结果。

| B 的端点配置 | 普通 IPv4 单播的预期结果 |
| --- | --- |
| UDP Socket 绑定 `198.51.100.2:39003`，未设置远端 | 可以接收 A 的报文，也可以接收其他地址或端口发来的 UDP 数据报 |
| 这个 UDP Socket 对 `192.0.2.1:41000` 调用 `connect` | 使用该地址和端口作为默认发送对端，并只从匹配的对端接收。A 改用另一个源端口后，这个 Socket 收不到该数据报 |
| 只有 TCP Socket 监听 `198.51.100.2:39003` | UDP 查找无匹配 Socket。对通过校验的普通入站 IPv4 单播，内核会尝试发出 ICMP 端口不可达，差错报文仍受限速等条件约束 |

UDP 的 `connect` 更新本地 Socket 的对端状态，无需进行网络握手。丢失重传、按序交付等功能可以由 UDP 之上的协议实现。TCP 则有监听和已连接等状态，已建立连接的报文要匹配相应端点，并按序号处理。[connect(2)](https://man7.org/linux/man-pages/man2/connect.2.html)、[udp(7)](https://man7.org/linux/man-pages/man7/udp.7.html)、[第 4 章](04-tcp-connections-and-congestion-control.md)

收到数据后，应用仍需按传输服务的语义读取。假设 `hello-udp` 的 9 个字节已经排到接收端，第一次只能读 4 字节。对普通 UDP 读取，本次拿到 `hell`，同一数据报剩余的 `o-udp` 被丢弃。TCP 读取了前 4 字节后，余下 5 字节仍可继续读。反过来，如果应用一次读到多条发送消息的字节，TCP 应用需要自己按长度前缀、分隔符等方式确定边界。TCP 确认反映传输进度，业务是否处理成功仍由应用协议确认。[udp(7)](https://man7.org/linux/man-pages/man7/udp.7.html)、[RFC 9293](https://www.rfc-editor.org/rfc/rfc9293.html)

### 3.5 两个客户端怎样共用服务端的一个端口

设 B 监听 TCP `192.0.2.20:443`。A 从 `192.0.2.10:51000` 连接，C 从 `192.0.2.11:51000` 连接。即使两个客户端恰好选中相同临时端口，连接仍有不同的远端地址。握手完成后服务端可分别接受两个已连接端点。后续从 A 到来的数据进入 A 对应的字节流，服务端写回响应也使用该连接保存的对端。监听端点继续等待下一次连接。

换成普通的单个、未连接的 UDP 服务端，两份数据报可以进入同一个绑定端点的接收队列。程序逐份读取并取出各自的源地址与端口，才能把响应交给正确的客户端。若程序只按远端端口记录请求，两个源会被混在一起，即使链路交付和内核端点匹配都正确。这里区分了协议分派、连接标识和应用维护的会话键。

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

按 Linux `v6.1.194` 发布包核对以下定义与本地交付入口。抓包字段的协议含义以对应规范为准。

| 协议 | 首部定义 | 阅读入口 |
| --- | --- | --- |
| Ethernet II | [`struct ethhdr`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/if_ether.h?h=v6.1.194#n173) | 从 `h_proto` 对照 [`eth_type_trans()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ethernet/eth.c?h=v6.1.194#n155) 对普通以太网帧的协议识别 |
| IPv4 | [`struct iphdr`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/ip.h?h=v6.1.194#n87) | `protocol` 对应的本地协议分派见 [`ip_protocol_deliver_rcu()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_input.c?h=v6.1.194#n187) |
| IPv6 | [`struct ipv6hdr`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/ipv6.h?h=v6.1.194#n118) | 从 `nexthdr` 追踪扩展首部与最终协议，见 [`ip6_protocol_deliver_rcu()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ip6_input.c?h=v6.1.194#n363) |
| TCP、UDP | [`struct tcphdr`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/tcp.h?h=v6.1.194#n25)、[`struct udphdr`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/udp.h?h=v6.1.194#n23) | 对照源端口和目的端口，再分别看 TCP 的 `seq`、`ack_seq` 和 UDP 的 `len`。IPv4 协议注册见 [`net/ipv4/af_inet.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/af_inet.c?h=v6.1.194#n2005) |

普通 IPv4 的接收入口可继续对照 [`tcp_v4_rcv()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_ipv4.c?h=v6.1.194#n1956) 的 TCP Socket 查找和 [`__udp4_lib_rcv()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/udp.c?h=v6.1.194#n2476) 的 UDP 长度校验、单播分派和无端点分支。应用读取时，[`udp_recvmsg()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/udp.c?h=v6.1.194#n1907) 对读取缓冲区不足的情况设置 `MSG_TRUNC`。进一步的实现入口见[第 69 章](../part05-kernel-networking/69-tcp-stack-and-congestion-control-internals.md)与[第 70 章](../part05-kernel-networking/70-udp-and-multicast-internals.md)。

## 5. 基础实验：观察本地 UDP 数据报

目标是把应用消息与 UDP、IPv4 长度字段对应起来，再只改变读取缓冲区大小，观察应用交付怎样变化。

目标环境为 Linux 6.1.194，安装 Python 3 和 tcpdump。实验只使用本地回环地址 `127.0.0.1`，需要目标 UDP 端口 `39003` 未被占用，并拥有在 `lo` 抓包的权限。工具实际版本待运行时记录。

终端 A：先开始抓包，等待出现监听提示后再执行终端 B。

```sh
sudo tcpdump -i lo -nn -vv -X -s 0 -c 1 'udp and dst port 39003'
```

终端 B：绑定接收端，再从另一个 UDP Socket 发送一条消息。

```sh
python3 - <<'PY'
import socket

receive_size = 64

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as receiver:
    receiver.bind(("127.0.0.1", 39003))
    receiver.settimeout(2)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
        sender.sendto(b"hello-udp", ("127.0.0.1", 39003))
        data, _, flags, peer = receiver.recvmsg(receive_size)
        print("payload_bytes:", len(data), "payload:", data, "peer:", peer)
        print("truncated:", bool(flags & socket.MSG_TRUNC))
PY
```

等终端 A 抓到一包并退出，重新启动同一抓包命令。终端 B 只把 `receive_size` 改成 `4`，再运行一遍。

预期观察与判断：

- 第一次缓冲区有 64 字节，预期读取完整的 `hello-udp`，`truncated` 为 `False`。第二次预期只读到 `hell`，`truncated` 为 `True`。源端口由系统分配，以各次捕获的值为准。
- 两次发送的 UDP 载荷相同，UDP 首部的长度字段均为 `8 + 9 = 17` 字节。无 IPv4 选项时，IPv4 总长度均为 `20 + 17 = 37` 字节。截断发生在 Socket 读取阶段，抓包仍可看到 9 字节载荷。
- tcpdump 文本中的某个 `length` 可能指 UDP 载荷长度，应结合字段标签确认含义，不能把它直接当成 UDP 首部中的长度字段。
- `lo` 是回环设备，抓包展示的链路首部不能用于证明真实 Ethernet 的 MAC 地址或线上 FCS。观察实际以太网封装时使用[第 2 章实验](02-network-models-and-encapsulation.md)。

若端口已占用，先选择空闲端口并同步修改两个终端的端口值。若接收超时或无抓包，先检查抓包是否已启动、过滤条件和本机策略。本机抓包显示校验和异常时，还需结合卸载与观察位置判断，不能仅据此认定线上报文错误。

本实验未执行，没有实测输出。Python Socket 的使用参考[官方接口文档](https://docs.python.org/3.9/library/socket.html)，抓包参数参考 [tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html)。程序退出时上下文管理器会关闭两个 Socket；tcpdump 捕获一包后退出，未捕获时用 `Ctrl+C` 停止。本节不修改网络配置或写入抓包文件。

## 6. 本章小结

目的主机先由 IP 协议标识选中 TCP 或 UDP，再结合地址、端口和本地状态找 Socket。UDP 的小缓冲区可截断当前数据报，TCP 则允许应用继续读取同一字节流。排查交付问题时，可依次核对线上的协议字段、主机的 Socket 状态和应用的读取结果。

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
- [socket(7)](https://man7.org/linux/man-pages/man7/socket.7.html)、[udp(7)](https://man7.org/linux/man-pages/man7/udp.7.html)、[connect(2)](https://man7.org/linux/man-pages/man2/connect.2.html)：Linux 用户空间接口、UDP 数据报读取与对端约束。
- [tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html)、[Python 3.9 Socket 文档](https://docs.python.org/3.9/library/socket.html)：实验所用接口的参考资料，独立于实际运行版本。

协议和接口资料于 2026-12-11 首次查阅，2026-12-17 补查 IPv6 扩展首部、端点匹配与 UDP 截断。统一索引见[协议资料](../references/rfcs.md)与[系统接口资料](../references/kernel.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](02-network-models-and-encapsulation.md) · [下一章](04-tcp-connections-and-congestion-control.md)
