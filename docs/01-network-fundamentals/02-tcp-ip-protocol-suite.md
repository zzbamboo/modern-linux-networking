# TCP/IP协议族结构和协议

TCP/IP 协议族以 IP 为核心。应用层定义通信双方交换什么消息，传输层负责端到端传输，网际层负责跨网络寻址和转发，链路层负责把数据送到下一跳。下图以 HTTPS 为例，箭头从上层消息指向承载它的下层协议，链路层以以太网为例。[RFC 1122](https://www.rfc-editor.org/rfc/rfc1122.html#section-1.1.3) · [RFC 9114](https://www.rfc-editor.org/rfc/rfc9114.html#section-2)

```mermaid
flowchart TB
    accTitle: HTTPS 的两种 TCP/IP 协议栈
    subgraph application["应用层"]
        h12["HTTP/1.1 或 HTTP/2"] --> tls["TLS"]
        h3["HTTP/3"]
    end
    subgraph transport["传输层"]
        tcp["TCP"]
        quic["QUIC（集成 TLS 握手）"] --> udp["UDP"]
    end
    subgraph internet["网际层"]
        ip["IPv4 或 IPv6"]
    end
    subgraph link["链路层"]
        ethernet["以太网"]
    end
    tls --> tcp
    h3 --> quic
    tcp --> ip
    udp --> ip
    ip --> ethernet
```

下表沿用第 04 至 07 章的顺序。第 04 章对应四层模型中链路层的数据链路部分，第 05 章的网络层对应网际层。标有 **跨层** 的条目会说明它连接了哪些层，或为何它的用途和实际承载方式分属不同层。

## 数据链路层

| 协议或技术 | 用途与承载 |
| --- | --- |
| [Ethernet](04-data-link-layer/01-ethernet.md) | 定义以太网帧的格式和 MAC 寻址，在有线局域网中传输帧。 |
| [IEEE 802.11 MAC](04-data-link-layer/02-ieee-802-11-mac.md) | 定义 Wi-Fi 的 MAC 帧和无线信道访问方式。 |
| [ARP](04-data-link-layer/03-arp.md) | **跨层**。由以太网直接承载，用于查询同一链路上 IPv4 下一跳的 MAC 地址。[RFC 826](https://www.rfc-editor.org/rfc/rfc826.html) |
| [PPP](04-data-link-layer/04-ppp.md) | 在点对点链路上协商链路参数，并封装 IP 等网络层报文。 |
| [PPPoE](04-data-link-layer/05-pppoe.md) | 在以太网帧内承载 PPP，常用于宽带接入。 |
| [VLAN](04-data-link-layer/06-vlan.md) | 按 IEEE 802.1Q 给以太网帧加标签，用 VLAN ID 区分逻辑局域网。 |
| [QinQ](04-data-link-layer/07-qinq.md) | 在客户 VLAN 标签外再加一层服务商标签，用于区分不同客户的流量。 |
| [STP](04-data-link-layer/08-stp.md) | 在有冗余链路的交换网络中选出无环的转发拓扑。 |
| [LACP](04-data-link-layer/09-lacp.md) | 协商哪些物理链路可以组成一条逻辑链路。 |
| [LLDP](04-data-link-layer/10-lldp.md) | 向直连邻居通告设备、端口和能力信息。 |
| [IEEE 802.1X](04-data-link-layer/11-ieee-802-1x.md) | 对接入交换端口或无线网络的设备或用户进行认证，并控制是否放行流量。 |
| [MACsec](04-data-link-layer/12-macsec.md) | 为链路上的以太网帧提供完整性保护和可选加密。 |
| [L2TP](04-data-link-layer/13-l2tp.md) | **跨层**。跨 IP 网络隧道传送二层流量。L2TPv2 通常用 UDP 承载 PPP，L2TPv3 也可直接运行在 IP 上。[RFC 2661](https://www.rfc-editor.org/rfc/rfc2661.html#section-8) · [RFC 3931](https://www.rfc-editor.org/rfc/rfc3931.html) |
| [VXLAN](04-data-link-layer/14-vxlan.md) | **跨层**。通过 UDP/IP 传送以太网帧，在三层网络上构建虚拟二层网络。 |
| [Geneve](04-data-link-layer/15-geneve.md) | **跨层**。通过 UDP/IP 封装以太网帧等载荷，并可用扩展选项携带虚拟网络的元数据。[RFC 8926](https://www.rfc-editor.org/rfc/rfc8926.html) |

以 VXLAN 为例，省略外层链路首部后，线上报文从外到内是 `[外层 IP][UDP][VXLAN][内层以太网帧]`。[RFC 7348](https://www.rfc-editor.org/rfc/rfc7348.html#section-5)

## 网络层

| 协议或技术 | 用途与承载 |
| --- | --- |
| [IPv4](05-network-layer/01-ipv4.md) | 使用 32 位地址，让路由器把数据报逐跳转发到目的网络。 |
| [IPv6](05-network-layer/02-ipv6.md) | 使用 128 位地址，并通过扩展首部承载可选的网络层功能。 |
| [ICMP](05-network-layer/03-icmp.md) | 报告目的不可达等 IP 层错误，也提供 `ping` 使用的回显报文。IPv6 使用对应的 ICMPv6。 |
| [NDP](05-network-layer/04-ndp.md) | **跨层**。使用 ICMPv6 发现邻居和路由器，并解析 IPv6 下一跳的链路层地址。[RFC 4861](https://www.rfc-editor.org/rfc/rfc4861.html#section-3) |
| [IGMP](05-network-layer/05-igmp.md) | 让邻接路由器获知链路上的 IPv4 组播成员关系。 |
| [MLD](05-network-layer/06-mld.md) | 使用 ICMPv6 让路由器发现直连链路上的 IPv6 组播监听者。 |
| [OSPF](05-network-layer/07-ospf.md) | 直接通过 IP 交换链路状态，在同一自治系统内计算路由。 |
| [IS-IS](05-network-layer/08-is-is.md) | **跨层**。在同一自治系统内计算路由，协议报文直接由链路层承载。[RFC 1195](https://www.rfc-editor.org/rfc/rfc1195.html) |
| [BGP](05-network-layer/09-bgp.md) | **跨层**。用 TCP 连接交换网络可达性和路径属性，是自治系统间交换路由的主要协议。[RFC 4271](https://www.rfc-editor.org/rfc/rfc4271.html#section-1) |
| [PIM](05-network-layer/10-pim.md) | 让路由器建立组播分发树，向有接收者的网络转发组播流量。 |
| [VRRP](05-network-layer/11-vrrp.md) | **跨层**。通过 IP 通告选出当前负责转发的路由器，切换时由接任者继续使用同一虚拟 IP 和虚拟 MAC 地址。[RFC 9568](https://www.rfc-editor.org/rfc/rfc9568.html) |
| [BFD](05-network-layer/12-bfd.md) | **跨层**。快速检测双向转发路径故障，在 IP 网络中通常通过 UDP 发送 BFD 控制报文。[RFC 5880](https://www.rfc-editor.org/rfc/rfc5880.html) · [RFC 5881](https://www.rfc-editor.org/rfc/rfc5881.html#section-4) |
| [IPsec](05-network-layer/13-ipsec.md) | 在 IP 层保护流量。**跨层**的例子是 NAT 穿越时将 ESP 报文封装在 UDP 中。[RFC 4301](https://www.rfc-editor.org/rfc/rfc4301.html) · [RFC 3948](https://www.rfc-editor.org/rfc/rfc3948.html) |
| [GRE](05-network-layer/14-gre.md) | 在外层 IP 报文内承载多种协议的载荷，用于建立通用隧道。 |
| [IP-in-IP](05-network-layer/15-ip-in-ip.md) | 把一个 IP 数据报装进另一个 IP 数据报，例如在 IPv4 中封装 IPv4。 |
| [WireGuard](05-network-layer/16-wireguard.md) | **跨层**。把加密后的内层 IP 包放进外层 UDP/IP 报文，构建三层 VPN。[WireGuard 协议](https://www.wireguard.com/protocol/) |
| [MPLS](05-network-layer/17-mpls.md) | **跨层**。按标签转发报文。承载 IP 时，标签栈位于链路层首部和内层 IP 首部之间，常称 L2.5。[RFC 3032](https://www.rfc-editor.org/rfc/rfc3032.html#section-2.1) |
| [LDP](05-network-layer/18-ldp.md) | **跨层**。用 UDP 发现邻居，用 TCP 会话交换 MPLS 标签绑定。[RFC 5036](https://www.rfc-editor.org/rfc/rfc5036.html#section-2.5) |
| [RSVP-TE](05-network-layer/19-rsvp-te.md) | **跨层**。通过 IP 寻址和传递信令，建立可预留资源的 MPLS 流量工程路径。[RFC 3209](https://www.rfc-editor.org/rfc/rfc3209.html) |
| [SR-MPLS](05-network-layer/20-sr-mpls.md) | **跨层**。把有序的路径段编码成 MPLS 标签栈，引导报文经过指定路径。[RFC 8660](https://www.rfc-editor.org/rfc/rfc8660.html) |
| [SRv6](05-network-layer/21-srv6.md) | 用 IPv6 地址表示路径段，可通过段路由首部携带一系列要经过的路径段。 |
| [EVPN](05-network-layer/22-evpn.md) | **跨层**。借助 BGP 分发 MAC 地址等可达信息，为 MPLS 或 VXLAN 承载的以太网 VPN 提供控制平面。[RFC 7432](https://www.rfc-editor.org/rfc/rfc7432.html) · [RFC 8365](https://www.rfc-editor.org/rfc/rfc8365.html) |

## 传输层

| 协议 | 用途与承载 |
| --- | --- |
| [TCP](06-transport-layer/01-tcp.md) | 在 IP 之上提供面向连接、可靠且有序的字节流。 |
| [UDP](06-transport-layer/02-udp.md) | 在 IP 之上提供无连接的数据报传输，不保证交付和顺序。 |
| [QUIC](06-transport-layer/03-quic.md) | 在同属传输层的 UDP 上提供多路复用的可靠流，并集成 TLS 1.3 握手，为 HTTP/3 提供传输服务。[RFC 9000](https://www.rfc-editor.org/rfc/rfc9000.html) · [RFC 9001](https://www.rfc-editor.org/rfc/rfc9001.html) |

## 应用层

| 协议 | 用途与承载 |
| --- | --- |
| [DNS](07-application-layer/01-dns.md) | 查询域名对应的 IP 地址等记录，传统 DNS 可使用 UDP 或 TCP。 |
| [DHCP](07-application-layer/02-dhcp.md) | **跨层**。通过 UDP 为主机自动分配 IP 地址或提供 DNS 服务器等网络配置。[RFC 2131](https://www.rfc-editor.org/rfc/rfc2131.html) · [RFC 9915](https://www.rfc-editor.org/rfc/rfc9915.html) |
| [HTTP](07-application-layer/03-http.md) | 定义客户端请求和服务器响应的语义，用于获取资源和调用 Web API。 |
| [HTTPS](07-application-layer/04-https.md) | 通过 TLS 保护的连接使用 HTTP，常见的两种协议栈见上图。 |
| [TLS](07-application-layer/05-tls.md) | **跨层**。为应用提供对端认证、加密和完整性保护。用于 TCP 时通过 TLS 记录层传输，在 QUIC 中由 QUIC 承载 TLS 握手并保护数据包。[RFC 8446](https://www.rfc-editor.org/rfc/rfc8446.html) · [RFC 9001](https://www.rfc-editor.org/rfc/rfc9001.html#section-4) |
| [SSH](07-application-layer/06-ssh.md) | 提供安全的远程登录、命令执行和端口转发，通常使用 TCP。 |
| [NTP](07-application-layer/07-ntp.md) | 通过网络对时，通常使用 UDP。 |
| [SNMP](07-application-layer/08-snmp.md) | 查询和管理网络设备，并接收设备发出的告警通知。 |
| [Syslog](07-application-layer/09-syslog.md) | 定义系统日志的消息格式，支持把日志发往远程收集器。 |
| [TFTP](07-application-layer/10-tftp.md) | 通过 UDP 读写文件，常用于网络启动和设备部署。 |
| [IKE](07-application-layer/11-ike.md) | **跨层**。通常通过 UDP 交换控制报文，为 IPsec 进行对端认证并协商安全关联和密钥。[RFC 7296](https://www.rfc-editor.org/rfc/rfc7296.html) |
