# 从家庭网络到云服务器的 HTTPS 访问全程

> 状态：V0.3 技术原理已完善。
> 文档版本：Broadband Forum TR-101 Issue 2、TR-156 Issue 4，3GPP TS 23.501 V18.11.0，BGP-4、TCP、TLS 1.3 和 HTTP/1.1 规范，AWS 与阿里云在线文档。

## 1. 场景与全程

家里的电脑打开 `https://web.example/status`。浏览器拿到了网页，说明域名解析、去程、云端接入、应用处理和回程都完成了。下面跟踪一次新建的 IPv4 连接，使用 TCP 443、TLS 1.3 和 HTTP/1.1。家庭宽带采用光猫桥接，家用路由器拨号，运营商部署了运营商级 NAT（CGNAT）。云端以 AWS EC2 实例直接提供 HTTPS 为例。

公网地址、域名和拓扑中的 ASN 均为文档示例，端口号用于推演。后文列出的报文和路径均为算例。[RFC 2606](https://www.rfc-editor.org/rfc/rfc2606.html)、[RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html)、[RFC 5398](https://www.rfc-editor.org/rfc/rfc5398.html)

```mermaid
flowchart TD
    pc["家庭电脑与浏览器"] -->|"Wi-Fi，交给默认网关"| rg["家用路由器：第一次源地址转换"]
    rg -->|"光猫、光纤、OLT、汇聚"| bng["运营商 BNG：终结 PPPoE 会话"]
    bng --> cgn["运营商 CGNAT：第二次源地址转换"]
    cgn --> edge["运营商边界路由器：按已安装路由转发"]
    edge -->|"跨网互联"| igw["云平台互联网网关：公网地址映射"]
    igw --> vpc["VPC 子网与实例虚拟网卡"]
    vpc --> app["云主机的 TCP 443 服务"]
```

图中是业务请求的逻辑去程。域名解析先取得目标地址，TCP 握手和后续响应还需要反向可达。

## 2. 访问前，家庭网络和宽带各自完成接入

电脑连接 Wi-Fi 后，在家庭局域网（LAN）里通过动态主机配置协议（DHCP）取得 `192.168.1.24/24`。家用路由器提供默认网关 `192.168.1.1`，并把自己的 LAN 地址作为域名系统（DNS）转发器地址交给电脑。电脑由此知道本地网段、往哪发外网流量，以及找谁解析域名。[第 43 章 DHCP 与前缀委派](../../part04-linux-router/43-dhcp-and-prefix-delegation.md)

家用路由器同时在广域网（WAN）侧运行以太网上的点对点协议（PPPoE）。桥接的光猫把接入帧送进光纤网络，经运营商侧的光线路终端（OLT）和以太网汇聚，到达宽带网络网关（BNG）。在本例中，BNG 终结 PPPoE 会话。PPP 协商完成后，路由器获得示例 WAN 地址 `100.64.12.34` 和走该会话的 IPv4 默认路由。[Broadband Forum TR-156 Issue 4](https://www.broadband-forum.org/pdfs/tr-156-4-0-0.pdf)、[第 45 章 PPPoE 与 WAN 接入](../../part04-linux-router/45-ppp-and-pppoe.md)

这两份接入状态各自维护。拨号断开时，电脑仍可能连着 Wi-Fi、持有 DHCP 租约并打开路由器管理页。若宽带采用以太网 IP 接入（IPoE），WAN 配置可以改由运营商的 DHCP 提供。若光猫工作在路由模式，负责取得 WAN 地址和执行家庭 NAT 的也可能是光猫。[Broadband Forum TR-101 Issue 2](https://www.broadband-forum.org/pdfs/tr-101-2-0-0.pdf)

## 3. DNS 把网站名称解析成目标地址

浏览器从 URL 中取出主机名 `web.example` 和请求路径 `/status`。本例假设终端的解析缓存未命中，终端向家用路由器上的 DNS 转发器查询这个名字的 A 记录。电脑的 DNS 查询先在家庭局域网内送到 `192.168.1.1`。转发器也没有缓存时，再向上游递归解析器发出自己的查询。对实际注册域名，递归解析器在需要时按 DNS 委派关系查找权威服务器，并按记录的生存时间（TTL）缓存结果。[RFC 1034](https://www.rfc-editor.org/rfc/rfc1034.html)、[第 44 章 DNS 与缓存](../../part04-linux-router/44-dns-and-dnsmasq.md)

本例假设 A 记录返回 `198.51.100.20`。DNS 查询的直接目标是解析服务。它返回地址后，浏览器才向 `198.51.100.20:443` 建立业务连接，同时保留 URL 里的域名供后面的 TLS 和 HTTP 使用。若终端已有有效的 DNS 缓存，这次访问可以从缓存取得地址。

## 4. 第一个 TCP SYN 如何离开家里

1. 电脑选择临时源端口 `51514`，生成 TCP SYN。IP 源地址是 `192.168.1.24`，目的地址是 `198.51.100.20`，目的端口是 `443`。
2. 电脑查路由。目的地址在 `192.168.1.0/24` 之外，下一跳为 `192.168.1.1`。邻居缓存为空时，电脑用地址解析协议（ARP）查询家庭网关的 MAC 地址。链路上把数据交给网关，IP 包内的目的地址仍为 `198.51.100.20`。
3. 家用路由器从 LAN 收到 IP 包，查路由选中 WAN 的 PPPoE 会话。源网络地址转换（SNAT）将 `192.168.1.24:51514` 映射为 `100.64.12.34:53001`，并保存供回包使用的映射。随后 IP 包经 PPPoE 封装发往运营商。
4. BNG 从会话中取出业务 IP 包，送入运营商的 IP 网络。流量再经 CGNAT，把源端点映射为 `203.0.113.45:61003`。共享地址段 `100.64.0.0/10` 用于运营商侧的共享地址部署。远端看到的是这次转换后的公网源端点。[第 26 章 ARP 与 NDP](../../part03-layer3/26-arp-ndp-and-neighbors.md)、[第 42 章 NAT](../../part04-linux-router/42-nat-and-hairpin.md)、[RFC 6598](https://www.rfc-editor.org/rfc/rfc6598.html)、[RFC 6888](https://www.rfc-editor.org/rfc/rfc6888.html)、[第 98 章 NAT 映射与 CGNAT](../98-nat-behaviors-and-cgnat.md)

路由转发时，每段链路按自身的方式封装，IPv4 的生存时间（TTL）按路由跳递减。在本例中，从电脑到云公网入口的目的 IP 和目的端口一直是 `198.51.100.20:443`。变化的是每段链路的封装和两处 NAT 改写的源端点。[第 2 章 封装与逐跳转发](../../part01-fundamentals/02-network-models-and-encapsulation.md)

## 5. 运营商怎样把包送到云平台

**自治系统（Autonomous System，AS）**是一组对外体现统一路由策略的网络。**自治系统编号（Autonomous System Number，ASN）**标识一个 AS，一家运营商可以运营多个 AS。例如，APNIC 登记可查到中国电信的 `AS4134`、中国联通的 `AS4837` 和中国移动的 `AS9808`。**边界网关协议（BGP）**让路由器通告或撤销地址前缀的可达信息。外部 BGP（eBGP）用于不同 AS 之间，内部 BGP（iBGP）可在同一 AS 中传播 BGP 路径。[RFC 1930](https://www.rfc-editor.org/rfc/rfc1930.html)、[RFC 4271](https://www.rfc-editor.org/rfc/rfc4271.html)、[RFC 6793](https://www.rfc-editor.org/rfc/rfc6793.html)、[APNIC AS4134](https://wq.apnic.net/apnic-bin/whois.pl?form_type=advanced&searchtext=AS4134)、[AS4837](https://wq.apnic.net/apnic-bin/whois.pl?form_type=advanced&searchtext=AS4837)、[AS9808](https://wq.apnic.net/apnic-bin/whois.pl?form_type=advanced&searchtext=AS9808)

运营商和云厂商可以依约对等互联（peering），例如通过直连或互联网交换点（IXP）。运营商也可以向转接服务商（transit provider）采购更广范围的可达性。各网络按自己的策略决定接收、优选和继续通告哪些前缀。[Internet Society 互联网互联说明](https://www.internetsociety.org/policybriefs/internetinterconnection/)

假设云厂商 `AS64498` 通告 `198.51.100.0/24`，其中包含浏览器实际连接的 `198.51.100.20`。家庭接入运营商 `AS64496` 通过两个 eBGP 邻居学到这个前缀。

| 接入运营商从哪里收到通告 | 收到的 AS 路径 `AS_PATH` | 接入运营商配置的本地优先级 `LOCAL_PREF` |
| --- | --- | --- |
| 云厂商直连 | `64498` | 200 |
| 转接服务商 `AS64497` | `64497 64498` | 100 |

在这两个路径中，最左侧是通告给接入运营商的相邻 AS，最右侧是起源 AS。转接服务商向外通告时把自己的 ASN 加到路径左侧，BGP 也可以据此检测包含本地 ASN 的路由环路。假定两条路由都被接收且下一跳都可达，按表中的优先级选择直连。把转接路径的本地优先级改为 250，它便可以优先于更短的直连路径。保持原策略时，如果直连路由被撤销且转接路由仍然可用，流量可切换到转接出口。[RFC 4271 第 5.1 和 9.1 节](https://www.rfc-editor.org/rfc/rfc4271.html#section-5.1)、[第 47 章 BGP 与路由策略](../../part04-linux-router/47-dynamic-routing-and-frr.md)

这些通告、策略和选路发生在控制面。业务 SYN 到达时，路由器在数据面用目的 IP 按已安装的转发信息库（FIB）查最长匹配前缀，再交给对应下一跳。本例假设没有更长前缀覆盖 `198.51.100.20`。运营商内部还需要一条能到达所选 BGP 下一跳的路径，通常由内部路由提供。[第 29 章 路由表与 FIB](../../part03-layer3/29-linux-routing-model-and-fib.md)、[第 30 章 最长前缀匹配](../../part03-layer3/30-longest-prefix-match-and-nexthops.md)

## 6. 云平台怎样把公网地址映射到服务

虚拟私有云（Virtual Private Cloud，VPC）给租户提供逻辑 IP 网络。示例 EC2 实例的弹性网络接口（ENI）接在 VPC 子网内，私网地址为 `10.0.1.20`。VPC 已挂接互联网网关（Internet Gateway，IGW），实例子网有指向 IGW 的 IPv4 默认路由，公网地址 `198.51.100.20` 已与实例关联。[AWS VPC 子网](https://docs.aws.amazon.com/vpc/latest/userguide/configure-subnets.html)、[AWS VPC 路由表](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Route_Tables.html)、[AWS 弹性网络接口](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-eni.html)

1. SYN 从云平台公网侧进入。在 AWS 的逻辑模型中，IGW 把报文的目的地址 `198.51.100.20` 映射为 `10.0.1.20`，目的端口仍为 `443`。这样，Linux 网卡上只有私网 IPv4 地址，仍可以收到公网连接。
2. 子网的网络访问控制列表（网络 ACL）和实例网卡关联的安全组都要允许相应流量。网络 ACL 分别检查入站和出站。AWS 安全组维护连接状态，自动允许已放行连接的响应。
3. 云主机收到目的为 `10.0.1.20:443` 的 SYN。主机防火墙放行后，Linux TCP 层按本地地址和端口匹配监听套接字。如果程序只监听 `127.0.0.1:443`，网卡收到的连接无法匹配这个监听地址。[AWS 互联网网关](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Internet_Gateway.html)、[AWS 网络 ACL](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-network-acls.html)、[AWS 安全组](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-security-groups.html)、[第 14 章 本地收发与转发](../../part01-fundamentals/14-packet-path-overview.md)

阿里云 ECS 普通绑定弹性公网 IP（EIP）的模式也提供网关地址映射。排查这类场景时，云控制台可确认公网 IP 绑定，实例内可确认私网地址、本机路由和应用监听。[阿里云 ECS 绑定 EIP](https://help.aliyun.com/zh/ecs/user-guide/associate-or-disassociate-an-eip)、[阿里云 ECS 安全组](https://help.aliyun.com/zh/ecs/user-guide/security-group-rules/)

## 7. TCP 回包、TLS 握手和网页响应如何回家

云主机的 TCP 层收到 SYN 后，发出 SYN-ACK，目的端点为它看到的客户端 `203.0.113.45:61003`。回包从实例出发，经 VPC 默认路由指向的 IGW 时，源地址映射回 `198.51.100.20`。到达运营商后，CGNAT 根据原有连接映射恢复家庭路由器的 WAN 端点。家用路由器再恢复电脑的 LAN 地址和端口，把包交给 Wi-Fi 上的电脑。[AWS 互联网网关](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Internet_Gateway.html)、[RFC 9293](https://www.rfc-editor.org/rfc/rfc9293.html)、[第 42 章 NAT](../../part04-linux-router/42-nat-and-hairpin.md)

| 观察位置 | 去程 SYN 的源 → 目的 | 回程 SYN-ACK 的源 → 目的 |
| --- | --- | --- |
| 家庭局域网 | `192.168.1.24:51514` → `198.51.100.20:443` | `198.51.100.20:443` → `192.168.1.24:51514` |
| 家用路由器 WAN 侧 | `100.64.12.34:53001` → `198.51.100.20:443` | `198.51.100.20:443` → `100.64.12.34:53001` |
| 公网侧 | `203.0.113.45:61003` → `198.51.100.20:443` | `198.51.100.20:443` → `203.0.113.45:61003` |
| 云实例虚拟网卡 | `203.0.113.45:61003` → `10.0.1.20:443` | `10.0.1.20:443` → `203.0.113.45:61003` |

云侧为家庭公网地址查路，家庭运营商为云侧公网地址查路，跨网回程可以经过不同的互联点。回包仍需到达能处理这条连接映射的 NAT 节点。以示例云子网为例，网络 ACL 的出站规则还要允许回包到客户端临时端口 `61003`。[第 32 章 多路径与转发对称性](../../part03-layer3/32-ecmp-and-path-symmetry.md)、[AWS 网络 ACL](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-network-acls.html)

1. 电脑在 LAN 上收到 SYN-ACK，向服务端回 ACK。服务端收到 ACK 后，TCP 三次握手完成。
2. 浏览器在这条连接中发起 TLS 握手，用服务器名称指示（SNI）告知服务端目标域名 `web.example`，并验证证书身份与原 URL 的域名匹配。TCP 可以已连通，TLS 仍可能因证书或协议协商未通过而结束。
3. TLS 建立后，浏览器在受保护的连接中发送 HTTP 请求 `GET /status`，并带有 `Host: web.example`。服务端应用生成状态码、响应头和响应体。响应经同一 TCP 连接发回，沿用前表的地址与端口映射。浏览器解密后读取 HTTP 响应。[RFC 9293](https://www.rfc-editor.org/rfc/rfc9293.html)、[RFC 8446](https://www.rfc-editor.org/rfc/rfc8446.html)、[RFC 9525](https://www.rfc-editor.org/rfc/rfc9525.html)、[RFC 9112](https://www.rfc-editor.org/rfc/rfc9112.html)

## 8. 换一种接入或云端入口，哪几步会改变

| 场景 | 对以上流程的影响 |
| --- | --- |
| 家用路由器直接取得公网 IPv4 | 家庭 NAT 后的源地址已可在公网路由，算例中的第二层 CGNAT 可以省去 |
| 家庭和网站均可用 IPv6 | DNS 可返回 AAAA 记录。家用路由器可从运营商取得委派前缀，经路由器通告（RA）为终端提供配置。原生 IPv6 路径可直接路由到网站，这里的两级 IPv4 NAT 和云端 IPv4 地址映射流程不适用。[第 34 章 RA 与 SLAAC](../../part03-layer3/34-ipv6-ra-slaac-and-address-selection.md)、[第 49 章 IPv6 路由器与双栈](../../part04-linux-router/49-ipv6-router-and-transition.md) |
| 手机从 Wi-Fi 切换到独立组网的 5G | 访问起点变成手机、基站和运营商核心网的用户面功能（UPF）。对比结果前先确认两次访问的目标地址和地址族。[3GPP TS 23.501 V18.11.0](https://www.etsi.org/deliver/etsi_ts/123500_123599/123501/18.11.00_60/ts_123501v181100p.pdf) |
| 云端用公网应用负载均衡器（ALB） | DNS 指向负载均衡器的入口，浏览器与 ALB 建立连接。若在 ALB 终止 TLS，ALB 解出请求后通过另一条连接将请求发给私网后端，例如 `10.0.1.20:8080`。后端需要允许来自 ALB 的访问，健康检查也要能到达应用。[AWS 应用负载均衡器](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/application-load-balancers.html)、[ALB 目标组健康检查](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html) |
| 云端接入内容分发网络（CDN） | 浏览器连接到 CDN 边缘节点。命中缓存时，边缘节点直接返回响应。需要回源时，边缘节点再向云端入口发起请求。[Cloudflare CDN 说明](https://www.cloudflare.com/en-ca/learning/cdn/what-is-a-cdn/) |
| 私网云实例通过 NAT 网关下载更新 | 出站连接从实例发起。AWS 公有 NAT 网关会转发相应回包。要对外提供网站，还需要单独的入站入口，例如上面的 ALB。[AWS NAT 网关](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-nat-gateway.html) |

## 9. 按同一次访问定位断点

| 从哪里观察 | 要回答的问题 | 可以检查的证据 |
| --- | --- | --- |
| 家庭电脑 | 有地址和默认网关吗？域名返回了哪个地址？ | LAN 地址和路由、邻居表、DNS 应答、浏览器实际连接的 IP |
| 家用路由器 | 发出的包经过 WAN 吗？看到回复了吗？ | PPPoE 会话、WAN 地址、默认路由、NAT 映射或授权环境中的双侧抓包 |
| 运营商互联 | 目标地址属于哪个前缀？从哪里观测到路由？ | 固定时间和目标 IP，对照路径跟踪和公开 BGP 采集点。采集器的 AS 路径与家庭侧探测的转发节点来自不同观察位置。[RIPE NCC BGP State](https://stat-ui.stat.ripe.net/docs/data-api/api-endpoints/bgp-state)、[第 118 章 路径跟踪](../118-network-observability.md) |
| 云平台入口和实例 | TCP SYN 到了哪里？服务端有没有发 SYN-ACK？ | 公网地址关联、子网路由、网络 ACL、安全组、实例地址、本机防火墙和监听状态 |
| TLS 端点与应用 | 握手和请求分别完成到哪一步？ | 浏览器的证书或握手信息、负载均衡转发记录、服务端的 HTTP 状态和应用日志 |

例如，家用路由器的出口抓到了 SYN，云实例也收到了它并发出了 SYN-ACK，但电脑始终连接超时。此时已经有证据说明去程到过实例，接下来要追踪回包，先查云端出站规则与默认路由，再沿回程核对两处 NAT 的映射。到达实例、完成 TCP、通过 TLS 和收到 HTTP 响应是四个可分别确认的节点。

[全书目录](../../SUMMARY.md) · [第六篇](../README.md) · [现实网络资料索引](../../references/README.md#现实网络)
