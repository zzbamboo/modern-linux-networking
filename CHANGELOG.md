# 书籍版本与修改记录

书稿版本与内核、工具、实验环境版本分别维护。现行目录的 V0.3 技术原理扩写已完成。阶段记录与 Git Tag、网站发布分别管理。

## V0.3 完善技术原理（已完成）

### 2026-12-22

- 第六篇将家庭接入、运营商互联和云网络合写为 [V0.3 现实网络专题](part06-advanced-networking/topics/home-to-cloud-service-path.md)，按一次 HTTPS 连接说明 DNS、两级 NAT、BGP 选路、云端公网映射和应用响应回程。专题纳入全书目录和网站侧栏。
- 精简[第七篇](part07-embedded-router/README.md)，移除原第 123—127 章的交叉编译、Bootloader、BSP、构建框架与 OpenWrt 专题。保留的 17 章连续编为第 121—137 章，全书七篇 137 章均已完成 V0.3。目录、章间导航、附录、实验和参考索引已同步。
- 补充硬件选型与负载预算、交换与驱动数据路径、无线并发、卸载和限速的协同，以及配置确认、固件恢复和验收取证。修订[样机实验](labs/router-validation/README.md)的广播对照、测试方向和恢复计时。
- 通过书稿检查、静态网站构建、发布包逐文件比对、Shell 语法和离线算例检查。样机业务、性能与升级恢复未实测，详见[版本基线](docs/version-baseline.md)。

### 2026-12-21

- 完成[第六篇](part06-advanced-networking/README.md)第 75—120 章 V0.3 原理扩写及逐章复核，补充队列与隧道转发、代理连接和接管条件、VPN 与跨站点状态、eBPF 与虚拟化数据路径、网络性能与故障定位。
- 修订 CAKE 重标、TPROXY 失败分支、子网回程和基准计数的说明。收紧[分类实验](labs/traffic-control/README.md)的 Echo 匹配，修正[双端隧道实验](labs/site-tunnel/README.md)的探测退出状态，并完善[透明接入实验](labs/proxy-ingress/README.md)的规则归属和应答验证。归档、书稿、网站构建、语法与离线检查通过。Linux 网络及性能实验未验证，详见[版本基线](docs/version-baseline.md)。
- 完成[第五篇](part05-kernel-networking/README.md)第 52—74 章 V0.3 原理扩写及逐章复核。补充设备与套接字生命周期、DMA 与 NAPI、收发与卸载、双栈路径、TCP/UDP、Netfilter 裁决及队列调度。
- 完善组播过滤和基础链顺序对照，为[内核收发跟踪实验](labs/kernel-tracing/README.md)增加独立 Echo 标识符和采集完成记录。源码归档、书稿、静态网站构建、示例语法及离线检查通过。Linux 网络和硬件实验未验证，详见[版本基线](docs/version-baseline.md)。
- 完成[第四篇](part04-linux-router/README.md)第 37—51 章 V0.3 原理扩写与逐章复核。补充正反向查路、Netfilter 裁决与状态生命周期、地址转换、WAN 接入与切换、动态路由、虚拟网关和软件流表。
- 修正 NAT64 编码示例的前缀适用范围，完善[软件路由器实验](labs/linux-router/README.md)的双栈 UDP/TCP 对照、Echo 标识及流表采样口径。源码归档比对、书稿检查、网站构建和离线检查通过。Linux 网络实验未验证，详见[版本基线](docs/version-baseline.md)。
- 完成[第三篇](part03-layer3/README.md)第 24—36 章 V0.3 原理扩写与逐章复核。补充 IPv4 子网汇总、IPv6 首部链、邻居确认、ICMP 错误交付、路径 MTU 反馈、策略查表与多路径、VRF 回退、RA 寿命和源特定组播。
- 复核 Linux `v6.1.194` 与工具版本，修订[双栈综合实验](labs/dual-stack-routing/README.md)的入接口转发、回程抓包和重复超限探测，并扩充[VRF 实验](part03-layer3/33-vrf.md)。已通过书稿、语法、离线报文与计算检查。Linux 网络实验未验证，详见[版本基线](docs/version-baseline.md)。

### 2026-12-18

- 完成[第二篇](part02-layer2/README.md)第 15—23 章 V0.3 原理扩写。补充以太网帧、网桥本地与转发路径、FDB 老化和移动、VLAN 与 QinQ、生成树收敛、组播侦听条件以及聚合与主备切换。
- 完善[二层综合实验](labs/vlan-aware-bridge/README.md)，新增出口带标签的故障对照，并为主备脚本加入切换判定。已按 Linux `v6.1.194`、iproute2 `v6.1.0` 复核，完成语法、合成抓包和脚本模拟检查。Linux 网络实验未验证。详见[版本基线](docs/version-baseline.md)。
- 完成第 4—14 章 V0.3 原理扩写，[第一篇](part01-fundamentals/README.md)全部 14 章已达到 V0.3。补充 TCP 握手状态、确认缺口与 RACK/TLP，说明接口状态、地址变更、命名空间和虚拟设备的生命周期，对照 epoll、Netlink、双侧抓包与 IPv4 本地收发和转发。
- 按 Linux `v6.1.194`、iproute2 `v6.1.0` 核对源码。通过示例语法检查、TCP 序号及窗口计算、消息定界和合成抓包的离线检查。Linux 网络实验未验证，详见[版本基线](docs/version-baseline.md)。

### 2026-12-17

- 完成[第 1 章](part01-fundamentals/01-linux-network-overview.md)、[第 2 章](part01-fundamentals/02-network-models-and-encapsulation.md)和[第 3 章](part01-fundamentals/03-ethernet-ip-tcp-udp-overview.md)的 V0.3 扩写。沿用[单跳转发实验](labs/ipv4-forwarding/README.md)解释本地交付、逐跳封装和抓包长度，补充端点匹配与回环 UDP 截断对照。已复核 Linux `v6.1.194` 源码、离线长度算例及示例语法，Linux 实验未验证。

### 2026-12-15

- 完成[第 29 章](part03-layer3/29-linux-routing-model-and-fib.md) V0.3 原理扩写。对照 IPv4 地址路由、直连前缀和入站转发，解释 `get` 与 `fibmatch` 返回的设备和前缀。扩展[路由查找实验](labs/routing-lookup/README.md)步骤 A，增加 `noprefixroute` 与单播 `/32` 对照。已复核版本源码和 Shell 语法，Linux 实验未验证。
- 沿用[七篇 142 章目录](SUMMARY.md)和 Linux `v6.1.194` 基线。更新[协作规则](AGENTS.md)、[主提示词](PROMPT.md)、[编写规范](docs/writing-guide.md)与[章节模板](templates/chapter-note.md)。按指定章节补充原理，扩写并复核后再更新该章状态。
- [书稿检查工具](scripts/check_book.py)支持同时统计 V0.2 与 V0.3 章节，检查篇标题、标题层级及跨篇导航，拒绝回退到目录占位。切换时 142 章均保留 V0.2 初稿状态。

## V0.2 建立章节知识笔记（已完成）

### 2026-12-15 收尾检查

- 核对七篇 142 章，目录占位为零。补齐[术语表](appendices/glossary.md)、[命令速查](appendices/command-reference.md)和[源码索引](appendices/source-index.md)的首批查询条目。
- 复核第 1、3、4、5、6 章的源码入口与待办，补齐[内核资料](references/kernel.md)中的引用。对照[版本基线](docs/version-baseline.md)检查三份发布包和书中引用的 328 个文件。
- 书稿检查、静态网站构建与站内链接检查通过。25 张章节图在两种主题下均生成 SVG，详见[图表验证记录](docs/site-deployment.md)。
- 重跑第 43、49、106、107、121、139、142 章的离线算例，断言通过。检查章节和实验中的 Shell 与 Python 语法。[11 组实验](labs/README.md)的 Linux 网络操作及样机验证均未执行。

### 2026-12-15

- 完成[第七篇](part07-embedded-router/README.md)第 121—142 章 V0.2 知识笔记初稿，全书 142 章均有初稿，保留原章序。
- 按 Linux `v6.1.194` 发布包核对 BPI-R64 设备树、MAC 与 PHY、DSA、Switchdev、Devlink、PPE、无线和恢复机制。按 OpenWrt `v24.10.0` 核对构建与管理组件，单列 MT7622 目标的内核差异，详见[技术基线](docs/version-baseline.md)。
- 新增[嵌入式路由器样机验证](labs/router-validation/README.md)。已执行包率、分区容量与百分位统计断言及设备树检索。未交叉编译、运行样机实验或执行固件升级。
- 完成[第六篇](part06-advanced-networking/README.md)第 75—120 章 V0.2 知识笔记初稿。当时前六篇共 120 章已有初稿，第七篇 22 章保持占位。
- 按 Linux `v6.1.194` 发布归档复核 TC、隧道、透明代理、VPN、BPF、虚拟设备及性能分析入口。同步[技术基线](docs/version-baseline.md)、[协议](references/rfcs.md)和[项目版本](references/projects.md)。
- 新增[分类与故障注入](labs/traffic-control/README.md)、[双端隧道](labs/site-tunnel/README.md)及[透明接入对照](labs/proxy-ingress/README.md)三组实验。第 106、107 章离线算例与第 108、110 章只读检索已执行，Linux 网络实验未运行。
- 完成[第五篇](part05-kernel-networking/README.md)第 52—74 章 V0.2 知识笔记初稿。前五篇共 74 章已有初稿，余下 68 章为目录占位。
- 按 Linux `v6.1.194` 发布包核对网络对象、驱动与协议收发、调度及跟踪事件，补充[源码索引](references/kernel.md)和[工具资料](references/projects.md)。新增[内核收发跟踪与回归实验](labs/kernel-tracing/README.md)，复用单跳拓扑。未编译内核或运行 Linux 网络实验。
- 完成[第四篇](part04-linux-router/README.md)第 37—51 章 V0.2 知识笔记初稿。前四篇共 51 章已有初稿，余下 91 章为目录占位。
- 按 Linux `v6.1.194`、iproute2 `v6.1.0` 与 nftables `v1.0.6` 发布包核对相关入口，登记 DHCPv6、VRRPv3、FRR 10.2 等协议和工具资料。
- 新增[软件路由器与双栈访问控制实验](labs/linux-router/README.md)，对照双栈过滤、DNS 缓存、连接标记、地址伪装与软件流表。第 43、49 章离线地址计算通过，Linux 网络实验未运行。

### 2026-12-14

- 补齐[第三篇](part03-layer3/README.md)第 24—28、32—36 章 V0.2 初稿，补充第 29—31 章的转发对照与 VRF 规则说明。前三篇第 1—36 章均有初稿，余下 106 章为目录占位。
- 核对 Linux `v6.1.194` 与 iproute2 `v6.1.0` 发布包并更新资料索引。新增[双栈转发与故障定位实验](labs/dual-stack-routing/README.md)，扩展[IPv4 路由查找实验](labs/routing-lookup/README.md)的 ECMP 对照，补充 VRF、源地址选择与组播查询。Linux 实验均未运行。
- 完成[第二篇](part02-layer2/README.md)第 15—23 章 V0.2 初稿，覆盖以太网与网桥、FDB、VLAN 与 QinQ、生成树、组播侦听、链路聚合和故障排查。当时全书共 26 章初稿、116 章占位。
- 按 Linux `v6.1.194` 和 iproute2 `v6.1.0` 发布包核对相关入口，补充协议与项目索引。新增[二层交换与 VLAN 隔离实验](labs/vlan-aware-bridge/README.md)及章内叠加接口、主备选择步骤，Linux 实验均未运行。
- 完成第一篇第 7—14 章 V0.2 初稿，补齐网络配置、命名空间、虚拟设备、Socket 与事件驱动 I/O、Netlink、抓包和数据包路径。第一篇 14 章均有初稿，当时全书共 17 章初稿、125 章占位。
- 按 Linux `v6.1.194` 和 iproute2 `v6.1.0` 发布包核对相关入口。扩展[基础网络隔离实验](labs/network-basics/README.md)的地址变更与通知观察，新增[IPv4 本地交付与单跳转发实验](labs/ipv4-forwarding/README.md)。Linux 实验均未运行。
- 完成第 29—31 章 V0.2 初稿，覆盖 IPv4 路由模型、最长前缀匹配、下一跳和 `fwmark` 策略选表。此时全书有 9 章初稿、133 章占位。
- 新增[IPv4 路由查找实验](labs/routing-lookup/README.md)，尚未在 Linux 中运行。按 Linux 6.1.194、iproute2 6.1.0 和 nftables 1.0.6 发布包核对相关条目，补充资料索引。网站构建排除 Git 已忽略的 `downloads/`。
- 接入 Mermaid 12.4.1 图表渲染，复用正文代码块，支持站内导航和深浅主题切换；补充部署排查、版本基线与官方资料索引。本地静态构建与书稿检查通过，用户手动确认图表正常渲染。
- 为域名 `net.zhumouren.cn` 将 VitePress `base` 调整为 `/`，补充与 Blog 分别绑定域名、DNS 解析及 HTTPS 设置步骤；用户已确认可通过 HTTPS 正常访问，同步首页在线阅读入口、部署状态和版本基线。

### 2026-12-11

- 接入 pnpm 12.29.0、VitePress 2.0.0-alpha.21 与 GitHub Pages 自动部署配置；直接复用书稿，侧栏读取 `SUMMARY.md`，补充本地预览与发布说明。
- 按用户指定完成第 4—6 章的 V0.2 笔记初稿，覆盖 TCP 连接与传输控制、实验环境和版本记录、网络接口与链路状态。
- 新增 `labs/network-basics/` 共用实验：双命名空间直连、带暂停点的 TCP 示例、Veth 状态观察及清理步骤；网络实验未运行。
- 核对相关 RFC、Linux 6.1 系列文档和工具手册。当时未能在线读取固定 Tag 的源码文件，第 4、6 章入口已于 2026-12-15 按发布包补查。
- 同步参考索引、实验入口与版本记录，进度更新为 6 章初稿、136 章占位。
- 按用户指定完成第 2 章“网络分层模型与数据包封装”和第 3 章“Ethernet、IP、TCP 与 UDP 协议概览”的 V0.2 笔记初稿。
- 补充分层与分派示意图、报文长度推导、Ethernet/ICMP 抓包和本地 UDP 观察示例；实验均未执行，预期值未记为实测结果。
- 登记协议规范、工具手册和 Python 接口参考，同步进度为 3 章初稿、139 章占位。
- 按用户要求将全书最终内核版本固定为 Linux 6.1.194，稳定树 Tag 为 `v6.1.194`，发布 Commit 为 `4560fa720c48d7341a248bbd0d722db71ba6b421`。
- 同步首页、主提示词、目录、规范和模板，更新第 1 章源码链接；核对官方变更记录与版本 Makefile，源码入口的补丁级复核仍为待办。
- 按用户要求将内核参考系列由 Linux 6.18.x 调整为 Linux 6.1.x，同步首页、主提示词、目录、模板与协作规范。
- 选择 6.1 系列时曾核对第 1 章的 Linux 6.1 官方文档及主线 `v6.1` 源码入口；当时尚未确定补丁版本，现已按上述记录固定为 6.1.194，实验仍未验证。
- 根据用户指令进入 V0.2，沿用七篇、142 章目录。
- 建立每章独立 Markdown 文件、全书导航、篇级说明与待编写状态。
- 按用户要求为全部章节文件添加全书章号前缀（`01-`、`02-`……`100-`），同步更新目录、交叉引用、导航及命名检查。
- 保存全书主提示词，建立 AI 协作规则、编写规范和版本基线。
- 补充章节与实验模板、资料索引和本地结构检查工具。
- 初始化本地 Git 仓库，默认分支为 `main`。
- 按用户指定编写第 1 章知识笔记初稿，其余章节保持占位。
- 第 1 章提供的 Linux 观察命令尚未运行，未记录实验输出。

## V0.1：目录规划

### 2026-12-11

- 完成七篇结构审查、内容边界及依赖关系规划。
- 规划全书连续编号的 142 章，为代理与异地组网安排连续章节群。
- 原始规划保存在 [V0.1 目录记录](docs/planning/outline-v0.1.md)。当前章序以 [SUMMARY.md](SUMMARY.md) 为准。
