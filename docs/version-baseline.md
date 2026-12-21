# 技术版本基线

## 基线与当前核对范围

全书最终内核分析基线固定为 **Linux 6.1.194**，属于 Linux 6.1.y 稳定分支。后续源码索引和分析统一使用稳定树 Tag `v6.1.194`。

| 对象 | 当前记录 | 状态与适用范围 |
| --- | --- | --- |
| 书稿 | V0.3 完善技术原理 | 2026-12-15 完成 V0.2 七篇 142 章初稿，进入逐章扩写阶段。章首状态、源码核对范围与实验结果分别记录 |
| Linux 内核版本 | **6.1.194** | 2026-12-11 按用户要求固定为全书最终基线 |
| 源码仓库 | `https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git` | Linux 稳定树，6.1.y 系列 |
| Git Tag | `v6.1.194` | 固定补丁版本，不跟随稳定分支 HEAD |
| 发布 Commit | `4560fa720c48d7341a248bbd0d722db71ba6b421` | 已按官方 `ChangeLog-6.1.194` 首个提交核对 |
| 第 1—6 章源码索引 | 稳定树 Tag `v6.1.194` | 2026-12-15 核对网络目录、协议首部与分派、TCP 收发、直连拓扑和链路状态。2026-12-17 为第 1—3 章补核路由 Netlink、IPv4 入站选路、首部偏移与出站邻居、TCP/UDP 端点匹配和 UDP 截断。具体范围见[内核资料](../references/kernel.md) |
| 第 7—14 章源码索引 | 稳定树 Tag `v6.1.194` | 2026-12-14 按发布包核对 IPv4 配址、命名空间、虚拟设备、Socket 与 epoll、Netlink、包套接字及普通 IPv4 本地收发和转发。具体入口见[内核资料](../references/kernel.md) |
| 第 4—14 章原理扩写复核 | Linux `v6.1.194`、iproute2 `v6.1.0` | 2026-12-18 对照发布归档和[内核资料](../references/kernel.md)，复核 RACK/TLP、抓包能力配置、链路状态与队列、地址匹配与寿命、Socket 和虚拟设备归属、epoll、Netlink 与 IPv4 分流。工具范围见[项目资料](../references/projects.md) |
| 第 15—23 章原理及源码核对 | 稳定树 Tag `v6.1.194` | 2026-12-14 建立源码索引，2026-12-18 按发布包复核网桥本地收发、FDB、VLAN 入口与出口、经典 STP 及 MST 实例状态、组播复制与 Bonding，范围见[内核资料](../references/kernel.md) |
| 第 24—28、32—36 章源码索引 | 稳定树 Tag `v6.1.194` | 2026-12-14 按发布包核对双栈收发、邻居、差错、分片与 MSS、IPv4 多路径、VRF、RA 接收与地址选择、组播成员及转发入口。见[内核资料](../references/kernel.md) |
| 第 29—31 章源码索引 | 稳定树 Tag `v6.1.194` | 2026-12-14 核对 IPv4 地址路由、查表、网关校验、策略规则与标记。2026-12-15 为第 29 章复核配址与替换、共享前缀树、收发方向和查询应答，见[内核资料](../references/kernel.md) |
| 第 24—36 章原理扩写复核 | Linux `v6.1.194`、iproute2 `v6.1.0`、nftables `v1.0.6`，Linux man-pages 6.20 | 2026-12-21 对照发布归档、[协议资料](../references/rfcs.md)和[工具资料](../references/projects.md)，核对双栈首部与邻居、差错队列、分片和路径 MTU、FIB 与标记、ECMP、VRF、RA 和组播。引用的内核、iproute2、nftables 文件分别核对 49、17、3 个，范围含直接复用的实验，详见[内核资料](../references/kernel.md) |
| 第 37—51 章相关内核入口 | 稳定树 Tag `v6.1.194` | 2026-12-15 按发布包核对双栈转发、源校验、Netfilter、规则遍历、连接标记、NAT、PPP 通道、RA 接收与软件流表。详见[核对范围](../references/kernel.md) |
| 第 37—51 章原理扩写复核 | Linux `v6.1.194`、iproute2 `v6.1.0`、nftables `v1.0.6` | 2026-12-21 复核三份归档摘要。对第四篇及直接复用实验、资料索引中的固定版本链接核对内核 36 个文件、iproute2 4 个文件、nftables 5 个文件。重点复核入站源校验、连接确认与超时、NAT 反向改写、软件流表双向建流及回退。见[内核资料](../references/kernel.md)和[工具资料](../references/projects.md) |
| 第 52—74 章原理扩写复核 | 稳定树 Tag `v6.1.194`，Linux 6.1 系列文档辅助 | 2026-12-15 建立索引，2026-12-21 再核对发布包、第五篇及复用实验中所引内核文件的归档内容和行号。复核设备与数据对象、`igb` 所有权和 NAPI、双栈收发、路由结果、组播过滤、Netfilter 与调度。见[内核资料](../references/kernel.md) |
| 第五篇工具与示例 | iproute2 `v6.1.0`、nftables `v1.0.6`、iputils `20250605`、Python 3.9.25 文档 | 2026-12-21 复核两份工具归档及所引文件，并复核接口别名、链路消息、`ss`、`tc` FIFO 及按句柄删除、nft 独占建表和 Echo 标识符。实际 Linux 安装版本待记录。见[项目资料](../references/projects.md) |
| 内核官方文档 | `docs.kernel.org/6.1/` | 6.1 系列辅助资料，不等同于 6.1.194 的逐项实现依据 |
| Linux man-pages | 第 1—6 章原记录为 6.19，第 3、7—14、29 章补查的页面标注 6.20 | 用于用户空间接口语义，版本独立于内核。各次查阅范围见[系统接口资料](../references/kernel.md) |
| 第 1—3 章工具资料 | iproute2 `v6.1.0`，Python Socket 3.9.25 文档，tcpdump、Wireshark 在线资料 | 2026-12-17 核对接口、路由规则、邻居与监听查询，以及 UDP `recvmsg()` 截断标志。实际安装版本待记录。见[项目资料](../references/projects.md) |
| 第 4—6 章工具资料 | iproute2、ethtool 在线手册 | ip-link、ip-address、ip-netns、ss 与 ethtool 的实际安装版本待记录 |
| 第 7—14 章工具资料 | iproute2 `v6.1.0`，iputils 在线手册标注 20250605 | 2026-12-14 核对 iproute2 发行包、命令手册和源码，另查 tcpdump、libpcap、Wireshark、ethtool 与 sysctl 在线资料。实验安装版本待记录 |
| 第 15—23 章协议与工具资料 | IEEE 802.1Q-2022、802.1AX-2020 项目说明，iproute2 `v6.1.0`，Linux man-pages 6.20 | 2026-12-14 初查，2026-12-18 补核[协议资料](../references/rfcs.md)及[工具手册和源码](../references/projects.md)。Python Socket 沿用 3.9 系列文档，实际安装版本待记录 |
| 第 24—28、32—36 章协议与工具资料 | iproute2 `v6.1.0`、iputils `20250605` 的手册与 IPv6 探测源码 | 2026-12-14 查阅[协议资料](../references/rfcs.md)并核对[项目资料](../references/projects.md)。tcpdump、sysctl 沿用在线资料，实际工具版本待记录 |
| 第 29—31 章工具资料 | iproute2 `v6.1.0`、nftables `v1.0.6` | 2026-12-14 按[发行包源码与手册](../references/projects.md)核对参数和标记语义。2026-12-15 为第 29 章复核 iproute2 配址标志、`get` 与 `fibmatch` 和字段显示。未编译或运行工具 |
| tcpdump 与 iputils | 在线手册；实验安装版本待记录 | 第 2、3 章抓包及 Echo 观察参考，尚未运行 |
| Python Socket 与 select 文档 | 3.9 系列在线文档，查阅时页面标注 3.9.25 | 第 3 章 UDP、基础网络隔离实验的 TCP 示例、第 11 章 `socketpair()` 与 `epoll`、第 21 章 IPv4 组播加入。Linux 实验中的 Python 版本待记录 |
| 第四篇转发与观测工具 | iproute2 `v6.1.0`、nftables `v1.0.6`、conntrack 1.4.7、iperf3 3.22.1 文档 | 2026-12-15 核对本地发行包和[工具资料](../references/projects.md)。iputils、sysctl 和 tcpdump 沿用在线手册，Linux 实际版本待记录 |
| 第四篇服务与路由 | dnsmasq 2.90、BIND 9.18.32、pppd 2.4.9、FRR 10.2 系列手册 | 2026-12-15 按[项目资料](../references/projects.md)核对选项和职责。DHCPv6 采用 RFC 9915，VRRPv3 采用 RFC 9568，FRR 的 VRRP 文档仍引用 RFC 5798。见[协议资料](../references/rfcs.md) |
| 第 43、49 章地址计算 | Python 3.9.6，`ipaddress` 3.9 系列官方文档 | 2026-12-15 在 macOS 执行两段离线断言。2026-12-21 重跑子网边界和修订后的网络专用 /96 地址换算，断言通过。未验证网络协议交互 |
| 第六篇源码与网络工具 | Linux `v6.1.194`，iproute2 `v6.1.0`，nftables `v1.0.6` | 2026-12-15 初查，2026-12-21 按三份发布包复核第 75—120 章、三个专题实验与本篇参考索引，共比对内核 69 个文件、iproute2 23 个文件、nftables 1 个文件。bpftool、libbpf 取同版内核随树资料。第 119 章按当日 iperf3 3.22.2 在线手册复核，实际工具版本待记录。见[内核资料](../references/kernel.md)和[项目资料](../references/projects.md) |
| 第 82—93 章代理 | shadowsocks-rust `v1.21.2`、Trojan `v1.16.0`、Xray-core `v1.8.24`、tun2socks `v2.5.2`、sing-box `v1.10.7`、Mihomo `v1.18.10` | 2026-12-15 查阅所列版本的协议处理或项目文档。NGINX 1.26.2、HAProxy 3.0.0、Squid 6.10、Dante 1.4.4（手册为 1.4.x）、redsocks 0.5 用于入口和转发对照。见[项目资料](../references/projects.md) |
| 第 94—107 章 VPN 与互联 | strongSwan 5.9.14、OpenVPN 2.6.12、wireguard-tools `v1.0.20210914`、Tailscale `v1.78.1`、Headscale `v0.25.1` | 2026-12-15 核对项目说明、选定源码与[协议资料](../references/rfcs.md)。OpenVPN DCO 作为独立可选模块讨论。未在目标内核部署服务 |
| 第 103—105 章方案比较 | ZeroTier One 1.14.2、Nebula 1.9.5、NetBird 0.35.0、EasyTier 2.2.4、OpenSSH Portable `V_9_9_P2`、frp 0.61.0、rathole 0.5.0 | 2026-12-15 依据[项目资料](../references/projects.md)比较发现、授权、中继与服务入口。SD-WAN 参考 MEF 70.1，未验证互通或性能 |
| 第 112—117 章虚拟化与数据平面 | CNI 规范 `spec-v1.1.0`、Open vSwitch `v3.3.0`、Virtio 1.2、DPDK `v23.11`、VPP 24.02 | 2026-12-15 查阅[项目资料](../references/projects.md)。Kubernetes 仅参考在线网络模型，未固定集群版本。未验证设备驱动和卸载能力 |
| 第七篇内核与工具 | Linux `v6.1.194`，iproute2 `v6.1.0` | 2026-12-15 复核发布包摘要，逐一比对 47 个内核文件、8 份工具手册。核对 BPI-R64 的 MT7622、MT7531、MAC/PHY、DSA、交换和流表卸载、无线、看门狗及持久日志，见[源码索引](../references/kernel.md) |
| 第 123—125、139 章构建与启动 | U-Boot `v2024.10`、Buildroot 2026.11 在线手册、Yocto Project 5.0.5 | 2026-12-15 查阅[构建和启动资料](../references/projects.md)。版本各自独立，不代表实际样机的启动器或构建工具 |
| OpenWrt 构建与管理示例 | `v24.10.0`，`mediatek/mt7622` | 2026-12-15 按[`target/linux/mediatek/Makefile`](https://raw.githubusercontent.com/openwrt/openwrt/v24.10.0/target/linux/mediatek/Makefile)、[`include/kernel-6.6`](https://raw.githubusercontent.com/openwrt/openwrt/v24.10.0/include/kernel-6.6)与[MT7622 软件清单](https://downloads.openwrt.org/releases/24.10.0/targets/mediatek/mt7622/openwrt-24.10.0-mediatek-mt7622.manifest)核对 Linux 6.6.73。OpenWrt 附有发行版补丁，该目标不替代全书 Linux 6.1.194 源码基线。采用固定版本作阅读样本，未部署固件 |
| 第 126、127、135—138 章组件 | UCI `16ff0bad`、ubus `afa57cce`、netifd `ea01ed41`、procd `42d39376`、firewall4 `18fc0ead` | 2026-12-15 核对包配方与所选组件入口，见[项目资料](../references/projects.md)。目标清单含 nftables-json 1.1.1、iw 6.9 和 wpad-basic-mbedtls。hostap 上游提交前缀 `5ace39b0`，只核对打包与角色，未验证无线功能 |
| 第 138—142 章管理与验收 | RFC 8342、6241、9019、9124、NISTIR 8259A，iperf3 3.22.1 文档 | 2026-12-15 查阅[管理与测试规范](../references/rfcs.md)和[项目资料](../references/projects.md)。配置确认、双槽恢复及验收条件为设计示例 |
| 文档维护环境 | macOS（Darwin）；Python 3.9.6；Git 2.54.0 | 2026-12-11 读取，仅用于文档与本地检查 |
| 网站工具链 | VitePress 2.0.0-alpha.21；pnpm 12.29.0；本地 Node.js 26.15.0 | 沿用用户已有版本；依赖由 `pnpm-lock.yaml` 锁定，GitHub Actions 配置使用 Node.js 24；部署结果以实际工作流为准 |
| 网站发布 | GitHub Pages；[net.zhumouren.cn](https://net.zhumouren.cn/)；根路径 `/` | 2026-12-14 用户确认可通过 HTTPS 正常访问；维护步骤见[网站部署说明](site-deployment.md) |
| 网站图表渲染 | Mermaid 12.4.1、Vue 3.5.47 | 2026-12-14 接入浏览器端按需渲染，用户手动确认渲染正常。2026-12-15 验证 25 张章节图的双主题 SVG 生成，范围见[网站部署说明](site-deployment.md) |
| Linux 实验环境 | 未建立；目标内核为 6.1.194 | 发行版、架构、实际内核、工具及功能配置待运行时记录 |
| [基础网络隔离实验](../labs/network-basics/README.md) | `labs/network-basics/`，未验证 | 双命名空间拓扑、TCP 状态、Veth 链路观察、IPv4 地址变更及 Netlink 通知 |
| 第一篇章内实验 | 第 1—3、9—11 章，未验证 | 接口、地址与路由观察、Ethernet 封装、回环 UDP 截断对照，以及 Dummy 与回环、TUN/TAP 生命周期和 epoll 触发方式 |
| 第一篇离线核验 | macOS，Python 3.9.6，tcpdump 4.99.1（Apple 161），libpcap 1.10.1 | 2026-12-18 检查第 4—14 章与共用实验中的 Shell 和 Python 语法，复核 TCP 序号及窗口、流式消息定界，并用合成抓包检查截取长度和捕获过滤。Linux 网络实验未运行 |
| [IPv4 本地交付与单跳转发实验](../labs/ipv4-forwarding/README.md) | `labs/ipv4-forwarding/`，未验证 | 三个网络命名空间、两对 Veth，在中间节点比较本地应答和转发请求的双侧抓包 |
| [二层交换与 VLAN 隔离实验](../labs/vlan-aware-bridge/README.md) | `labs/vlan-aware-bridge/`，未验证 | 第 15—21、23 章。四个命名空间，两组 VLAN，比较 FDB 学习、未知单播泛洪、入口缺 PVID 和出口带标签的故障、组播成员及 STP 状态 |
| 第二篇章内实验 | 第 18、22 章，未验证 | 在共用拓扑检查 VLAN 接口叠加，另用独立命名空间观察 Bonding 主备切换。未验证 QinQ 端到端传输或 LACP 协商 |
| 第二篇离线核验 | macOS，Python 3.9.6，tcpdump 4.99.1（Apple 161），libpcap 1.10.1 | 2026-12-18 检查第二篇与共用实验的 Shell 和 Python 语法。离线核对帧长、标签偏移、组播 MAC 映射和合成抓包的 TTL、ICMP 字段。用模拟命令检查主备脚本的成员选择、超时及清理逻辑。Linux 网络实验未运行 |
| [IPv4 路由查找实验](../labs/routing-lookup/README.md) | `labs/routing-lookup/`，未验证 | 单命名空间、两个 Dummy 接口。步骤 A 对照普通配址、`noprefixroute` 与单播主机路由。后续比较表内选择、标记选表与回退，可选对照 ECMP 散列输入 |
| [双栈转发与故障定位实验](../labs/dual-stack-routing/README.md) | `labs/dual-stack-routing/`，未验证 | 复用 IPv4 单跳拓扑，比较邻居解析、双栈转发、跳数耗尽、IPv6 回程缺路与 1400 字节出口 MTU |
| 第三篇章内实验 | 第 33—35 章，未验证 | VRF 重叠前缀与查表回退、静态 IPv6 地址首选寿命、加组与组播路由缓存对照。未验证 RA 收发、SLAAC 或跨网段组播转发 |
| 第三篇离线核验 | macOS，Python 3.9.6，tcpdump 4.99.1（Apple 161），libpcap 1.10.1 | 2026-12-21 检查第三篇与共用实验的 Shell 和 Python 语法，复算前缀、邻居组播地址、标记、权重、RA 寿命及 MTU，用合成报文核对 TTL、IPv6 首部链、双栈 MTU 差错和 IPv4 分片字段，并模拟 VRF 脚本的正常、失败和清理分支。Linux 网络实验未运行 |
| [软件路由器与双栈访问控制实验](../labs/linux-router/README.md) | `labs/linux-router/`，未验证 | 复用双栈三节点，检查网关输入、转发、UDP 连接标记、DNS 缓存、IPv4 伪装和软件流表。2026-12-21 增加两种地址族的 UDP/TCP 正反向 DNS 对照与独立 Echo 标识。尚未在 Linux 执行 `nft -c` 或加载规则 |
| 第四篇其他网络观察 | 第 38、45—48 章，未验证 | 复用双栈和路由查找实验，对照回程、1492 字节 MTU 及选表回退。FRR、VRRP 观察以已有隔离拓扑为前提 |
| 第四篇离线核验 | macOS，Python 3.9.6，POSIX Shell | 2026-12-21 检查第四篇及复用实验的 48 段 Shell 语法和两段 Python 断言。复算 PPPoE MTU、DHCP 计时、DNS 缓存、标记掩码、路由前缀和 VRRP 收敛定时。用模拟命令验证规则检查、提交内容一致和错误退出。Linux 网络实验未运行 |
| 第五篇离线核验 | macOS，Python 3.9.6，POSIX Shell，tcpdump 4.99.1（Apple 161） | 2026-12-21 检查本篇和复用实验的 Shell、Python 语法，执行第 52、53、56、57、59、60 章的只读源码命令。复算线性区长度、描述符环、分段、邻居队列、首部偏移、MTU 与 TCP 序号，模拟组播样例的接收和清理分支。未构建内核、加载 nft 规则或运行 Linux 网络与硬件实验 |
| [内核收发跟踪与回归实验](../labs/kernel-tracing/README.md) | `labs/kernel-tracing/`，未验证 | 复用 IPv4 单跳拓扑，为本地应答、转发与 TTL 耗尽设置独立 Echo 标识符，记录跟踪时钟及采集完成状态。已模拟脚本分支并用合成抓包核对报文，尚无目标内核的跟踪日志或回归结果 |
| [分类、整形与故障注入](../labs/traffic-control/README.md) | `labs/traffic-control/`，未验证 | 第 75、76、119、120 章。入口分类限定 IPv4 Echo 请求，分别记录 TBF、netem 和恢复基线的负载窗口。无性能测量值 |
| [双端隧道](../labs/site-tunnel/README.md) | `labs/site-tunnel/`，未验证 | 第 78、79、97、107 章。IPIP 和 WireGuard 的内外层路由与允许前缀。已模拟检查探测退出状态，未验证实际隧道、站点转发或中继 |
| [透明接入对照](../labs/proxy-ingress/README.md) | `labs/proxy-ingress/`，未验证 | 第 86、87、93 章。固定应答器用于 IPv4 TCP。已模拟有效、空白、截断与未知应答。未在 Linux 加载规则、执行 `nft -c` 或验证套接字选项 |
| 第六篇离线核验 | macOS，Python 3.9.6，POSIX Shell，Linux `v6.1.194` 发布源码 | 2026-12-21 检查本篇及复用实验的 74 段 Shell、2 段 Python 与 3 个脚本，执行第 106、107 章断言及第 108、110 章只读源码查询。复算队列时间、DSCP/ECN、封装、标记与容量，模拟隧道辅助函数和代理应答。未执行 Linux 网络、Docker 容器、硬件或跨站点性能实验 |
| 第七篇章内核验 | macOS，Python 3.9.6，Linux `v6.1.194` 发布源码 | 2026-12-15 运行第 121、139、142 章的包率、容量和统计断言，以及第 128 章设备树检索。第 124 章比对软件源记录。其余 Shell 命令块只检查语法，未交叉编译或运行固件 |
| [嵌入式路由器样机验证](../labs/router-validation/README.md) | `labs/router-validation/`，未验证 | 端口与 VLAN、转发和授权、软件与硬件流表、代理及 VPN、上联恢复和持续运行。未执行硬件测试、凭据轮换或升级回退，未采集性能数据 |

主线 `v6.1`、稳定树 `v6.1.194` 与厂商定制内核分别记录；其他版本的代码仅作对照，并注明与最终基线的差异。固定版本不代表已经完成源码分析或实验验证。

版本身份已通过 [kernel.org 官方变更记录](https://cdn.kernel.org/pub/linux/kernel/v6.x/ChangeLog-6.1.194)和[维护者源码镜像中的 Makefile](https://raw.githubusercontent.com/gregkh/linux/v6.1.194/Makefile)交叉核对。2026-12-14 又按[官方 SHA-256 清单](https://cdn.kernel.org/pub/linux/kernel/v6.x/sha256sums.asc)校验了 [Linux 6.1.194 发布包](https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-6.1.194.tar.xz)，包内 `VERSION`、`PATCHLEVEL`、`SUBLEVEL` 分别为 6、1、194。仅作源码阅读，未构建或运行内核。

## V0.2 收尾核对范围

2026-12-15 核对三个本地发布包的 SHA-256，均与留存的校验清单一致。按章内、实验、附录和参考索引中的固定版本链接去重，逐字节比对本地文件与各自归档，并检查所引行号是否在文件范围内。

| 发布包 | 已比对文件数 | 涵盖内容 |
| --- | ---: | --- |
| Linux `v6.1.194` | 265 | 内核源码、构建文件与随树文档 |
| iproute2 `v6.1.0` | 58 | 命令实现与手册 |
| nftables `v1.0.6` | 5 | 随包文档 |

比对结果表明所查文件与发布包一致。各章的机制核对范围见[参考资料](../references/README.md)，运行结果以实际实验记录为准。

## 实验与源码记录规则

- 源码：仓库地址、主线/稳定分支/厂商分支、Tag 或 Commit，以及核对范围。
- 实验：发行版、CPU 架构、内核版本、工具版本、所需权限与内核功能、执行日期和验证状态。
- 性能：补充硬件、拓扑、负载、卸载与队列配置、测量口径和原始结果位置。
- 在线资料：记录可确认的文档版本及查阅日期；没有版本信息时明确未固定版本。

## 已使用资料

- [Linux 6.1 网络文档](https://docs.kernel.org/6.1/networking/index.html)
- [Linux 稳定树 `v6.1.194`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/?h=v6.1.194)
- [Linux 6.1.194 官方变更记录](https://cdn.kernel.org/pub/linux/kernel/v6.x/ChangeLog-6.1.194)
- [Linux 6.1.194 Makefile](https://raw.githubusercontent.com/gregkh/linux/v6.1.194/Makefile)
- [Socket 接口手册](https://man7.org/linux/man-pages/man7/socket.7.html)
- [网络命名空间手册](https://man7.org/linux/man-pages/man7/network_namespaces.7.html)

以上在线资料最初于 2026-12-11 查阅。后续核对日期与范围见[内核资料](../references/kernel.md)和[用户空间项目资料](../references/projects.md)。
