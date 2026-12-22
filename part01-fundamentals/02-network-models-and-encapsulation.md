# 第 2 章 网络分层模型与数据包封装

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已核对 `sk_buff` 首部位置和普通 IPv4 转发入口。
> 实验状态：未验证；长度计算为协议推导，不是实测输出。

## 1. 概述

应用发送 100 字节数据时，UDP 长度可以是 108 字节，IPv4 总长度可以是 128 字节，线上以太网帧则可以是 146 字节。三个长度为什么不同？同一个 IP 包经过路由器后，为什么帧的目的 MAC 地址变了，目的 IP 地址却保持原值？

网络分层把应用数据、端点传输、跨网络转发和当前链路传送交给不同协议。本章用同一个 IPv4 UDP 数据报对照各层的长度和观察位置。具体协议首部和端点分派在[第 3 章](03-ethernet-ip-tcp-udp-overview.md)继续学习。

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
| 协议数据单元（Protocol Data Unit，PDU） | 本层协议解释的完整单位。例如 UDP 首部和数据合起来是一份 UDP 数据报，在下层则整体成为 IP 载荷；只有知道从哪层开始计数，长度才有意义 |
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

### 3.2 从报文长度找出首部和载荷

假设应用交给 UDP 的数据为 100 字节，采用无选项 IPv4、无 VLAN 标签的 Ethernet II，且没有隧道与分片：

```text
应用数据长度        = 100 字节
UDP 数据报长度      =   8 + 100 = 108 字节
IPv4 包总长度       =  20 + 108 = 128 字节
Ethernet 帧长度     =  14 + 128 + 4 字节 FCS = 146 字节
```

在这个无 VLAN 标签的帧里，从目的 MAC 的第一个字节起按 0 计数，偏移 14 是 IPv4 首部，偏移 34 是 UDP 首部，偏移 42 是应用数据。解析其他报文时要先读各层的标识和长度字段。IPv4 的首部长度（Internet Header Length，`IHL`）以 4 字节为单位，选项会改变 UDP 的起始位置。[RFC 791](https://www.rfc-editor.org/rfc/rfc791.html)、[RFC 768](https://www.rfc-editor.org/rfc/rfc768.html)

帧长度从目的 MAC 算到 FCS，物理前导码和帧间间隔另计。无标签 Ethernet II 的最小载荷是 46 字节，本例的 128 字节无需填充。若应用数据缩短到 10 字节，UDP 长度是 18 字节，IPv4 总长度为 38 字节。链路层补 8 字节后，帧长为 `14 + 46 + 4 = 64` 字节，IPv4 的 `Total Length` 仍为 38。[RFC 894](https://www.rfc-editor.org/rfc/rfc894.html)

最大传输单元（Maximum Transmission Unit，MTU）限制链路能承载的网络层包大小。对于常见的 Ethernet IP MTU 1500，网络层预算包括 IP 首部和传输层数据，Ethernet 首部与 FCS 另计。路径上若允许通过的 IP 包最大为 1500 字节，UDP 在无 IPv4 选项时的免分片载荷上限为 `1500 - 20 - 8 = 1472` 字节，在无 IPv6 扩展首部时为 `1500 - 40 - 8 = 1452` 字节。其他链路或隧道可能压低路径 MTU，额外首部会占用包内预算。分片与路径 MTU 发现见[第 28 章](../part03-layer3/28-fragmentation-pmtu-and-mss.md)。

### 3.3 跨越路由器时发生什么

沿用[第 1 章](01-linux-network-overview.md)的 A、R、B。假设 A 将本节的 UDP 数据报发给 B，初始 IPv4 生存时间（Time to Live，TTL）为 8。R 执行普通单播转发，两个链路均使用无标签 Ethernet II，途中无分片、地址转换、隧道或其他改写规则。路由器两侧会看到以下字段。

| 字段 | A → R，在 `r0` 入站 | R → B，在 `r1` 出站 |
| --- | --- | --- |
| 源 MAC → 目的 MAC | A 的 `a0` → R 的 `r0` | R 的 `r1` → B 的 `b0` |
| 源 IP → 目的 IP | `192.0.2.1` → `198.51.100.2` | `192.0.2.1` → `198.51.100.2` |
| IPv4 `TTL` | 8 | 7 |
| IPv4 总长度、UDP 长度 | 128 字节、108 字节 | 128 字节、108 字节 |

A 先根据路由找到网关，再将网关的 MAC 地址写入当前帧。R 按目的 IP 选出接口和下一跳，并为出链路形成新的 Ethernet 首部。本例 B 在 R 的直连网段，因此出帧的目的 MAC 属于 B。普通二层交换机根据目的 MAC 选择端口，源和目的 MAC 地址可随原帧通过交换机。[RFC 826](https://www.rfc-editor.org/rfc/rfc826.html)、[RFC 1812 第 5.2.4.3 节](https://www.rfc-editor.org/rfc/rfc1812.html#section-5.2.4.3)

Linux 的普通 IPv4 转发将 `TTL` 减 1，并更新覆盖 IPv4 首部的校验和。UDP 校验和的计算范围不含 TTL，因此单独改变 TTL 时，UDP 校验和值保持原样。IPv6 转发减小 `Hop Limit`，其基本首部没有首部校验和。使用现成的[单跳转发实验](../labs/ipv4-forwarding/README.md)可以用 ICMP Echo 请求观察同样的 MAC 和 TTL 变化。[RFC 1812 第 5.3.1 节](https://www.rfc-editor.org/rfc/rfc1812.html#section-5.3.1)、[RFC 8200 第 3 节](https://www.rfc-editor.org/rfc/rfc8200.html#section-3)、[RFC 768](https://www.rfc-editor.org/rfc/rfc768.html)

### 3.4 以太网补齐的字节属于谁

设一条无 VLAN 的以太网链路承载普通 IPv4/UDP，应用只发送 1 字节。UDP 长度为 9，IPv4 总长度为 29。加上 14 字节以太网首部仍只有 43 字节。按最小 64 字节以太网帧计算，MAC 客户数据和填充合计至少 46 字节，因此需要 17 字节填充，最后另有 4 字节 FCS。接收方依据 IP 总长度确定 IP 包末端，再按 UDP 长度提取数据，填充随链路封装一起被去掉。

若抓包显示的帧比上述计算短，应先问捕获点是否在网卡补齐之前、是否保留了 FCS，以及捕获长度是否受限。反过来，若文件中确有多余字节，也不能把文件末尾当成 UDP 数据末尾。这解释了为什么同一条 1 字节消息可以有几个不同且各自正确的长度。帧长口径见[第 15 章](../part02-layer2/15-ethernet-and-layer2-forwarding.md)。

## 4. Linux 实现概览

### 4.1 抓包位置改变可见内容

| 观察角度 | Linux 中的对应入口 | 注意事项 |
| --- | --- | --- |
| 应用端点 | Socket 接口 | 应用调用边界与报文边界需要分别分析 |
| IP 地址与路径 | `ip address`、`ip route` | 地址、路由与下一跳共同决定传送路径 |
| 链路与 MTU | `ip link`、网络设备 | 物理接口、Loopback、TUN 等设备的链路表现不同 |
| 报文观察 | `tcpdump`、Wireshark | 抓包位置和链路类型决定能够看到哪些信息 |

在物理 Ethernet 接口抓包时，前导码通常不可见，网卡和驱动也常常剥去 FCS。因此，当抓包从目的 MAC 开始、截取完整且 FCS 已被剥去时，100 字节载荷的例子会看到 `14 + 128 = 142` 字节。用 `-s` 限制每包捕获长度时，保存的字节数还可能小于原报文长度。`any` 接口使用 Linux cooked 链路格式时，需按该格式识别首部起点，才能再定位内部的 IP 首部。[Wireshark Ethernet](https://wiki.wireshark.org/Ethernet)、[tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html)

本机抓包也可能受到分段、聚合与校验和卸载的影响。抓到的单个缓冲区不总等同于线上的一个帧；相关实现留待[第 63 章](../part05-kernel-networking/63-segmentation-and-checksum-offloads.md)讨论。

### 4.2 源码索引

以下入口已按 Linux `v6.1.194` 发布包核对。`struct sk_buff` 保存了链路层、网络层和传输层首部相对缓冲区起点的位置。协议处理可以更新这些位置或移动当前数据指针。源码中的缓冲区表示与图中的逻辑封装各有用途，详见[第 56 章](../part05-kernel-networking/56-skbuff-page-pool-and-memory.md)。

| 固定版本入口 | 核对内容 |
| --- | --- |
| [`include/linux/skbuff.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/skbuff.h?h=v6.1.194#n2903) | `skb_set_transport_header()`、`skb_set_network_header()` 和 `skb_reset_mac_header()` 设置首部位置 |
| [`net/ipv4/ip_forward.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_forward.c?h=v6.1.194#n86)、[`include/net/ip.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/ip.h?h=v6.1.194#n411) | `ip_forward()` 检查 TTL，`ip_decrease_ttl()` 递减 TTL 并更新 IPv4 首部校验和 |
| [`net/ipv4/ip_output.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_output.c?h=v6.1.194#n194) | `ip_finish_output2()` 获取出站邻居并交给 `neigh_output()` |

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

发送 100 字节应用数据时，UDP 长度、IPv4 总长度和 Ethernet 帧长分别从各自的首部起算。抓包还受链路格式、截取长度和卸载影响。普通 IP 转发保留本例的目的 IP，递减 TTL，并按出口的下一跳重建链路层封装。

## 7. TODO

- [ ] 在 Linux 6.1.194 实验环境完成抓包并记录工具版本。
- [ ] 运行[单跳转发实验](../labs/ipv4-forwarding/README.md)，用实际抓包核对入站和出站的 MAC 与 TTL。
- [ ] 结合[第 28 章](../part03-layer3/28-fragmentation-pmtu-and-mss.md)及[第 63 章](../part05-kernel-networking/63-segmentation-and-checksum-offloads.md)，进一步验证分片和卸载下的捕获长度。
- [ ] 随源码阶段补充封装逻辑与缓冲区布局的对应关系。

## 8. 参考资料

- [ITU-T X.200（07/1994）](https://www.itu.int/rec/T-REC-X.200-199407-I/en)：OSI 基本参考模型。
- [RFC 1122](https://www.rfc-editor.org/rfc/rfc1122.html)：Internet 主机分层要求，本章主要使用其架构说明。
- [RFC 894](https://www.rfc-editor.org/rfc/rfc894.html)、[RFC 791](https://www.rfc-editor.org/rfc/rfc791.html)、[RFC 768](https://www.rfc-editor.org/rfc/rfc768.html)：IPv4 over Ethernet、IPv4 与 UDP 的基本格式。
- [RFC 8200](https://www.rfc-editor.org/rfc/rfc8200.html)：IPv6 转发寿命和基本首部。
- [RFC 826](https://www.rfc-editor.org/rfc/rfc826.html)、[RFC 1812](https://www.rfc-editor.org/rfc/rfc1812.html)：下一跳链路地址解析和 IPv4 转发要求。
- [Wireshark Ethernet](https://wiki.wireshark.org/Ethernet)：帧组成及抓包中 FCS 的可见性。
- [tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html)、[ping(8)](https://man7.org/linux/man-pages/man8/ping.8.html)、[RFC 792](https://www.rfc-editor.org/rfc/rfc792.html)、[RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html)：观察命令、Echo 格式与示例地址范围。

资料于 2026-12-11 首次查阅，2026-12-17 复核长度、转发规则和固定版本源码入口。在线工具手册的版本与 Linux 实验环境分别记录。统一索引见[协议资料](../references/rfcs.md)与[系统接口资料](../references/kernel.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](01-linux-network-overview.md) · [下一章](03-ethernet-ip-tcp-udp-overview.md)
