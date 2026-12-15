# 技术版本基线

## 基线与当前核对范围

全书最终内核分析基线固定为 **Linux 6.1.194**，属于 Linux 6.1.y 稳定分支。后续源码索引和分析统一使用稳定树 Tag `v6.1.194`。

| 对象 | 当前记录 | 状态与适用范围 |
| --- | --- | --- |
| 书稿 | V0.2 进行中 | 前五篇第 1—74 章已有初稿，其余 68 章待编写 |
| Linux 内核版本 | **6.1.194** | 2026-12-11 按用户要求固定为全书最终基线 |
| 源码仓库 | `https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git` | Linux 稳定树，6.1.y 系列 |
| Git Tag | `v6.1.194` | 固定补丁版本，不跟随稳定分支 HEAD |
| 发布 Commit | `4560fa720c48d7341a248bbd0d722db71ba6b421` | 已按官方 `ChangeLog-6.1.194` 首个提交核对 |
| 第 1 章源码索引 | 稳定树 Tag `v6.1.194` | 链接已切换到固定 Tag，此前 `v6.1` 入口的补丁级内容待逐项复核 |
| 第 4、6 章源码索引 | 稳定树 Tag `v6.1.194` | 在线文件访问未成功，仅登记待核对入口；未据此分析调用关系、成员布局或默认行为 |
| 第 7—14 章源码索引 | 稳定树 Tag `v6.1.194` | 2026-12-14 按发布包核对 IPv4 配址、命名空间、虚拟设备、Socket 与 epoll、Netlink、包套接字及普通 IPv4 本地收发和转发。具体入口见[内核资料](../references/kernel.md) |
| 第 15—23 章源码索引 | 稳定树 Tag `v6.1.194` | 2026-12-14 按发布包核对以太网、桥端口与 FDB、VLAN、经典 STP、MST 实例状态、组播侦听和 Bonding，范围见[内核资料](../references/kernel.md) |
| 第 24—28、32—36 章源码索引 | 稳定树 Tag `v6.1.194` | 2026-12-14 按发布包核对双栈收发、邻居、差错、分片与 MSS、IPv4 多路径、VRF、RA 接收与地址选择、组播成员及转发入口。见[内核资料](../references/kernel.md) |
| 第 29—31 章源码索引 | 稳定树 Tag `v6.1.194` | 2026-12-14 核对 IPv4 地址路由、查表、网关校验、策略规则与标记相关代码，范围见[内核资料](../references/kernel.md) |
| 第 37—51 章相关内核入口 | 稳定树 Tag `v6.1.194` | 2026-12-15 按发布包核对双栈转发、源校验、Netfilter、规则遍历、连接标记、NAT、PPP 通道、RA 接收与软件流表。详见[核对范围](../references/kernel.md) |
| 第 52—74 章源码与文档 | 稳定树 Tag `v6.1.194`，Linux 6.1 系列文档辅助 | 2026-12-15 复核发布归档摘要，逐文件比对本篇链接的内核源码与归档。核对对象、执行上下文、`igb` 示例、收发路径、双栈协议、Netfilter、调度与跟踪字段。见[内核资料](../references/kernel.md) |
| 第五篇工具与示例 | iproute2 `v6.1.0`，Python 3.9.25 文档 | 2026-12-15 核对接口别名、链路消息、`ss`、`tc` 和 FIFO 选项。其他探测、抓包及路由器工具沿用所引实验版本，安装版本待记录。见[项目资料](../references/projects.md) |
| 内核官方文档 | `docs.kernel.org/6.1/` | 6.1 系列辅助资料，不等同于 6.1.194 的逐项实现依据 |
| Linux man-pages | 第 1—6 章原记录为 6.19，第 7—14 章本次查阅页面标注 6.20 | 用于用户空间接口语义，版本独立于内核。各次查阅范围见[系统接口资料](../references/kernel.md) |
| 第 4—6 章工具资料 | iproute2、ethtool 在线手册 | ip-link、ip-address、ip-netns、ss 与 ethtool 的实际安装版本待记录 |
| 第 7—14 章工具资料 | iproute2 `v6.1.0`，iputils 在线手册标注 20250605 | 2026-12-14 核对 iproute2 发行包、命令手册和源码，另查 tcpdump、libpcap、Wireshark、ethtool 与 sysctl 在线资料。实验安装版本待记录 |
| 第 15—23 章协议与工具资料 | IEEE 802.1Q-2022、802.1AX-2020 项目说明，iproute2 `v6.1.0`，Linux man-pages 6.20 | 2026-12-14 查阅[协议资料](../references/rfcs.md)，核对[工具手册和源码](../references/projects.md)。Python Socket 沿用 3.9 系列文档，实际安装版本待记录 |
| 第 24—28、32—36 章协议与工具资料 | iproute2 `v6.1.0`、iputils `20250605` 的手册与 IPv6 探测源码 | 2026-12-14 查阅[协议资料](../references/rfcs.md)并核对[项目资料](../references/projects.md)。tcpdump、sysctl 沿用在线资料，实际工具版本待记录 |
| 第 29—31 章工具资料 | iproute2 `v6.1.0`、nftables `v1.0.6` | 2026-12-14 按[发行包源码与手册](../references/projects.md)核对参数和标记语义。未编译或运行工具 |
| tcpdump 与 iputils | 在线手册；实验安装版本待记录 | 第 2、3 章抓包及 Echo 观察参考，尚未运行 |
| Python Socket 与 select 文档 | 3.9 系列在线文档，查阅时页面标注 3.9.25 | 第 3 章 UDP、基础网络隔离实验的 TCP 示例、第 11 章 `socketpair()` 与 `epoll`、第 21 章 IPv4 组播加入。Linux 实验中的 Python 版本待记录 |
| 第四篇转发与观测工具 | iproute2 `v6.1.0`、nftables `v1.0.6`、conntrack 1.4.7、iperf3 3.22.1 文档 | 2026-12-15 核对本地发行包和[工具资料](../references/projects.md)。iputils、sysctl 和 tcpdump 沿用在线手册，Linux 实际版本待记录 |
| 第四篇服务与路由 | dnsmasq 2.90、BIND 9.18.32、pppd 2.4.9、FRR 10.2 系列手册 | 2026-12-15 按[项目资料](../references/projects.md)核对选项和职责。DHCPv6 采用 RFC 9915，VRRPv3 采用 RFC 9568，FRR 的 VRRP 文档仍引用 RFC 5798。见[协议资料](../references/rfcs.md) |
| 第 43、49 章地址计算 | Python 3.9.6，`ipaddress` 3.9 系列官方文档 | 2026-12-15 在 macOS 执行两段离线断言，子网边界与 /96 地址换算通过。未验证网络协议交互 |
| OpenWrt、代理与组网软件 | TODO：在对应章节开始前确定 | 分别记录版本，不由 Linux 版本推定 |
| 文档维护环境 | macOS（Darwin）；Python 3.9.6；Git 2.54.0 | 2026-12-11 读取，仅用于文档与本地检查 |
| 网站工具链 | VitePress 2.0.0-alpha.21；pnpm 12.29.0；本地 Node.js 26.15.0 | 沿用用户已有版本；依赖由 `pnpm-lock.yaml` 锁定，GitHub Actions 配置使用 Node.js 24；部署结果以实际工作流为准 |
| 网站发布 | GitHub Pages；[net.zhumouren.cn](https://net.zhumouren.cn/)；根路径 `/` | 2026-12-14 用户确认可通过 HTTPS 正常访问；维护步骤见[网站部署说明](site-deployment.md) |
| 网站图表渲染 | Mermaid 12.4.1；Vue 3.5.47 | 2026-12-14 接入浏览器端按需渲染，依赖由锁文件固定；本地构建通过，用户手动确认图表正常渲染；逐项验收范围见[网站部署说明](site-deployment.md) |
| Linux 实验环境 | 未建立；目标内核为 6.1.194 | 发行版、架构、实际内核、工具及功能配置待运行时记录 |
| [基础网络隔离实验](../labs/network-basics/README.md) | `labs/network-basics/`，未验证 | 双命名空间拓扑、TCP 状态、Veth 链路观察、IPv4 地址变更及 Netlink 通知 |
| 第一篇章内实验 | 第 9—11 章，未验证 | Dummy 与回环对照、TUN/TAP 生命周期、epoll 水平与边缘触发。文档与语法检查不代表运行验证 |
| [IPv4 本地交付与单跳转发实验](../labs/ipv4-forwarding/README.md) | `labs/ipv4-forwarding/`，未验证 | 三个网络命名空间、两对 Veth，在中间节点比较本地应答和转发请求的双侧抓包 |
| [二层交换与 VLAN 隔离实验](../labs/vlan-aware-bridge/README.md) | `labs/vlan-aware-bridge/`，未验证 | 第 15—21、23 章。四个命名空间，两组 VLAN，比较 FDB 学习、未知单播泛洪、入口 PVID 故障、组播成员和 STP 状态 |
| 第二篇章内实验 | 第 18、22 章，未验证 | 在共用拓扑检查 VLAN 接口叠加，另用独立命名空间观察 Bonding 主备切换。未验证 QinQ 端到端传输或 LACP 协商 |
| [IPv4 路由查找实验](../labs/routing-lookup/README.md) | `labs/routing-lookup/`，未验证 | 单命名空间、两个 Dummy 接口，比较表内选择、标记选表与回退，可选对照 ECMP 散列输入 |
| [双栈转发与故障定位实验](../labs/dual-stack-routing/README.md) | `labs/dual-stack-routing/`，未验证 | 复用 IPv4 单跳拓扑，比较邻居解析、双栈转发、跳数耗尽、IPv6 回程缺路与 1400 字节出口 MTU |
| 第三篇章内实验 | 第 33—35 章，未验证 | VRF 重叠前缀、静态 IPv6 地址首选寿命、加组与组播路由缓存对照。未验证 RA 收发、SLAAC 或跨网段组播转发 |
| [软件路由器与双栈访问控制实验](../labs/linux-router/README.md) | `labs/linux-router/`，未验证 | 复用双栈三节点，检查网关输入、转发、UDP 连接标记、DNS 缓存、IPv4 伪装和软件流表。尚未在 Linux 执行 `nft -c` 或加载规则 |
| 第四篇其他网络观察 | 第 38、45—48 章，未验证 | 复用双栈和路由查找实验，对照回程、1492 字节 MTU 及选表回退。FRR、VRRP 观察以已有隔离拓扑为前提 |
| 第五篇源码阅读与章内验证 | macOS 只读检索，Linux 实验未验证 | 已运行第 52、53、56、57、59、60 章的只读源码命令。第 52 章内核构建、第 54 章回环别名、第 63 章双端抓包、第 70 章组播回送及第 73 章队列挂接未执行。未验证硬件 DMA 与中断行为 |
| [内核收发跟踪与回归实验](../labs/kernel-tracing/README.md) | `labs/kernel-tracing/`，未验证 | 复用 IPv4 单跳拓扑，独立 tracefs 实例观察本地应答、转发与 TTL 耗尽。未取得目标内核的跟踪日志或回归结果 |

主线 `v6.1`、稳定树 `v6.1.194` 与厂商定制内核分别记录；其他版本的代码仅作对照，并注明与最终基线的差异。固定版本不代表已经完成源码分析或实验验证。

版本身份已通过 [kernel.org 官方变更记录](https://cdn.kernel.org/pub/linux/kernel/v6.x/ChangeLog-6.1.194)和[维护者源码镜像中的 Makefile](https://raw.githubusercontent.com/gregkh/linux/v6.1.194/Makefile)交叉核对。2026-12-14 又按[官方 SHA-256 清单](https://cdn.kernel.org/pub/linux/kernel/v6.x/sha256sums.asc)校验了 [Linux 6.1.194 发布包](https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-6.1.194.tar.xz)，包内 `VERSION`、`PATCHLEVEL`、`SUBLEVEL` 分别为 6、1、194。仅作源码阅读，未构建或运行内核。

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
