# 第 2 章 网络分层模型与数据包封装

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`；本章以协议模型和报文观察为主。
> 实验状态：未验证；长度计算为协议推导，不是实测输出。

## 1. 概述

网络分层把通信任务拆分为相互配合的职责。应用关注业务数据，传输层处理端点之间的数据传送，IP 层选择跨网络的路径，链路层完成当前链路上的传送。

本章解决三个问题：如何使用分层模型描述通信，数据如何逐层封装，以及经过路由器时哪些报文字段发生变化。具体协议首部在[第 3 章](03-ethernet-ip-tcp-udp-overview.md)继续学习。

## 2. 基本概念

### 2.1 OSI 与 TCP/IP 模型

开放系统互连（Open Systems Interconnection，OSI）参考模型分为七层。学习 Linux 网络时，本书采用 TCP/IP 四层模型，并用 OSI 层号辅助描述技术位置。

| OSI 层 | 主要职责 | 本书采用的 TCP/IP 对应层 |
| --- | --- | --- |
| 第 7 层：应用层 | 提供应用协议与业务交互 | 应用层 |
| 第 6 层：表示层 | 数据表示、编码与格式转换 | 应用层 |
| 第 5 层：会话层 | 会话组织与对话同步 | 应用层 |
| 第 4 层：传输层 | 端点间的数据传送与复用 | 传输层 |
| 第 3 层：网络层 | 逻辑寻址、路由与跨网络传送 | 网际层 |
| 第 2 层：数据链路层 | 成帧、链路寻址与链路差错检测 | 链路层 |
| 第 1 层：物理层 | 比特的物理传输 | 链路层 |

七层模型依据 [ITU-T X.200](https://www.itu.int/rec/T-REC-X.200-199407-I/en)，Internet 协议分层可参考 [RFC 1122 第 1.1.3 节](https://www.rfc-editor.org/rfc/rfc1122.html)。表中是便于学习的功能映射，不表示各层在实现中严格一一对应。教学中常见的五层模型将链路层进一步拆为数据链路层与物理层。

分层描述职责，不规定 Linux 必须为每层创建独立模块、线程或内存副本。Socket 也是编程接口，不能直接当成 OSI 模型中的一个独立层。

### 2.2 首部、载荷与协议数据单元

| 术语 | 含义 |
| --- | --- |
| 首部（Header） | 当前协议的控制信息，例如地址、类型、长度 |
| 载荷（Payload） | 当前协议承载的数据，可能包含完整的上层首部 |
| 协议数据单元（Protocol Data Unit，PDU） | 某一层按协议处理的数据单位 |
| 封装与解封装 | 添加当前层信息，或解析这些信息并将载荷交给对应处理者 |

本书将 Ethernet 的 PDU 称为“帧”，IP 的 PDU 称为“包”或“IP 数据报”，TCP 的 PDU 称为“报文段”，UDP 的 PDU 称为“UDP 数据报”。“数据包”也会作为统称，阅读时需要确认所指层次。

## 3. 工作原理

### 3.1 发送封装与接收分派

以 Ethernet 承载 IPv4、IPv4 承载 UDP 为例，发送端形成以下逻辑结构：

```mermaid
flowchart TB
    A[应用数据] --> B[UDP 首部 + 应用数据]
    B --> C[IPv4 首部 + UDP 首部 + 应用数据]
    C --> D[Ethernet 首部 + IPv4 包 + FCS]
```

图中省略了物理前导码、必要的帧填充及其他可选封装。帧校验序列（Frame Check Sequence，FCS）属于链路层信息，不属于 IP 包。

接收方根据协议标识决定下一步如何处理：Ethernet 的 `EtherType` 区分 IPv4、IPv6 等协议；IPv4 的 `Protocol` 或 IPv6 的 `Next Header` 链确定后续协议；TCP/UDP 再结合地址、端口和本地状态完成端点分派。相关字段在第 3 章展开。

这是逻辑上的封装关系，不代表每次处理都把全部报文字节复制到新缓冲区。TCP 分段、IP 分片与报文聚合也会影响数据单位之间的对应关系，一次应用写入不必对应一个网络帧。

### 3.2 长度如何逐层增加

假设应用交给 UDP 的数据为 100 字节，采用无选项 IPv4、无 VLAN 标签的 Ethernet II，且没有隧道与分片：

```text
应用数据长度        = 100 字节
UDP 数据报长度      =   8 + 100 = 108 字节
IPv4 包总长度       =  20 + 108 = 128 字节
Ethernet 帧长度     =  14 + 128 + 4 字节 FCS = 146 字节
```

该帧长度不含物理前导码和帧间间隔。本例 IP 包超过普通 Ethernet 所需的最小载荷长度，因此无需额外填充。较短的 IP 包可能触发链路层填充，填充字节不计入 IP 总长度。[RFC 894](https://www.rfc-editor.org/rfc/rfc894.html)

最大传输单元（Maximum Transmission Unit，MTU）限制链路能够承载的网络层包大小。常见 Ethernet 的 IP MTU 为 1500 字节，这个值包含 IP 首部，不包含 Ethernet 首部和 FCS；它也不是应用每次可发送的数据长度。MTU 与分片详见[第 28 章](../part03-layer3/28-fragmentation-pmtu-and-mss.md)。

### 3.3 跨越路由器时发生什么

在两个 Ethernet 网段之间进行普通单播 IP 转发时，路由器根据下一跳为出站链路重新形成链路层封装。因此，链路源、目的 MAC 地址随路由跳改变；跨越普通二层交换机不意味着 MAC 地址也按交换机逐台改写。

在没有 NAT、隧道等改写机制的情况下，IP 源、目的地址保持不变，但 IPv4 `TTL` 或 IPv6 `Hop Limit` 会在转发时减小。IPv4 首部校验和也需要随相应首部变化更新。路由器完成 IP 转发并不需要像 TCP 代理那样重新建立应用连接。

## 4. Linux 实现概览

| 观察角度 | Linux 中的对应入口 | 注意事项 |
| --- | --- | --- |
| 应用端点 | Socket 接口 | 应用调用边界与报文边界需要分别分析 |
| IP 地址与路径 | `ip address`、`ip route` | 地址、路由与下一跳共同决定传送路径 |
| 链路与 MTU | `ip link`、网络设备 | 物理接口、Loopback、TUN 等设备的链路表现不同 |
| 报文观察 | `tcpdump`、Wireshark | 抓包位置和链路类型决定能够看到哪些信息 |

在物理 Ethernet 接口抓包时，网卡及驱动通常不会把前导码、FCS 都交给抓包程序；这与线上帧的组成不同，见 [Wireshark Ethernet 说明](https://wiki.wireshark.org/Ethernet)。`any` 接口的抓包还可能使用 Linux cooked 链路格式，不能直接将其首部当作 Ethernet II 首部。

本机抓包也可能受到分段、聚合与校验和卸载的影响。抓到的单个缓冲区不总等同于线上的一个帧；相关实现留待[第 63 章](../part05-kernel-networking/63-segmentation-and-checksum-offloads.md)讨论。

## 5. 基础实验：观察 Ethernet 与 IPv4 封装

目标：在实际 Ethernet 接口上，对照链路地址、IP 地址与报文长度。

目标环境为 Linux 6.1.194，安装 iproute2、iputils 和 tcpdump。假设两台自有或授权实验主机已位于同一 Ethernet 网段，本机接口为 `eth0`，对端为 `192.0.2.2`，并已配置好地址及双向连通性。`192.0.2.0/24` 是 [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html) 定义的文档示例网段；执行时替换为自己的隔离实验配置。本节不负责配置该网段。

本机终端 A：先确认接口和出站路径，再开始抓包。

```sh
IFACE=eth0
PEER_IP=192.0.2.2
ip -br link show dev "$IFACE"
ip -4 route get "$PEER_IP"
sudo tcpdump -i "$IFACE" -nn -e -vv -XX -s 0 -c 4 "icmp and host $PEER_IP"
```

本机终端 B：向已获授权的实验对端发送两个 ICMP Echo 请求。

```sh
IFACE=eth0
PEER_IP=192.0.2.2
ping -4 -n -I "$IFACE" -c 2 -w 5 -s 32 "$PEER_IP"
```

预期观察：

- `-e` 显示链路层信息，`-XX` 同时显示包含链路首部的十六进制及 ASCII 数据。核对帧中的 MAC 地址与 IP 首部地址，确认它们描述不同层次。
- `ping -s 32` 指定 32 字节 Echo 数据。在无 IP 选项时，IPv4 包长度应为 `20 + 8 + 32 = 60` 字节；无 VLAN 标签的 Ethernet 首部加 IP 包为 74 字节，若将线上 FCS 也计入则为 78 字节。这些是条件明确的长度推导，不是抓包实录。
- 抓包程序未显示 FCS 不表示线上帧没有 FCS。ICMP 直接由 IP 承载，本次流量不含 TCP/UDP 首部。

命令语义参考 [tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html)、[ping(8)](https://man7.org/linux/man-pages/man8/ping.8.html)，Echo 格式参考 [RFC 792](https://www.rfc-editor.org/rfc/rfc792.html)。若未收到足够报文，使用 `Ctrl+C` 停止抓包；本节不写抓包文件，也不新增配置资源。实验尚未运行，工具版本和实际现象待记录。

## 6. 本章小结

分层用于说明职责，封装用于把各层所需信息组合起来。理解一个报文时，需要同时确认协议层次、长度口径、当前链路与观察位置；跨路由跳的链路封装变化也应与端到端通信关系分开分析。

## 7. TODO

- [ ] 在 Linux 6.1.194 实验环境完成抓包并记录工具版本。
- [ ] 补充经过一个路由器的双侧抓包对照。
- [ ] 结合第 28、63 章补充分片和卸载对观察结果的影响。
- [ ] 随源码阶段补充封装逻辑与缓冲区布局的对应关系。

## 8. 参考资料

- [ITU-T X.200（07/1994）](https://www.itu.int/rec/T-REC-X.200-199407-I/en)：OSI 基本参考模型。
- [RFC 1122](https://www.rfc-editor.org/rfc/rfc1122.html)：Internet 主机分层要求，本章主要使用其架构说明。
- [RFC 894](https://www.rfc-editor.org/rfc/rfc894.html)、[RFC 791](https://www.rfc-editor.org/rfc/rfc791.html)、[RFC 768](https://www.rfc-editor.org/rfc/rfc768.html)：IPv4 over Ethernet、IPv4 与 UDP 的基本格式。
- [RFC 8200](https://www.rfc-editor.org/rfc/rfc8200.html)：IPv6 转发寿命和基本首部。
- [Wireshark Ethernet](https://wiki.wireshark.org/Ethernet)：帧组成及抓包中 FCS 的可见性。
- [tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html)、[ping(8)](https://man7.org/linux/man-pages/man8/ping.8.html)、[RFC 792](https://www.rfc-editor.org/rfc/rfc792.html)、[RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html)：观察命令、Echo 格式与示例地址范围。

查阅日期：2026-12-11。协议文档独立于 Linux 补丁版本；在线工具手册未固定为实验安装版本。统一索引见[协议资料](../references/rfcs.md)与[系统接口资料](../references/kernel.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](01-linux-network-overview.md) · [下一章](03-ethernet-ip-tcp-udp-overview.md)
