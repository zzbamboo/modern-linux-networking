# RFC 与协议资料

第 2—6 章资料于 2026-12-11 查阅。2026-12-14 补查第 7—14 章的实验地址、ICMP Echo 和 TTL，第 15—23 章的二层协议与组播资料，以及第 29—31 章的路由概念和实验地址。章节顺序见[全书目录](../SUMMARY.md)。本索引记录实际使用范围和已核对的主要版本关系，不声称覆盖每份规范的全部后续更新及勘误。

## 协议规范

| 资料 | 本次使用范围 | 关系与后续核对范围 |
| --- | --- | --- |
| [RFC 1122：Requirements for Internet Hosts — Communication Layers](https://www.rfc-editor.org/rfc/rfc1122.html) | Internet 协议分层与主机架构 | 历史基础要求；TCP 部分以 RFC 9293 的更新为参考 |
| [RFC 894：IP Datagrams over Ethernet Networks](https://www.rfc-editor.org/rfc/rfc894.html) | IPv4 在 Ethernet 上的封装与填充 | IPv6 over Ethernet 使用 RFC 2464 |
| [RFC 2464：Transmission of IPv6 Packets over Ethernet Networks](https://www.rfc-editor.org/rfc/rfc2464.html) | IPv6 EtherType 和 Ethernet 承载关系 | 取代 RFC 1972；本次不使用其地址生成细节 |
| [RFC 791：Internet Protocol](https://www.rfc-editor.org/rfc/rfc791.html) | IPv4 基本首部与长度、协议和转发字段 | 后续更新随 IPv4 专题继续核对 |
| [RFC 8200：Internet Protocol, Version 6 (IPv6) Specification](https://www.rfc-editor.org/rfc/rfc8200.html) | IPv6 基本首部、扩展首部链与分片职责 | 取代 RFC 2460；后续更新随 IPv6 专题继续核对 |
| [RFC 9293：Transmission Control Protocol (TCP)](https://www.rfc-editor.org/rfc/rfc9293.html) | TCP 字节流、基本首部、序号、握手、关闭与状态 | 取代 RFC 793，并更新 RFC 1122 的部分 TCP 要求；完整更新清单见原文 |
| [RFC 5681：TCP Congestion Control](https://www.rfc-editor.org/rfc/rfc5681.html) | 第 4 章窗口约束、慢启动、拥塞避免与经典快速重传 | 取代 RFC 2581；不将经典 Reno 模型当作全部算法的共同实现 |
| [RFC 6298：Computing TCP's Retransmission Timer](https://www.rfc-editor.org/rfc/rfc6298.html) | RTO 估计与超时退避 | 取代 RFC 2988；具体 Linux 定时器参数待源码核对 |
| [RFC 2018：TCP Selective Acknowledgment Options](https://www.rfc-editor.org/rfc/rfc2018.html) | SACK 能力通告与不连续字节块确认 | 不代替累计 ACK，后续恢复算法按专题扩展 |
| [RFC 7323：TCP Extensions for High Performance](https://www.rfc-editor.org/rfc/rfc7323.html) | 接收窗口扩大概念 | 取代 RFC 1323；本次不展开时间戳与 PAWS |
| [RFC 8985：The RACK-TLP Loss Detection Algorithm for TCP](https://www.rfc-editor.org/rfc/rfc8985.html) | 说明现代丢失检测不只依赖三个重复 ACK | 仅作机制对照，不宣称已核对 Linux 6.1.194 的启用条件 |
| [RFC 9438：CUBIC for Fast and Long-Distance Networks](https://www.rfc-editor.org/rfc/rfc9438.html) | CUBIC 与经典 Reno 模型的区分 | 取代 RFC 8312，更新 RFC 5681；不等同于特定内核逐项实现 |
| [RFC 768：User Datagram Protocol](https://www.rfc-editor.org/rfc/rfc768.html) | UDP 数据报、固定首部与长度语义 | IPv6 相关要求需结合相应规范，本文仅作概览 |
| [RFC 792：Internet Control Message Protocol](https://www.rfc-editor.org/rfc/rfc792.html) | ICMP Echo 首部、实验长度推导与第 14 章标识符和序号对照 | 仅用于 Echo 格式，其他要求与更新待 ICMP 专题核对 |
| [RFC 1812 第 5.3.1 节](https://www.rfc-editor.org/rfc/rfc1812.html#section-5.3.1) | 第 14 章普通 IPv4 单播转发的 TTL 要求 | 转发时至少减 1，实验的具体递减量另按 Linux `v6.1.194` 核对 |
| [RFC 1812 第 5.2.4.3 节](https://www.rfc-editor.org/rfc/rfc1812.html#section-5.2.4.3) | IPv4 路由器的 FIB、下一跳选择与最长匹配 | 第 29、30 章的协议模型。Linux 的具体规则和度量另查内核与工具手册 |
| [RFC 8349 第 5.2 节](https://www.rfc-editor.org/rfc/rfc8349.html#section-5.2) | 第 29 章 RIB 的概念与控制平面职责 | 只引用路由管理模型，不据此推断 Linux 内部数据结构 |
| [RFC 5737：IPv4 Address Blocks Reserved for Documentation](https://www.rfc-editor.org/rfc/rfc5737.html) | 实验示例网段 `192.0.2.0/24`、`198.51.100.0/24` 和 `203.0.113.0/24` | 文档地址用途，不表示已经完成实验环境配置 |

## 第二篇的以太网、桥接与组播资料

IEEE 链接为工作组项目说明。协议目标、厂商的技术示例和 Linux `v6.1.194` 实现分别核对。ARP、帧长与组播映射还参考上表的 RFC 894、RFC 2464 以及下表的 Wireshark Ethernet。

| 资料 | 使用范围 |
| --- | --- |
| [RFC 9542](https://www.rfc-editor.org/rfc/rfc9542.html)、[RFC 826](https://www.rfc-editor.org/rfc/rfc826.html) | MAC 首字节中的组地址位与通用/本地位，Ethernet/IPv4 ARP 的格式与广播查询、直接应答 |
| [IEEE 802.1Q-2022](https://1.ieee802.org/maintenance/p802-1q-rev/)、[802.1ad](https://www.ieee802.org/1/pages/802.1ad.html)、[RFC 7133](https://www.rfc-editor.org/rfc/rfc7133.html) | 网桥与 VLAN、提供商桥接、客户与服务标签的排列和协议编号 |
| IEEE [802.1w](https://www.ieee802.org/1/pages/802.1w.html)、[802.1s](https://www.ieee802.org/1/pages/802.1s.html) | 快速重配置和多生成树的设计目标，作为历史项目说明使用 |
| Cisco [RSTP](https://www.cisco.com/c/en/us/support/docs/lan-switching/spanning-tree-protocol/24062-146.html)、[MSTP](https://www.cisco.com/c/en/us/support/docs/lan-switching/spanning-tree-protocol/24248-147.html) | 在线技术说明，未固定产品版本。用于端口角色、提议与同意握手、区域配置与 VLAN 映射示例 |
| [RFC 1112](https://www.rfc-editor.org/rfc/rfc1112.html)、[RFC 4541](https://www.rfc-editor.org/rfc/rfc4541.html) | IPv4 组播到 Ethernet 的地址映射，IGMP/MLD 侦听、路由器端口与控制报文处理建议。RFC 4541 为信息性文档 |
| [RFC 9776](https://www.rfc-editor.org/rfc/rfc9776.html)、[RFC 9777](https://www.rfc-editor.org/rfc/rfc9777.html) | IGMPv3 和 MLDv2 的查询、报告与源过滤语义。两份规范分别取代 RFC 3376、RFC 3810 |
| [IEEE 802.1AX-2020](https://1.ieee802.org/tsn/802-1ax-rev/) | 链路聚合组与逻辑链路的关系。Linux 模式名和参数见[Bonding 资料](kernel.md) |

## 模型、协议编号与抓包说明

| 资料 | 版本与用途 |
| --- | --- |
| [ITU-T X.200](https://www.itu.int/rec/T-REC-X.200-199407-I/en) | 07/1994 版本，OSI 基本参考模型 |
| [IANA Protocol Numbers](https://www.iana.org/assignments/protocol-numbers) | 在线注册表，核对 TCP、UDP 与 IPv6 后续首部编号 |
| [Wireshark Ethernet](https://wiki.wireshark.org/Ethernet) | 在线项目说明，Ethernet 帧组成及前导码、FCS 的抓包可见性 |

工具和接口资料见[内核与系统接口](kernel.md)以及[项目资料](projects.md)。原 V0.1 规划引用的资料仍保留在[规划记录](../docs/planning/outline-v0.1.md)，其查阅状态与当前章节分别记录。

TODO：在深入各协议主题时补齐相关更新、勘误与具体实现差异。

[参考资料入口](README.md)
