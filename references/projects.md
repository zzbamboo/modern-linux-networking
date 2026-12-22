# 用户空间与嵌入式项目资料

按项目分别记录资料版本和验证范围，不由 Linux 内核版本推定工具或软件版本。Python Socket 资料于 2026-12-11 首次查阅，2026-12-14 补查第 11 章相关接口。

| 资料 | 文档版本 | 使用范围与验证状态 |
| --- | --- | --- |
| [Python Socket 官方文档](https://docs.python.org/3.9/library/socket.html) | 3.9 系列，查阅时页面标注 3.9.25 | 第 3 章 UDP 与[基础网络隔离实验](../labs/network-basics/README.md)的 TCP 示例接口参考，包括循环接收、半关闭和上下文管理。2026-12-17 补核 [`recvmsg()`](https://docs.python.org/3.9/library/socket.html#socket.socket.recvmsg) 的缓冲区和返回标志。Linux 环境的实际 Python 版本待记录 |
| [Python select](https://docs.python.org/3.9/library/select.html) 与 [socketpair](https://docs.python.org/3.9/library/socket.html#socket.socketpair) | 3.9.25 | 第 11 章本地流式 Socket 对和 epoll 注册、等待与关闭，未运行 |

## 第一篇的配置和观测工具

2026-12-14 按 iproute2 `v6.1.0` [发行包](https://cdn.kernel.org/pub/linux/utils/net/iproute2/iproute2-6.1.0.tar.xz)核对以下文件。复查归档 SHA-256 与[官方清单](https://cdn.kernel.org/pub/linux/utils/net/iproute2/sha256sums.asc)一致，`include/version.h` 标注 6.1.0。2026-12-17 为第 1 章补核 `ip` 的简要显示、地址与路由规则和邻居查询，以及 `ss` 的 TCP 监听查询。其他工具使用在线资料，运行版本待记录。

| 项目资料 | 使用范围 |
| --- | --- |
| iproute2 [`ip.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip.8?h=v6.1.0)、[`ip-link.8.in`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0)、[`ip-address.8.in`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-address.8.in?h=v6.1.0)、[`ip-neighbour.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-neighbour.8?h=v6.1.0)、[`ip-route.8.in`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0)、[`ip-rule.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-rule.8?h=v6.1.0) | 全局选项、链路与地址配置、邻居、策略和带入接口的查找 |
| iproute2 [`ip-netns.8.in`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-netns.8.in?h=v6.1.0)、[`ip-monitor.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-monitor.8?h=v6.1.0)、[`ss.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ss.8?h=v6.1.0) | 命名空间操作、事件订阅、Socket 状态和端口过滤 |
| iproute2 [`ip.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/ip.c?h=v6.1.0)、[`utils.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/lib/utils.c?h=v6.1.0)、[`ipaddress.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/ipaddress.c?h=v6.1.0)、[`iproute.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iproute.c?h=v6.1.0) | 选项与批处理、地址和路由请求的类型与标志 |
| iproute2 [`ipnetns.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/ipnetns.c?h=v6.1.0)、[`namespace.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/lib/namespace.c?h=v6.1.0)、[`iplink.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iplink.c?h=v6.1.0)、[`link_veth.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/link_veth.c?h=v6.1.0) | 命名空间绑定挂载、切换、Veth 端点的命名空间参数 |
| iproute2 [`iptuntap.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iptuntap.c?h=v6.1.0)、[`ipmonitor.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/ipmonitor.c?h=v6.1.0)、[`libnetlink.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/lib/libnetlink.c?h=v6.1.0) | TUN/TAP 持久标志、事件组选择、Netlink 请求与列举处理 |
| [tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html)、[pcap-filter(7)](https://man7.org/linux/man-pages/man7/pcap-filter.7.html)、[ethtool(8)](https://man7.org/linux/man-pages/man8/ethtool.8.html) | 抓包位置、显示与保存选项、抓包过滤表达式、设备统计和卸载信息 |
| [pcap_setdirection(3PCAP)](https://www.tcpdump.org/manpages/pcap_setdirection.3pcap.html)、[pcap_stats(3PCAP)](https://www.tcpdump.org/manpages/pcap_stats.3pcap.html)、[pcap-savefile(5)](https://man7.org/linux/man-pages/man5/pcap-savefile.5.html) | 2026-12-18 为第 13 章补核捕获方向、捕获丢失、原始长度和截取长度 |
| [Wireshark Ethernet](https://wiki.wireshark.org/Ethernet) | 第 2 章复核 Ethernet 物理帧、FCS 与捕获内容的区别 |
| Wireshark [显示过滤器](https://www.wireshark.org/docs/wsug_html_chunked/ChWorkBuildDisplayFilterSection.html)、[TCP](https://www.wireshark.org/docs/dfref/t/tcp.html) 和 [IPv4](https://www.wireshark.org/docs/dfref/i/ip.html) 字段、[校验和说明](https://www.wireshark.org/docs/wsug_html_chunked/ChAdvChecksums.html) | 第 13 章双向及单向过滤、发送校验和卸载 |
| iputils [ping(8)](https://man7.org/linux/man-pages/man8/ping.8.html)、procps [sysctl(8)](https://man7.org/linux/man-pages/man8/sysctl.8.html) | iputils 页面标注 20250605。Echo 请求次数、超时与 TTL，实验节点 IPv4 转发参数读写 |

## 第 15—23 章二层配置与实验工具

2026-12-14 复核上列 iproute2 `v6.1.0` 发行包的 SHA-256 与留存清单一致，按该版本核对下列参数和显示逻辑。工具未在实验机运行。

2026-12-18 重核所引文件与发行包，复查 `bridge vlan add` 的端口标志、组播查询配置、FDB 类型和筛选语义与 Bonding 的模式和状态观察命令。合成抓包和脚本离线检查记录见[版本基线](../docs/version-baseline.md)。

| 资料 | 使用范围 |
| --- | --- |
| [bridge(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/bridge.8?h=v6.1.0)、[ip-link(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0)、[ip-maddress(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-maddress.8?h=v6.1.0) | 设备关系、端口属性、FDB/MDB、VLAN 成员、协议组与链路层组地址的区别 |
| [`bridge.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/bridge/bridge.c?h=v6.1.0)、[`link.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/bridge/link.c?h=v6.1.0)、[`monitor.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/bridge/monitor.c?h=v6.1.0) | 可用子命令、命名空间切换、端口状态和事件监控。该版本的命令表未提供 `bridge mst` |
| [`fdb.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/bridge/fdb.c?h=v6.1.0)、[`mdb.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/bridge/mdb.c?h=v6.1.0)、[`vlan.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/bridge/vlan.c?h=v6.1.0) | FDB 操作主体和默认类型、时间字段显示、VID 筛选及端口标志 |
| [`iplink_bridge.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iplink_bridge.c?h=v6.1.0)、[`iplink_vlan.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iplink_vlan.c?h=v6.1.0)、[`iplink_bond.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iplink_bond.c?h=v6.1.0) | 桥过滤与侦听、标签协议、绑定模式和监测选项 |
| [Python 3.9 Socket](https://docs.python.org/3.9/library/socket.html)、[tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html)、[ping(8)](https://man7.org/linux/man-pages/man8/ping.8.html) | [二层实验](../labs/vlan-aware-bridge/README.md)的 IPv4 组播请求、抓包参数与 Echo 对照。Python 文档标注 3.9.25，系统接口另见[内核资料](kernel.md) |

命名空间、Veth 和定点清除邻居项沿用第一篇资料中的 `ip-netns(8)`、`link_veth.c` 和 `ip-neighbour(8)`。

## 第 24—28、32—36 章双栈与多路径工具

2026-12-14 复核 iproute2 `v6.1.0` 发布包的 SHA-256 与留存清单一致。沿用前述命名空间、Veth、抓包、sysctl 和 Python 加组资料。2026-12-21 复核 VRF 套接字关联、组播缓存字段、查询与抓包参数。下面的版本用于查阅，未运行 Linux 命令。

| 资料 | 使用范围 |
| --- | --- |
| [ip-address(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-address.8.in?h=v6.1.0)、[ip-neighbour(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-neighbour.8?h=v6.1.0)、[ip-monitor(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-monitor.8?h=v6.1.0) | IPv6 地址状态、有效与首选寿命、动态邻居状态、按目标和设备清除、事件监听 |
| [ip-route(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0)、[`ip/iproute.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iproute.c?h=v6.1.0) | 路由内多个下一跳与权重，查询中的入接口、源地址、VRF、协议与端口 |
| [ip-link(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0)、[`ip/iplink_vrf.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iplink_vrf.c?h=v6.1.0) | VRF 设备创建与表号属性、成员接口关系、MTU 设置 |
| [ip-vrf(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-vrf.8?h=v6.1.0)、[`ip/ipvrf.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/ipvrf.c?h=v6.1.0) | `ip vrf exec` 使用 cgroup v2 关联后续创建的 IP 套接字 |
| [ip-maddress(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-maddress.8?h=v6.1.0)、[ip-mroute(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-mroute.8?h=v6.1.0)、[`ip/ipmroute.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/ipmroute.c?h=v6.1.0) | 链路层组地址管理、双栈组播路由缓存列举，以及 `-s` 显示的缓存计数 |
| iputils [ping(8)](https://man7.org/linux/man-pages/man8/ping.8.html)，在线手册标注 20250605，Tag `20250605` 的 [ping6_common.c](https://raw.githubusercontent.com/iputils/iputils/20250605/ping/ping6_common.c) | 双栈探测的地址族、跳数、Echo 数据长度与 `-M do` 的路径 MTU 检查。源码核对 `IPV6_UNICAST_HOPS` 和 `IPV6_MTU_DISCOVER` 的设置，实验安装版本待记录 |

## 第 29—31 章路由工具

2026-12-14 核对以下发行包的 SHA-256、版本字段及列出的源码或手册。版本固定用于阅读，实验机上的实际版本待记录。

2026-12-15 为[第 29 章](../part03-layer3/29-linux-routing-model-and-fib.md)复核 iproute2 `v6.1.0` 的 [`ip/ipaddress.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/ipaddress.c?h=v6.1.0#n1422) 对 `noprefixroute` 的处理、[`ip/iproute.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iproute.c?h=v6.1.0#n1993) 中的 `iif` 与 `fibmatch` 请求和[路由字段显示](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iproute.c?h=v6.1.0#n801)。[`lib/libnetlink.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/lib/libnetlink.c?h=v6.1.0#n996) 使用系统错误描述，实验机的具体措辞待验证。

| 项目与版本 | 核对范围 |
| --- | --- |
| iproute2 `v6.1.0`，[发行包](https://cdn.kernel.org/pub/linux/utils/net/iproute2/iproute2-6.1.0.tar.xz)与[校验清单](https://cdn.kernel.org/pub/linux/utils/net/iproute2/sha256sums.asc) | `include/version.h`、[`ip/iproute.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iproute.c?h=v6.1.0) 的路由度量与查找请求、[`ip/iprule.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iprule.c?h=v6.1.0) 的规则优先级、标记、掩码及前缀长度抑制 |
| iproute2 `v6.1.0` 手册 | [ip-route(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0)、[ip-rule(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-rule.8?h=v6.1.0)、[ip-address(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-address.8.in?h=v6.1.0) 的命令语义 |
| nftables `v1.0.6`，[发行包](https://www.netfilter.org/projects/nftables/files/nftables-1.0.6.tar.xz)与[校验值](https://www.netfilter.org/projects/nftables/files/nftables-1.0.6.tar.xz.sha256sum) | `configure.ac`、[`doc/primary-expression.txt`](https://git.netfilter.org/nftables/tree/doc/primary-expression.txt?h=v1.0.6) 的包标记、[`doc/payload-expression.txt`](https://git.netfilter.org/nftables/tree/doc/payload-expression.txt?h=v1.0.6) 的连接标记及[`doc/statements.txt`](https://git.netfilter.org/nftables/tree/doc/statements.txt?h=v1.0.6) 的赋值方向 |

## 第 37—51 章路由器工具与服务

2026-12-15 核对 iproute2 `v6.1.0` 和 nftables `v1.0.6` 本地发布包。2026-12-21 复核规则语句、源地址与标记选路、探测标识、DNS 传输选项和 FRR 的内核安装及 VRRP 接口要求。其他服务按下列手册查阅，Linux 环境安装版本、配置与实际输出均待记录。

| 版本与资料 | 使用范围 |
| --- | --- |
| iproute2 `v6.1.0` 的 [ip-route](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0)、[ip-rule](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-rule.8?h=v6.1.0)、[ip-link](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0) | 查路条件、策略表、MTU 和设备状态。命名空间、`ss`、`ping`、[sysctl](https://man7.org/linux/man-pages/man8/sysctl.8.html) 与 [tcpdump](https://man7.org/linux/man-pages/man8/tcpdump.8.html) 沿用前三篇资料 |
| nftables `v1.0.6` 的[命令、集合和流表](https://git.netfilter.org/nftables/tree/doc/nft.txt?h=v1.0.6)、[语句](https://git.netfilter.org/nftables/tree/doc/statements.txt?h=v1.0.6)、[元数据](https://git.netfilter.org/nftables/tree/doc/primary-expression.txt?h=v1.0.6)、[报文与连接表达式](https://git.netfilter.org/nftables/tree/doc/payload-expression.txt?h=v1.0.6)、[数据类型](https://git.netfilter.org/nftables/tree/doc/data-types.txt?h=v1.0.6) | 核对链优先级、状态与标记、地址转换、建流和 ICMPv6 类型。示例尚未由 Linux 上的 `nft -c` 检查 |
| [conntrack 1.4.7 手册](https://manpages.debian.org/bookworm/conntrack/conntrack.8.en.html)及[项目在线手册](https://www.netfilter.org/projects/conntrack-tools/conntrack-manpage.html) | 查询 UDP、TCP 跟踪记录。卸载标志的显示需结合实际工具与内核确认 |
| [dnsmasq 2.90](https://manpages.debian.org/bookworm/dnsmasq-base/dnsmasq.8.en.html)、[项目在线手册](https://thekelleys.org.uk/dnsmasq/docs/dnsmasq-man.html)与 [BIND 9.18.32](https://bind9.readthedocs.io/en/v9.18.32/manpages.html) | 本地记录与 TTL、绑定和上游选择、查询日志，`dig` 的服务器、源端口、类型及 `+tcp`、`+notcp +ignore` |
| [pppd 2.4.9 手册](https://manpages.debian.org/bookworm/ppp/pppd.8.en.html) | PPPoE 插件、底层接口及网络控制协议。未进行接入协商 |
| [FRR 10.2 发布说明](https://github.com/FRRouting/frr/releases/tag/frr-10.2)及 `stable-10.2` 的 [Zebra](https://docs.frrouting.org/en/stable-10.2/zebra.html)、[OSPFv2](https://docs.frrouting.org/en/stable-10.2/ospfd.html)、[BGP](https://docs.frrouting.org/en/stable-10.2/bgp.html)、[Filtering](https://docs.frrouting.org/en/stable-10.2/filter.html)、[Route Maps](https://docs.frrouting.org/en/stable-10.2/routemap.html) 与 [VRRP](https://docs.frrouting.org/en/stable-10.2/vrrp.html) | 路由管理、邻居与前缀检查、eBGP 策略、macvlan 与实现限制。发行 Tag `frr-10.2` 用于标识系列，未作 FRR 源码分析 |
| [iperf3 调用说明](https://software.es.net/iperf/invoking.html)，查阅页面标注 3.22.1 | 受控 TCP 客户端和服务端、绑定地址与目标速率。仅用于流表路径对照 |
| [Python 3.9 ipaddress](https://docs.python.org/3.9/library/ipaddress.html)，页面标注 3.9.25 | 第 43、49 章的两段离线计算在 macOS 的 Python 3.9.6 上通过 |

## 第 52—74 章源码阅读与观测工具

2026-12-15 复核 iproute2 `v6.1.0` 发布包摘要。2026-12-21 复核引用归档及新的固定 Echo 标识符、规则创建和队列删除示例。conntrack、DNS、iperf3 与抓包工具沿用相关实验的版本和资料。实际 Linux 工具版本待记录。

| 项目资料 | 使用范围 |
| --- | --- |
| iproute2 [`ip/iplink.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iplink.c?h=v6.1.0)、[`man/man8/ip-link.8.in`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0)、[`man/man8/ss.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ss.8?h=v6.1.0) | 第 54、58、69 章的接口别名，链路创建、修改的消息类型与选项，以及 TCP 内部信息 |
| iproute2 [`tc/tc_qdisc.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/tc/tc_qdisc.c?h=v6.1.0)、[`tc/q_fifo.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/tc/q_fifo.c?h=v6.1.0)、[`man/man8/tc.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc.8?h=v6.1.0)、[`man/man8/tc-bfifo.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-bfifo.8?h=v6.1.0) | 第 73 章的根规则添加、按句柄删除、统计显示和 FIFO 容量单位 |
| Python 3.9.25 [socket](https://docs.python.org/3.9/library/socket.html) 与 [contextlib.ExitStack](https://docs.python.org/3.9/library/contextlib.html#contextlib.ExitStack) | 第 70 章的 UDP 组播回送、成员过滤对照和多个套接字的清理。已检查语法并模拟接收分支，Linux 回送未验证 |
| nftables `v1.0.6` [语法定义](https://git.netfilter.org/nftables/tree/src/parser_bison.y?h=v1.0.6#n1216)、[独占创建提交](https://git.netfilter.org/nftables/tree/src/rule.c?h=v1.0.6#n1616) | 第 71 章用单条 `create table` 携带两条基础链的定义，重名时按独占创建处理 |
| iputils `20250605` [ping(8)](https://man7.org/linux/man-pages/man8/ping.8.html)与[同版帮助文本](https://raw.githubusercontent.com/iputils/iputils/20250605/ping/ping_common.c) | 第 71、74 章的 `-e` 固定 Echo 标识符、`-t` 指定 TTL 和退出状态 |

## 第 75—120 章代理、互联和数据平面项目

2026-12-15 初查，2026-12-21 复核 iproute2 `v6.1.0`、nftables `v1.0.6` 发布包摘要和本篇引用的手册，重点检查 flower 的 ICMP 类型、nftables 规则接管及表创建、策略选表和 netem。另查 CNI `spec-v1.1.0` 的逆序删除、OpenVPN 2.6 系列路由职责与 iperf3 在线选项。代理与组网项目按下表所列版本讨论，未在本地部署这些服务。

| 章节与核对范围 | 项目与版本 |
| --- | --- |
| 第 75 章 TC 挂点、分类与动作 | [`tc.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc.8?h=v6.1.0)、[`tc-flower.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-flower.8?h=v6.1.0)、[`tc-actions.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-actions.8?h=v6.1.0)、[`tc-mirred.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-mirred.8?h=v6.1.0)、[`tc-police.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-police.8?h=v6.1.0) |
| 第 76—77 章整形、流隔离与链路开销 | [`tc-tbf.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-tbf.8?h=v6.1.0)、[`tc-htb.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-htb.8?h=v6.1.0)、[`tc-fq.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-fq.8?h=v6.1.0)、[`tc-fq_codel.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-fq_codel.8?h=v6.1.0)、[`tc-cake.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-cake.8?h=v6.1.0) |
| 第 78—81 章路由、隧道设备、会话与转发表 | [`ip-route.8.in`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0)、[`ip-tunnel.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-tunnel.8?h=v6.1.0)、[`ip-fou.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-fou.8?h=v6.1.0)、[`ip-link.8.in`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0)、[`ip-l2tp.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-l2tp.8?h=v6.1.0)、[`bridge.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/bridge.8?h=v6.1.0) |
| 第 83 章 SOCKS 历史规范 | [SOCKS4 协议草案存档](https://www.openssh.com/txt/socks4.protocol)、[SOCKS4a 扩展存档](https://www.openssh.com/txt/socks4a.protocol) |
| 第 84 章请求编码与外层保护 | [Shadowsocks SIP022](https://shadowsocks.org/doc/sip022.html)、[shadowsocks-rust v1.21.2](https://github.com/shadowsocks/shadowsocks-rust/blob/v1.21.2/README.md)、[Trojan v1.16.0 协议](https://github.com/trojan-gfw/trojan/blob/v1.16.0/docs/protocol.md)、[Xray-core v1.8.24 的 VMess 客户端](https://github.com/XTLS/Xray-core/blob/v1.8.24/proxy/vmess/encoding/client.go)、[Xray-core v1.8.24 的 VLESS 编码](https://github.com/XTLS/Xray-core/blob/v1.8.24/proxy/vless/encoding/encoding.go) |
| 第 86—88、93 章接管规则、套接字与选表 | [nftables v1.0.6 语句手册](https://git.netfilter.org/nftables/tree/doc/statements.txt?h=v1.0.6)、[Python 3.9 socket](https://docs.python.org/3.9/library/socket.html)、[`ip-rule.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-rule.8?h=v6.1.0)、[`ss.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ss.8?h=v6.1.0)、[HAProxy v3.0.0 配置手册](https://github.com/haproxy/haproxy/blob/v3.0.0/doc/configuration.txt) |
| 第 89—91 章 TUN 协议栈、合成地址、域名恢复与规则 | [tun2socks v2.5.2](https://github.com/xjasonlyu/tun2socks/blob/v2.5.2/README.md)、[sing-box v1.10.7 的 TUN 入站](https://github.com/SagerNet/sing-box/blob/v1.10.7/docs/configuration/inbound/tun.md)、[sing-box v1.10.7 的 FakeIP](https://github.com/SagerNet/sing-box/blob/v1.10.7/docs/configuration/dns/fakeip.md)、[Mihomo v1.18.10 的流量处理](https://github.com/MetaCubeX/mihomo/blob/v1.18.10/tunnel/tunnel.go)、[BIND 9.18.32 工具手册](https://bind9.readthedocs.io/en/v9.18.32/manpages.html)、[sing-box v1.10.7 路由规则](https://github.com/SagerNet/sing-box/blob/v1.10.7/docs/configuration/route/rule.md) |
| 第 82、92 章 HTTP、SOCKS、透明接入与分派器。HAProxy 见第 86—88、93 章一行 | [NGINX release-1.26.2 HTTP 上游模块](https://github.com/nginx/nginx/blob/release-1.26.2/src/http/modules/ngx_http_proxy_module.c)、[Squid SQUID_6_10 配置说明](https://github.com/squid-cache/squid/blob/SQUID_6_10/src/cf.data.pre)、[Dante 1.4.4 发布包索引](https://www.inet.no/dante/download.html)、[Dante 1.4.x 服务端手册](https://www.inet.no/dante/doc/1.4.x/sockd.conf.5.html)、[redsocks release-0.5](https://github.com/darkk/redsocks/blob/release-0.5/README)、[Xray-core v1.8.24 分派器](https://github.com/XTLS/Xray-core/blob/v1.8.24/app/dispatcher/default.go) |
| 第 95 章 IKE 管理与 XFRM 接口 | [strongSwan 5.9.14 的 charon](https://github.com/strongswan/strongswan/blob/5.9.14/src/charon/charon.c)、[strongSwan 5.9.14 的 swanctl](https://github.com/strongswan/strongswan/blob/5.9.14/src/swanctl/swanctl.8.in)、[strongSwan 5.9.14 的内核 XFRM 接口](https://github.com/strongswan/strongswan/blob/5.9.14/src/libcharon/plugins/kernel_netlink/kernel_netlink_ipsec.c)、[`ip-xfrm.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-xfrm.8?h=v6.1.0) |
| 第 96 章控制通道、数据保护与可选卸载 | [OpenVPN v2.6.12 的 TLS 选项](https://github.com/OpenVPN/openvpn/blob/v2.6.12/doc/man-sections/tls-options.rst)、[OpenVPN v2.6.12 数据通道](https://github.com/OpenVPN/openvpn/blob/v2.6.12/doc/man-sections/protocol-options.rst)、[OpenVPN v2.6.12 的 DCO 说明](https://github.com/OpenVPN/openvpn/blob/v2.6.12/README.dco.md)、[OpenVPN 2.6 手册](https://openvpn.net/community-docs/community-articles/openvpn-2-6-manual/) |
| 第 94、97、100 章密钥路由、工具和网关映射服务 | [WireGuard 协议](https://www.wireguard.com/protocol/)、[WireGuard 的 Cryptokey Routing](https://www.wireguard.com/)、[WireGuard 工具 v1.0.20210914 的 wg(8)](https://github.com/WireGuard/wireguard-tools/blob/v1.0.20210914/src/man/wg.8)、[UPnP IGD 2.0](https://openconnectivity.org/developer/specifications/upnp-resources/upnp/internet-gateway-device-igd-v-2-0/) |
| 第 101—102 章控制服务、候选路径、DERP 与子网路由 | [Headscale v0.25.1 项目说明](https://github.com/juanfont/headscale/blob/v0.25.1/README.md)、[Tailscale v1.78.1 的路径管理](https://github.com/tailscale/tailscale/blob/v1.78.1/wgengine/magicsock/magicsock.go)、[Tailscale v1.78.1 的 ping](https://github.com/tailscale/tailscale/blob/v1.78.1/cmd/tailscale/cli/ping.go)、[Tailscale v1.78.1 路由偏好](https://github.com/tailscale/tailscale/blob/v1.78.1/ipn/prefs.go)、[Tailscale 连接类型](https://tailscale.com/docs/reference/connection-types)、[Tailscale 子网路由](https://tailscale.com/docs/features/subnet-routers)、[Tailscale v1.78.1 的 DERP 连接管理](https://github.com/tailscale/tailscale/blob/v1.78.1/wgengine/magicsock/derp.go) |
| 第 103 章虚拟以太网、证书、发现、信令和多路径 | [ZeroTier One 1.14.2](https://github.com/zerotier/ZeroTierOne/blob/1.14.2/README.md)、[ZeroTier 协议说明](https://docs.zerotier.com/protocol/)、[Nebula v1.9.5](https://github.com/slackhq/nebula/blob/v1.9.5/README.md)、[Nebula v1.9.5 示例说明](https://github.com/slackhq/nebula/blob/v1.9.5/examples/config.yml)、[NetBird v0.35.0](https://github.com/netbirdio/netbird/blob/v0.35.0/README.md)、[EasyTier v2.2.4](https://github.com/EasyTier/EasyTier/blob/v2.2.4/README.md) |
| 第 104 章远程转发和服务注册 | [OpenSSH Portable V_9_9_P2 的 ssh(1)](https://github.com/openssh/openssh-portable/blob/V_9_9_P2/ssh.1)、[OpenSSH Portable V_9_9_P2 的 sshd_config(5)](https://github.com/openssh/openssh-portable/blob/V_9_9_P2/sshd_config.5)、[frp v0.61.0](https://github.com/fatedier/frp/blob/v0.61.0/README.md)、[rathole v0.5.0](https://github.com/rapiz1/rathole/blob/v0.5.0/README.md) |
| 第 94、105 章 SD-WAN 服务模型与资源授权 | [MEF 70.1](https://www.mef.net/wp-content/uploads/MEF_70.1.pdf)、[NIST SP 800-207](https://www.nist.gov/publications/zero-trust-architecture) |
| 第 106—107 章离线地址检查与比例计算 | [Python 3.9 ipaddress](https://docs.python.org/3.9/library/ipaddress.html)、[Python 3.9 fractions](https://docs.python.org/3.9/library/fractions.html) |
| 第 110、112—114 章 TC、容器接入、OVS 与虚拟设备 | [`tc-bpf.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-bpf.8?h=v6.1.0)、[CNI 规范 spec-v1.1.0](https://github.com/containernetworking/cni/blob/spec-v1.1.0/SPEC.md)、[Kubernetes 集群网络模型](https://kubernetes.io/docs/concepts/cluster-administration/networking/)、[`ip-netns.8.in`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-netns.8.in?h=v6.1.0)、[`ip-neighbour.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-neighbour.8?h=v6.1.0)、[Open vSwitch v3.3.0 的内核数据路径](https://github.com/openvswitch/ovs/blob/v3.3.0/Documentation/topics/datapath.rst)、[Virtio 1.2 规范](https://docs.oasis-open.org/virtio/virtio/v1.2/virtio-v1.2.html)、[ethtool(8)](https://man7.org/linux/man-pages/man8/ethtool.8.html) |
| 第 117 章资源初始化、批量收发与图节点 | [DPDK v23.11 轮询驱动](https://github.com/DPDK/dpdk/blob/v23.11/doc/guides/prog_guide/poll_mode_drv.rst)、[VPP 24.02 软件架构](https://docs.fd.io/vpp/24.02/developer/corearchitecture/softwarearchitecture.html)、[DPDK v23.11 的以太网收发接口](https://github.com/DPDK/dpdk/blob/v23.11/lib/ethdev/rte_ethdev.h)、[DPDK v23.11 的 EAL](https://github.com/DPDK/dpdk/blob/v23.11/doc/guides/prog_guide/env_abstraction_layer.rst) |
| 第 118—120 章抓包、流量生成与损伤模型 | [tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html)、[iperf3 调用手册](https://software.es.net/iperf/invoking.html)（2026-12-21 查阅，页面标注 3.22.2）、[`tc-netem.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-netem.8?h=v6.1.0)、[ping(8)](https://man7.org/linux/man-pages/man8/ping.8.html) |

## 第 121—137 章无线、路由器管理与样机观测

2026-12-22 复核第七篇所引的 iproute2 `v6.1.0` 手册及无线和性能工具在线资料。实验设备上的工具版本待记录。

| 核对范围 | 一手资料 |
| --- | --- |
| 第 124—129、136 章接口、桥、队列及设备统计 | [`ip-link.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0)、[`ip-monitor.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-monitor.8?h=v6.1.0)、[`bridge.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/bridge.8?h=v6.1.0)、[`tc.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc.8?h=v6.1.0)、[ethtool(8)](https://man7.org/linux/man-pages/man8/ethtool.8.html) |
| 第 128 章 Devlink 设备、端口、资源和健康报告 | [`devlink-dev.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/devlink-dev.8?h=v6.1.0)、[`devlink-port.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/devlink-port.8?h=v6.1.0)、[`devlink-resource.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/devlink-resource.8?h=v6.1.0)、[`devlink-health.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/devlink-health.8?h=v6.1.0) |
| 第 130、131 章无线角色、设备查询和控制接口 | [Linux Wireless 的 iw 使用说明](https://wireless.docs.kernel.org/en/latest/en/users/documentation/iw.html)、[hostapd 项目说明](https://w1.fi/hostapd/)、[wpa_supplicant 项目说明](https://w1.fi/wpa_supplicant/)、[2.5 控制接口文档](https://w1.fi/wpa_supplicant/devel/ctrl_iface_page.html) |
| 第 135 章设备能力、接口限制、数据保护和更新授权 | [NISTIR 8259A 设备网络安全能力基线](https://csrc.nist.gov/pubs/ir/8259/a/final) |
| 第 121、137 章及样机实验，iperf3 3.22.2 文档和 iputils 在线手册 | [iperf3 调用手册](https://software.es.net/iperf/invoking.html)、[ping(8)](https://man7.org/linux/man-pages/man8/ping.8.html) |

## 网站维护资料

- [VitePress 部署指南](https://vitepress.dev/guide/deploy)与[路由和重写](https://vitepress.dev/guide/routing)：用于网站根路径、静态构建及 README 首页映射；项目固定 VitePress 2.0.0-alpha.21。
- [VitePress `v2.0.0-alpha.21` 项目元数据](https://github.com/vuejs/vitepress/blob/v2.0.0-alpha.21/package.json)：核对使用的版本。
- [VitePress Markdown 扩展](https://vitepress.dev/guide/markdown#advanced-configuration)、[默认主题扩展](https://vitepress.dev/guide/extending-default-theme)与 [SSR 兼容说明](https://vitepress.dev/guide/ssr-compat)：2026-12-14 查阅，用于 Mermaid 围栏转换、全局组件注册和浏览器挂载后动态加载。
- [Mermaid API 用法](https://mermaid.js.org/config/usage.html#api-usage)：2026-12-14 查阅，页面标注 12.4.1；项目固定 Mermaid 12.4.1，使用 `initialize` 和 `render` 生成 SVG。
- [GitHub Pages 自定义工作流](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)：用于部署权限、产物上传及发布步骤；远程部署结果以实际运行记录为准。
- [GitHub Pages 自定义域名管理](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site)与[多仓库域名规则](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/about-custom-domains-and-github-pages#using-a-custom-domain-across-multiple-repositories)：2026-12-14 查阅，用于 `net.zhumouren.cn` 的仓库绑定、CNAME 解析和 HTTPS 设置；线上访问确认见[网站部署说明](../docs/site-deployment.md#当前线上状态)。

[参考资料入口](README.md) · [版本基线](../docs/version-baseline.md)
