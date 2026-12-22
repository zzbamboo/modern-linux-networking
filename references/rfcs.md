# RFC 与协议资料

第 2—6 章资料于 2026-12-11 查阅。2026-12-14 补查第 7—14 章的实验地址、ICMP Echo 和 TTL，第 15—23 章的二层协议与组播资料，以及第 24—36 章的双栈、路由与实验资料。第四、六、七篇资料于 2026-12-15 补查。2026-12-17 为第 1—3 章复核下一跳解析、帧与 IP 长度、转发寿命、IPv6 扩展首部和传输语义。章节顺序见[全书目录](../SUMMARY.md)。本索引记录实际使用范围和已核对的主要版本关系，不声称覆盖每份规范的全部后续更新及勘误。

## 协议规范

| 资料 | 本次使用范围 | 关系与后续核对范围 |
| --- | --- | --- |
| [RFC 1122：Requirements for Internet Hosts — Communication Layers](https://www.rfc-editor.org/rfc/rfc1122.html) | Internet 协议分层与主机架构 | 历史基础要求；TCP 部分以 RFC 9293 的更新为参考 |
| [RFC 894：IP Datagrams over Ethernet Networks](https://www.rfc-editor.org/rfc/rfc894.html) | IPv4 在 Ethernet 上的封装与填充 | IPv6 over Ethernet 使用 RFC 2464 |
| [RFC 2464：Transmission of IPv6 Packets over Ethernet Networks](https://www.rfc-editor.org/rfc/rfc2464.html) | IPv6 EtherType 和 Ethernet 承载关系 | 取代 RFC 1972；本次不使用其地址生成细节 |
| [RFC 791：Internet Protocol](https://www.rfc-editor.org/rfc/rfc791.html) | IPv4 基本首部与长度、协议和转发字段 | 后续更新随 IPv4 专题继续核对 |
| [RFC 8200：Internet Protocol, Version 6 (IPv6) Specification](https://www.rfc-editor.org/rfc/rfc8200.html) | IPv6 基本首部、扩展首部链、分片职责与 UDP 校验和要求 | 取代 RFC 2460；后续更新随 IPv6 专题继续核对 |
| [RFC 9293：Transmission Control Protocol (TCP)](https://www.rfc-editor.org/rfc/rfc9293.html) | TCP 字节流、基本首部、序号、握手、关闭与状态 | 取代 RFC 793，并更新 RFC 1122 的部分 TCP 要求；完整更新清单见原文 |
| [RFC 5681：TCP Congestion Control](https://www.rfc-editor.org/rfc/rfc5681.html) | 第 4 章窗口约束、慢启动、拥塞避免与经典快速重传 | 取代 RFC 2581；不将经典 Reno 模型当作全部算法的共同实现 |
| [RFC 6298：Computing TCP's Retransmission Timer](https://www.rfc-editor.org/rfc/rfc6298.html) | RTO 估计与超时退避 | 取代 RFC 2988；具体 Linux 定时器参数待源码核对 |
| [RFC 2018：TCP Selective Acknowledgment Options](https://www.rfc-editor.org/rfc/rfc2018.html) | SACK 能力通告与不连续字节块确认 | 不代替累计 ACK，后续恢复算法按专题扩展 |
| [RFC 7323：TCP Extensions for High Performance](https://www.rfc-editor.org/rfc/rfc7323.html) | 接收窗口扩大概念 | 取代 RFC 1323；本次不展开时间戳与 PAWS |
| [RFC 8985：The RACK-TLP Loss Detection Algorithm for TCP](https://www.rfc-editor.org/rfc/rfc8985.html) | 第 4 章基于发送时间的丢失检测、乱序等待与尾部丢失探测 | Linux `v6.1.194` 的启用条件和初始值见[内核资料](kernel.md) |
| [RFC 9438：CUBIC for Fast and Long-Distance Networks](https://www.rfc-editor.org/rfc/rfc9438.html) | CUBIC 与经典 Reno 模型的区分 | 取代 RFC 8312，更新 RFC 5681；不等同于特定内核逐项实现 |
| [RFC 768：User Datagram Protocol](https://www.rfc-editor.org/rfc/rfc768.html) | UDP 数据报、首部长度和 IPv4 伪首部 | IPv6 校验和要求见 RFC 8200 第 8.1 节 |
| [RFC 792：Internet Control Message Protocol](https://www.rfc-editor.org/rfc/rfc792.html) | ICMP Echo 首部、标识符与序号、目的不可达和超时消息 | 第 27、28 章结合 RFC 1812、RFC 1191 阅读差错内容与下一跳 MTU |
| [RFC 1812 第 5.3.1 节](https://www.rfc-editor.org/rfc/rfc1812.html#section-5.3.1) | 第 2、14 章普通 IPv4 单播转发的 TTL 要求 | 转发时至少减 1，实验的具体递减量另按 Linux `v6.1.194` 核对 |
| [RFC 1812 第 5.2.3 节](https://www.rfc-editor.org/rfc/rfc1812.html#section-5.2.3)和[第 5.2.4.3 节](https://www.rfc-editor.org/rfc/rfc1812.html#section-5.2.4.3) | IPv4 路由器的本地交付判断、FIB、下一跳选择与最长匹配 | 第 29、30 章的协议模型。2026-12-15 复核第 29 章的单播判断。Linux 的具体规则和度量另查内核与工具手册 |
| [RFC 8349 第 5.2 节](https://www.rfc-editor.org/rfc/rfc8349.html#section-5.2) | 第 29 章 RIB 的概念与控制平面职责 | 只引用路由管理模型，不据此推断 Linux 内部数据结构 |
| [RFC 5737：IPv4 Address Blocks Reserved for Documentation](https://www.rfc-editor.org/rfc/rfc5737.html) | 实验示例网段 `192.0.2.0/24`、`198.51.100.0/24` 和 `203.0.113.0/24` | 文档地址用途，不表示已经完成实验环境配置 |

## 第二篇的以太网、桥接与组播资料

IEEE 链接为工作组项目说明。协议目标、厂商的技术示例和 Linux `v6.1.194` 实现分别核对。ARP、帧长与组播映射还参考上表的 RFC 894、RFC 2464 以及下表的 Wireshark Ethernet。

2026-12-18 复查以太类型范围、双标签布局、快速生成树协商、多生成树区域标识、组播源过滤与聚合组的定义。

| 资料 | 使用范围 |
| --- | --- |
| [RFC 9542](https://www.rfc-editor.org/rfc/rfc9542.html)、[RFC 826](https://www.rfc-editor.org/rfc/rfc826.html) | 以太类型范围、MAC 首字节中的组地址位与通用/本地位，Ethernet/IPv4 ARP 的格式与广播查询、直接应答。第 1、2 章复用 RFC 826 的下一跳地址解析 |
| [IEEE 802.1Q-2022](https://1.ieee802.org/maintenance/p802-1q-rev/)、[802.1ad](https://www.ieee802.org/1/pages/802.1ad.html)、[RFC 7133](https://www.rfc-editor.org/rfc/rfc7133.html) | 网桥与 VLAN、提供商桥接、客户与服务标签的排列和协议编号 |
| IEEE [802.1w](https://www.ieee802.org/1/pages/802.1w.html)、[802.1s](https://www.ieee802.org/1/pages/802.1s.html) | 快速重配置和多生成树的设计目标，作为历史项目说明使用 |
| Cisco [RSTP](https://www.cisco.com/c/en/us/support/docs/lan-switching/spanning-tree-protocol/24062-146.html)、[MSTP](https://www.cisco.com/c/en/us/support/docs/lan-switching/spanning-tree-protocol/24248-147.html) | 在线技术说明，未固定产品版本。用于端口角色、提议与同意握手、区域配置与 VLAN 映射示例 |
| [RFC 1112](https://www.rfc-editor.org/rfc/rfc1112.html)、[RFC 4541](https://www.rfc-editor.org/rfc/rfc4541.html) | IPv4 组播到 Ethernet 的地址映射，IGMP/MLD 侦听、路由器端口与控制报文处理建议。RFC 4541 为信息性文档 |
| [RFC 9776](https://www.rfc-editor.org/rfc/rfc9776.html)、[RFC 9777](https://datatracker.ietf.org/doc/html/rfc9777) | IGMPv3 和 MLDv2 的查询、报告与源过滤语义。两份规范分别取代 RFC 3376、RFC 3810 |
| [IEEE 802.1AX-2020](https://1.ieee802.org/tsn/802-1ax-rev/) | 链路聚合组与逻辑链路的关系。Linux 模式名和参数见[Bonding 资料](kernel.md) |

## 第三篇的双栈协议与路由

2026-12-21 复核前缀与汇总、扩展首部、ICMP 差错与路径 MTU、地址寿命和组播源过滤。下表按第三篇实际用到的机制归类。第 29—31 章的路由模型与地址块另见上表的 RFC 1812、RFC 8349 和 RFC 5737。

| 资料 | 使用范围 |
| --- | --- |
| [RFC 791](https://www.rfc-editor.org/rfc/rfc791.html)、[RFC 4632](https://www.rfc-editor.org/rfc/rfc4632.html)、[RFC 3021](https://www.rfc-editor.org/rfc/rfc3021.html)、[RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html) | IPv4 首部长度、分片、前缀表示、点到点 `/31` 与私有地址范围 |
| [RFC 2474](https://www.rfc-editor.org/rfc/rfc2474.html)、[RFC 3168](https://www.rfc-editor.org/rfc/rfc3168.html)、[RFC 6864](https://www.rfc-editor.org/rfc/rfc6864.html) | DS 字段的 DSCP 与 ECN、IPv4 标识的分片与重组语义 |
| [RFC 4291](https://www.rfc-editor.org/rfc/rfc4291.html)、[RFC 4007](https://www.rfc-editor.org/rfc/rfc4007.html)、[RFC 4193](https://www.rfc-editor.org/rfc/rfc4193.html)、[RFC 3849](https://www.rfc-editor.org/rfc/rfc3849.html) | IPv6 地址类别、链路本地区域标识、唯一本地地址与 `2001:db8::/32` 文档前缀 |
| [RFC 8200](https://www.rfc-editor.org/rfc/rfc8200.html)、[RFC 9673](https://www.rfc-editor.org/rfc/rfc9673.html)、[RFC 2675](https://www.rfc-editor.org/rfc/rfc2675.html) | IPv6 基本首部、扩展首部、逐跳选项与 Jumbo Payload 长度。RFC 9673 更新逐跳选项的处理要求，内核实现依基线源码核对 |
| [RFC 826](https://www.rfc-editor.org/rfc/rfc826.html)、[RFC 5227](https://www.rfc-editor.org/rfc/rfc5227.html)、[RFC 2464 第 7 节](https://www.rfc-editor.org/rfc/rfc2464.html#section-7)、[RFC 4861](https://www.rfc-editor.org/rfc/rfc4861.html) | ARP 请求与冲突探测、IPv6 组播到以太网映射、地址解析、邻居可达性与路由器发现 |
| [RFC 792](https://www.rfc-editor.org/rfc/rfc792.html)、[RFC 1812 第 4.3.2 节](https://www.rfc-editor.org/rfc/rfc1812.html#section-4.3.2)、[RFC 4443](https://www.rfc-editor.org/rfc/rfc4443.html) | 两类回显、超时和不可达，差错引用范围与发送限制 |
| [RFC 1191](https://www.rfc-editor.org/rfc/rfc1191.html)、[RFC 8201](https://www.rfc-editor.org/rfc/rfc8201.html)、[RFC 9293 第 3.7.1 节](https://www.rfc-editor.org/rfc/rfc9293.html#section-3.7.1)、[RFC 6691](https://www.rfc-editor.org/rfc/rfc6691.html) | 双栈 PMTUD、TCP MSS 通告与实际段长度的计算。TCP 当前规范以 RFC 9293 为准，RFC 6691 用于对照选项开销 |
| [RFC 4821](https://www.rfc-editor.org/rfc/rfc4821.html)、[RFC 8899](https://www.rfc-editor.org/rfc/rfc8899.html) | 分包层 MTU 探测、探测确认与可用报文长度 |
| [RFC 2992](https://www.rfc-editor.org/rfc/rfc2992.html) | 等价多路径按散列区间选路与成员变化的影响。具体字段与权重另查固定版本内核 |
| [RFC 4861 第 4.2 节](https://www.rfc-editor.org/rfc/rfc4861.html#section-4.2)、[RFC 4861 第 4.6.2 节](https://www.rfc-editor.org/rfc/rfc4861.html#section-4.6.2)、[RFC 4862](https://www.rfc-editor.org/rfc/rfc4862.html)、[RFC 5942](https://www.rfc-editor.org/rfc/rfc5942.html)、[RFC 6724 第 5 节](https://www.rfc-editor.org/rfc/rfc6724.html#section-5) | RA、前缀的 L 和 A 标志、DAD、地址寿命、链上判定及源地址选择 |
| [RFC 1112](https://www.rfc-editor.org/rfc/rfc1112.html)、[RFC 9776](https://www.rfc-editor.org/rfc/rfc9776.html)、[RFC 9777](https://www.rfc-editor.org/rfc/rfc9777.html)、[RFC 7761](https://www.rfc-editor.org/rfc/rfc7761.html) | 主机成员模型、IGMPv3 与 MLDv2 的源过滤，PIM-SM 的共享树、源树及上游检查 |
| [RFC 4607](https://www.rfc-editor.org/rfc/rfc4607.html) | 源特定组播的地址范围、订阅语义与上游选择 |

## 第四篇的路由器协议与服务

2026-12-15 查阅下列规范。2026-12-21 补核 DHCP 续期与旧前缀寿命、DNS 否定缓存、PPP-Max-Payload、eBGP 导入策略、VRRP 定时及 NAT64 知名前缀限制。特定实现的限制见[项目资料](projects.md)。

| 资料 | 本次使用范围 |
| --- | --- |
| [RFC 1812](https://www.rfc-editor.org/rfc/rfc1812.html)、[RFC 3704](https://www.rfc-editor.org/rfc/rfc3704.html)、[RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html)、[RFC 3849](https://www.rfc-editor.org/rfc/rfc3849.html) | 第 37、38、46 章的 IPv4 转发、多宿主入口检查与双栈文档地址 |
| [RFC 4890](https://www.rfc-editor.org/rfc/rfc4890.html)、[RFC 6092](https://www.rfc-editor.org/rfc/rfc6092.html) | 第 40、49、51 章的 ICMPv6 过滤与边缘 IPv6 入站控制 |
| [RFC 3022](https://www.rfc-editor.org/rfc/rfc3022.html)、[RFC 4787](https://www.rfc-editor.org/rfc/rfc4787.html) | 第 42 章的传统 NAT 与 UDP 回流术语 |
| [RFC 2131](https://www.rfc-editor.org/rfc/rfc2131.html)、[RFC 2132](https://www.rfc-editor.org/rfc/rfc2132.html)、[RFC 9915](https://www.rfc-editor.org/rfc/rfc9915.html) | 第 43 章的 DHCPv4 租约和选项、DHCPv6 地址与前缀委派。RFC 9915 取代 RFC 8415 |
| [RFC 7084](https://www.rfc-editor.org/rfc/rfc7084.html)、[RFC 9096](https://www.rfc-editor.org/rfc/rfc9096.html)、[RFC 4861](https://www.rfc-editor.org/rfc/rfc4861.html)、[RFC 4862](https://www.rfc-editor.org/rfc/rfc4862.html)、[RFC 8106](https://www.rfc-editor.org/rfc/rfc8106.html) | 第 37、43、49 章的边缘路由器、前缀剩余寿命、RA、自动配置和 DNS 通告 |
| [RFC 9499](https://www.rfc-editor.org/rfc/rfc9499.html)、[RFC 1034](https://www.rfc-editor.org/rfc/rfc1034.html)、[RFC 1035](https://www.rfc-editor.org/rfc/rfc1035.html)、[RFC 2308](https://www.rfc-editor.org/rfc/rfc2308.html)、[RFC 7766](https://www.rfc-editor.org/rfc/rfc7766.html)、[RFC 6761](https://www.rfc-editor.org/rfc/rfc6761.html) | 第 44、51 章的 DNS 角色、资源记录、负缓存、TCP 支持与测试域名 |
| [RFC 1661](https://www.rfc-editor.org/rfc/rfc1661.html)、[RFC 2516](https://www.rfc-editor.org/rfc/rfc2516.html)、[RFC 4638](https://www.rfc-editor.org/rfc/rfc4638.html)、[RFC 1332](https://www.rfc-editor.org/rfc/rfc1332.html)、[RFC 5072](https://www.rfc-editor.org/rfc/rfc5072.html) | 第 45 章的 PPP、PPPoE、负载协商、IPCP 和 IPv6CP |
| [RFC 2328](https://www.rfc-editor.org/rfc/rfc2328.html)、[RFC 5340](https://www.rfc-editor.org/rfc/rfc5340.html)、[RFC 4271](https://www.rfc-editor.org/rfc/rfc4271.html)、[RFC 8212](https://www.rfc-editor.org/rfc/rfc8212.html) | 第 47 章的 OSPFv2、OSPFv3、BGP 及 eBGP 的显式收发策略 |
| [RFC 9568](https://www.rfc-editor.org/rfc/rfc9568.html) | 第 48 章的 VRRPv3 虚拟地址、角色与定时器。该规范取代 RFC 5798，FRR 10.2 的说明仍采用旧版术语 |
| [RFC 6052](https://www.rfc-editor.org/rfc/rfc6052.html)、[RFC 6146](https://www.rfc-editor.org/rfc/rfc6146.html)、[RFC 6147](https://www.rfc-editor.org/rfc/rfc6147.html)、[RFC 6877](https://www.rfc-editor.org/rfc/rfc6877.html)、[RFC 6333](https://www.rfc-editor.org/rfc/rfc6333.html) | 第 49 章的 IPv4 嵌入地址及知名前缀限制、有状态 NAT64、DNS64、464XLAT 与 DS-Lite |

## 第六篇的隧道、代理、组网、测量与现实网络

2026-12-15 按主题整理，2026-12-21 扩写时复核完整 SRH、HTTP Datagram 的请求流关联、ICE 提名、TURN 许可与通道、NAT 映射与过滤及 DNS-SD 的服务解析。非 RFC 协议和实现资料见[项目索引](projects.md)，包括 SOCKS4/4a、Shadowsocks、WireGuard、UPnP IGD、MEF 与 Virtio。

| 章节与主题 | 协议资料 |
| --- | --- |
| 第 76—77 章 CoDel、FQ-CoDel、DSCP 与经典 ECN | [RFC 8289](https://www.rfc-editor.org/rfc/rfc8289.html)、[RFC 8290](https://www.rfc-editor.org/rfc/rfc8290.html)、[RFC 2474](https://www.rfc-editor.org/rfc/rfc2474.html)、[RFC 3168](https://www.rfc-editor.org/rfc/rfc3168.html) |
| 第 78—79 章 IP 封装、路径 MTU、GRE 与 IPv6 过渡 | [RFC 2003](https://www.rfc-editor.org/rfc/rfc2003.html)、[RFC 7348](https://www.rfc-editor.org/rfc/rfc7348.html)、[RFC 8201](https://www.rfc-editor.org/rfc/rfc8201.html)、[RFC 2784](https://www.rfc-editor.org/rfc/rfc2784.html)、[RFC 2890](https://www.rfc-editor.org/rfc/rfc2890.html)、[RFC 4213](https://www.rfc-editor.org/rfc/rfc4213.html) |
| 第 80 章 L2TPv3、以太网伪线与 Geneve，VXLAN 见上行 | [RFC 3931](https://www.rfc-editor.org/rfc/rfc3931.html)、[RFC 4719](https://www.rfc-editor.org/rfc/rfc4719.html)、[RFC 8926](https://www.rfc-editor.org/rfc/rfc8926.html) |
| 第 81 章 MPLS 标签、流量类别、SRH 与 SRv6 行为 | [RFC 3031](https://www.rfc-editor.org/rfc/rfc3031.html)、[RFC 3032](https://www.rfc-editor.org/rfc/rfc3032.html)、[RFC 5462](https://www.rfc-editor.org/rfc/rfc5462.html)、[RFC 8754](https://www.rfc-editor.org/rfc/rfc8754.html)、[RFC 8986](https://www.rfc-editor.org/rfc/rfc8986.html) |
| 第 82—83 章 TLS 身份、HTTP 目标形式、CONNECT 与 SOCKS5 | [RFC 8446](https://www.rfc-editor.org/rfc/rfc8446.html)、[RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html)、[RFC 9525](https://www.rfc-editor.org/rfc/rfc9525.html)、[RFC 9112](https://www.rfc-editor.org/rfc/rfc9112.html)、[RFC 1928](https://www.rfc-editor.org/rfc/rfc1928.html) |
| 第 85 章 QUIC 流、HTTP 多路复用、数据报与 UDP、IP 代理 | [RFC 9000](https://www.rfc-editor.org/rfc/rfc9000.html)、[RFC 9113](https://www.rfc-editor.org/rfc/rfc9113.html)、[RFC 9114](https://www.rfc-editor.org/rfc/rfc9114.html)、[RFC 9221](https://www.rfc-editor.org/rfc/rfc9221.html)、[RFC 9297](https://www.rfc-editor.org/rfc/rfc9297.html)、[RFC 9298](https://www.rfc-editor.org/rfc/rfc9298.html)、[RFC 9484](https://www.rfc-editor.org/rfc/rfc9484.html) |
| 第 90 章加密 DNS 的三种传输 | [RFC 7858](https://www.rfc-editor.org/rfc/rfc7858.html)、[RFC 8484](https://www.rfc-editor.org/rfc/rfc8484.html)、[RFC 9250](https://www.rfc-editor.org/rfc/rfc9250.html) |
| 第 94—95 章 IPsec 架构、AH、ESP、IKEv2 与地址转换 | [RFC 4301](https://www.rfc-editor.org/rfc/rfc4301.html)、[RFC 4302](https://www.rfc-editor.org/rfc/rfc4302.html)、[RFC 4303](https://www.rfc-editor.org/rfc/rfc4303.html)、[RFC 7296](https://www.rfc-editor.org/rfc/rfc7296.html)、[RFC 3948](https://www.rfc-editor.org/rfc/rfc3948.html) |
| 第 98 章 UDP 和 TCP 转换行为、共享地址与 CGNAT | [RFC 4787](https://www.rfc-editor.org/rfc/rfc4787.html)、[RFC 7857](https://www.rfc-editor.org/rfc/rfc7857.html)、[RFC 6598](https://www.rfc-editor.org/rfc/rfc6598.html)、[RFC 6888](https://www.rfc-editor.org/rfc/rfc6888.html)、[RFC 5382](https://www.rfc-editor.org/rfc/rfc5382.html) |
| 第 99—100 章反射与中继、候选检查、打洞和端口租约 | [RFC 8489](https://www.rfc-editor.org/rfc/rfc8489.html)、[RFC 8656](https://www.rfc-editor.org/rfc/rfc8656.html)、[RFC 8445](https://www.rfc-editor.org/rfc/rfc8445.html)、[RFC 5128](https://www.rfc-editor.org/rfc/rfc5128.html)、[RFC 6886](https://www.rfc-editor.org/rfc/rfc6886.html)、[RFC 6887](https://www.rfc-editor.org/rfc/rfc6887.html) |
| 第 106 章 mDNS、DNS-SD 与 DNS 术语 | [RFC 6762](https://www.rfc-editor.org/rfc/rfc6762.html)、[RFC 6763](https://www.rfc-editor.org/rfc/rfc6763.html)、[RFC 9499](https://www.rfc-editor.org/rfc/rfc9499.html) |
| 第 105、107、118—119 章时延变化、丢失与测量方法 | [RFC 3393](https://www.rfc-editor.org/rfc/rfc3393.html)、[RFC 7680](https://www.rfc-editor.org/rfc/rfc7680.html)、[RFC 7799](https://www.rfc-editor.org/rfc/rfc7799.html)、[RFC 7679](https://www.rfc-editor.org/rfc/rfc7679.html) |
| 第 120 章 TCP 拥塞响应、重传定时与 RACK | [RFC 5681](https://www.rfc-editor.org/rfc/rfc5681.html)、[RFC 6298](https://www.rfc-editor.org/rfc/rfc6298.html)、[RFC 8985](https://www.rfc-editor.org/rfc/rfc8985.html) |
| [现实网络专题](../part06-advanced-networking/topics/home-to-cloud-service-path.md)中的 AS、BGP、示例 ASN 和域名，2026-12-22 核对。DNS、TCP、TLS 和 HTTP/1.1 沿用前文索引 | [RFC 1930](https://www.rfc-editor.org/rfc/rfc1930.html)、[RFC 4271](https://www.rfc-editor.org/rfc/rfc4271.html)、[RFC 5398](https://www.rfc-editor.org/rfc/rfc5398.html)、[RFC 6793](https://www.rfc-editor.org/rfc/rfc6793.html)、[RFC 2606](https://www.rfc-editor.org/rfc/rfc2606.html) |

## 第七篇的管理、升级与产品验收

2026-12-15 初查，2026-12-22 复核确认提交、运行状态、升级清单和验收口径。章节中的事务和双槽策略为产品设计示例。样机实验借鉴测试环境和记录方法，未执行完整标准测试。

| 核对范围 | 一手资料 |
| --- | --- |
| 第 121、137 章帧长、隔离环境和业务负载记录 | [RFC 2544](https://www.rfc-editor.org/rfc/rfc2544.html)、[RFC 6815](https://www.rfc-editor.org/rfc/rfc6815.html)、[RFC 9411](https://www.rfc-editor.org/rfc/rfc9411.html) |
| 第 133 章 NMDA 预期与运行状态、NETCONF 确认提交 | [RFC 8342](https://www.rfc-editor.org/rfc/rfc8342.html)、[RFC 6241 第 8.4 节](https://datatracker.ietf.org/doc/html/rfc6241#section-8.4) |
| 第 134、135 章固件更新架构、清单兼容性和单调序列号 | [RFC 9019](https://www.rfc-editor.org/rfc/rfc9019.html)、[RFC 9124](https://www.rfc-editor.org/rfc/rfc9124.html) |

## 模型、协议编号与抓包说明

| 资料 | 版本与用途 |
| --- | --- |
| [ITU-T X.200](https://www.itu.int/rec/T-REC-X.200-199407-I/en) | 07/1994 版本，OSI 基本参考模型 |
| [IANA Protocol Numbers](https://www.iana.org/assignments/protocol-numbers) | 在线注册表，核对 TCP、UDP 与 IPv6 后续首部编号 |
| [Wireshark Ethernet](https://wiki.wireshark.org/Ethernet) | 在线项目说明，Ethernet 帧组成及前导码、FCS 的抓包可见性 |

工具和接口资料见[内核与系统接口](kernel.md)以及[项目资料](projects.md)。原 V0.1 规划引用的资料仍保留在[规划记录](../docs/planning/outline-v0.1.md)，其查阅状态与当前章节分别记录。

TODO：在深入各协议主题时补齐相关更新、勘误与具体实现差异。

[参考资料入口](README.md)
