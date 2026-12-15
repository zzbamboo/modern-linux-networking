# Linux 内核与系统接口资料

第 1—6 章资料于 2026-12-11 查阅，第 7—36 章资料于 2026-12-14 核对，第四篇相关入口于 2026-12-15 核对。章节顺序见[全书目录](../SUMMARY.md)。最终源码基线为 Linux 6.1.194，稳定树 Tag `v6.1.194`。第 1、4、6 章原列源码入口的补丁级内容仍待逐项复核。

| 资料 | 版本与用途 |
| --- | --- |
| [Linux 6.1.194 官方变更记录](https://cdn.kernel.org/pub/linux/kernel/v6.x/ChangeLog-6.1.194) | 已核对发布版本及首个提交，即版本基线记录的发布 Commit |
| [Linux 6.1.194 Makefile](https://raw.githubusercontent.com/gregkh/linux/v6.1.194/Makefile) | 已核对版本字段 6、1、194 |
| [Linux Networking](https://docs.kernel.org/6.1/networking/index.html) | 6.1 系列辅助文档，网络子系统主题入口 |
| [Network Devices, the Kernel, and You](https://docs.kernel.org/6.1/networking/netdevices.html) | 6.1 系列辅助文档，网络设备模型 |
| [Operational States](https://docs.kernel.org/6.1/networking/operstates.html) | 6.1 系列辅助文档，第 6 章管理状态、carrier 与运行状态 |
| [Interface statistics](https://docs.kernel.org/6.1/networking/statistics.html) | 6.1 系列辅助文档，标准接口统计与驱动统计的区别 |
| [IP Sysctl](https://docs.kernel.org/6.1/networking/ip-sysctl.html) | 6.1 系列辅助文档，第 4 章拥塞控制选择与已注册算法查询 |
| [网络源码入口](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net?h=v6.1.194) | 稳定树 Tag `v6.1.194`，内容待复核 |
| [`netdevice.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/netdevice.h?h=v6.1.194) | 稳定树 Tag `v6.1.194`，网络设备结构入口，内容待复核 |
| [`skbuff.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/skbuff.h?h=v6.1.194) | 稳定树 Tag `v6.1.194`，数据包缓冲结构入口，内容待复核 |
| [socket(7)](https://man7.org/linux/man-pages/man7/socket.7.html) | 在线 man-pages 6.19，Socket 接口概念，第 31 章补查 `SO_MARK` |
| [network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html) | 在线 man-pages 6.19，网络命名空间隔离范围 |
| [tcp(7)](https://man7.org/linux/man-pages/man7/tcp.7.html) | 在线 man-pages 6.19，TCP Socket 与用户空间接口概念 |
| [veth(4)](https://man7.org/linux/man-pages/man4/veth.4.html) | 在线 man-pages 6.19，Veth 成对收发、状态依赖与销毁语义 |
| [ip(8)](https://man7.org/linux/man-pages/man8/ip.8.html) | 在线 iproute2 手册，接口和路由查询命令；未固定实验安装版本 |
| [ip-link(8)](https://man7.org/linux/man-pages/man8/ip-link.8.html) | 在线 iproute2 手册，第 5、6 章虚拟链路创建、属性与状态查询 |
| [ip-address(8)](https://man7.org/linux/man-pages/man8/ip-address.8.html) | 在线 iproute2 手册，接口地址配置与查询 |
| [ip-netns(8)](https://man7.org/linux/man-pages/man8/ip-netns.8.html) | 在线 iproute2 手册，命名空间创建、执行命令、进程与清理 |
| [ip-route(8)](https://man7.org/linux/man-pages/man8/ip-route.8.html)、[ip-rule(8)](https://man7.org/linux/man-pages/man8/ip-rule.8.html)、[ip-neighbour(8)](https://man7.org/linux/man-pages/man8/ip-neighbour.8.html) | 第 29—31 章查表、策略规则与邻居查询的在线手册。固定版本的阅读范围见[项目资料](projects.md) |
| [ss(8)](https://man7.org/linux/man-pages/man8/ss.8.html) | 在线 iproute2 手册，监听/连接状态、TCP 信息和过滤语法；未固定实验安装版本 |
| [ethtool(8)](https://man7.org/linux/man-pages/man8/ethtool.8.html) | 在线工具手册，第 6 章驱动、链路和卸载特性查询；安装版本待记录 |
| [udp(7)](https://man7.org/linux/man-pages/man7/udp.7.html) | 在线 man-pages 6.19，UDP 数据报及 `connect` 等接口语义 |
| [tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html) | 上游工具手册的 man7 镜像，核对抓包参数；实验安装版本待记录 |
| [ping(8)](https://man7.org/linux/man-pages/man8/ping.8.html) | 在线页面标注 iputils 20250605，核对 Echo 数据长度等参数；实验安装版本待记录 |

在线 man-pages 的版本独立于 Linux 内核版本；以上资料不构成实验运行记录。全书稳定补丁基线见[版本基线](../docs/version-baseline.md)。

## 第 7—14 章的系统接口与源码

2026-12-14 查阅的下列 Linux man-pages 页面标注 6.20。上表保留较早章节查阅时的 6.19 记录。iproute2、抓包与 Python 工具资料见[项目索引](projects.md)。

| 接口资料 | 使用范围 |
| --- | --- |
| [namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html)、[network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html)、[veth(4)](https://man7.org/linux/man-pages/man4/veth.4.html) | 命名空间引用、网络资源隔离与成对设备 |
| [socket(7)](https://man7.org/linux/man-pages/man7/socket.7.html)、[accept(2)](https://man7.org/linux/man-pages/man2/accept.2.html)、[connect(2)](https://man7.org/linux/man-pages/man2/connect.2.html)、[recv(2)](https://man7.org/linux/man-pages/man2/recv.2.html)、[send(2)](https://man7.org/linux/man-pages/man2/send.2.html) | 非阻塞连接、部分读写、EOF 与错误条件 |
| [select(2)](https://man7.org/linux/man-pages/man2/select.2.html)、[poll(2)](https://man7.org/linux/man-pages/man2/poll.2.html)、[epoll(7)](https://man7.org/linux/man-pages/man7/epoll.7.html)、[epoll_ctl(2)](https://man7.org/linux/man-pages/man2/epoll_ctl.2.html) | 就绪通知、关注项、水平和边缘触发 |
| [netlink(7)](https://man7.org/linux/man-pages/man7/netlink.7.html)、[netlink(3)](https://man7.org/linux/man-pages/man3/netlink.3.html)、[rtnetlink(7)](https://man7.org/linux/man-pages/man7/rtnetlink.7.html) | 端口标识、接收与遍历、ACK、列举及通知 |
| [packet(7)](https://man7.org/linux/man-pages/man7/packet.7.html)、[Linux 6.1 分段卸载](https://docs.kernel.org/6.1/networking/segmentation-offloads.html) | 包套接字、捕获视角和分段聚合 |
| [Linux 6.1 TUN/TAP](https://docs.kernel.org/6.1/networking/tuntap.html) | 设备类型、读写接口及队列 |

以下按 [Linux 6.1.194 发布包](https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-6.1.194.tar.xz)核对，归档 SHA-256 与[官方清单](https://cdn.kernel.org/pub/linux/kernel/v6.x/sha256sums.asc)一致。链接均指向稳定树 `v6.1.194`，只覆盖列出的阅读范围。

| 源码与随附文档 | 核对范围 |
| --- | --- |
| [`devinet.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/devinet.c?h=v6.1.194)、[`fib_frontend.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_frontend.c?h=v6.1.194) | 第 7、12 章 IPv4 地址请求、通知、本地与前缀路由。第 14 章转发参数的注册与修改 |
| [`net_namespace.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/net_namespace.h?h=v6.1.194)、[`net_namespace.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/net_namespace.c?h=v6.1.194)、[`Kconfig`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/init/Kconfig?h=v6.1.194) | 第 8 章 `struct net`、创建与清理入口、`CONFIG_NET_NS` |
| [`veth.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/veth.c?h=v6.1.194)、[`dummy.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/dummy.c?h=v6.1.194)、[`loopback.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/loopback.c?h=v6.1.194)、[`route.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/route.c?h=v6.1.194) | 第 9 章的成对收发、载波、Dummy 发送和回环处理，第 14 章的入站路由分支 |
| [`Kconfig`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/Kconfig?h=v6.1.194)、[`if_tun.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/if_tun.h?h=v6.1.194)、[`tun.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/tun.c?h=v6.1.194)、[`tuntap.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/tuntap.rst?h=v6.1.194) | 第 9、10 章的虚拟设备配置项、TUN/TAP 标志、队列读写和设备持久性 |
| [`socket.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/socket.c?h=v6.1.194)、[`eventpoll.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/fs/eventpoll.c?h=v6.1.194) | 第 11 章 Socket 系统调用、就绪回调与 LT 重新入列 |
| [`netlink.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/netlink.h?h=v6.1.194)、[`rtnetlink.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/rtnetlink.h?h=v6.1.194)、[`if_link.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/if_link.h?h=v6.1.194)、[`af_netlink.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netlink/af_netlink.c?h=v6.1.194)、[`rtnetlink.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/rtnetlink.c?h=v6.1.194) | 第 12 章消息头、属性、ACK 及接口列举分派 |
| [`af_packet.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/packet/af_packet.c?h=v6.1.194)、[`dev.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194) | 第 13 章包套接字权限、接收与常规发送观察位置。设备生命周期仍按第 6 章单独复核 |
| [`ip_input.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_input.c?h=v6.1.194)、[`ip_forward.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_forward.c?h=v6.1.194)、[`ip.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/ip.h?h=v6.1.194)、[`ip_output.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_output.c?h=v6.1.194)、[`icmp.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/icmp.c?h=v6.1.194)、[`ip-sysctl.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/ip-sysctl.rst?h=v6.1.194) | 第 14 章普通 IPv4 入站、本机交付、Echo 回复、转发、TTL 递减、输出处理和转发参数 |

## 第 15—23 章二层网络与链路绑定

2026-12-14 复核 Linux 6.1.194 发布归档的 SHA-256 与本地保存的官方清单一致。下表链接均固定到稳定树 `v6.1.194`，只核对列出的机制和配置入口。协议背景见[协议资料](rfcs.md)，命令版本见[项目资料](projects.md)。

| 源码与文档 | 核对范围 |
| --- | --- |
| [`if_ether.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/if_ether.h?h=v6.1.194)、[`eth.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ethernet/eth.c?h=v6.1.194)、[`if_vlan.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/if_vlan.h?h=v6.1.194) | 第 15、18 章基本帧长、以太类型、接收分类和 VLAN 标签掩码 |
| [`net/bridge/Kconfig`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/Kconfig?h=v6.1.194)、[`Makefile`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/Makefile?h=v6.1.194)、[`br_if.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_if.c?h=v6.1.194)、[`br_device.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_device.c?h=v6.1.194) | 网桥、VLAN 过滤与侦听的构建选项，端口加入、初始状态和本机发送 |
| [`br_input.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_input.c?h=v6.1.194)、[`br_forward.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_forward.c?h=v6.1.194) | 入口检查、学习、目的查找、本地交付、出口资格、普通泛洪和组播复制 |
| [`br_private.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_private.h?h=v6.1.194)、[`br_fdb.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_fdb.c?h=v6.1.194)、[`if_bridge.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/if_bridge.h?h=v6.1.194) | FDB 键、学习和移动、更新时间和使用时间、老化及定点删除 |
| [`vlan_netlink.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/8021q/vlan_netlink.c?h=v6.1.194)、[`vlan_core.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/8021q/vlan_core.c?h=v6.1.194)、[`vlan_dev.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/8021q/vlan_dev.c?h=v6.1.194)、[`br_vlan.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_vlan.c?h=v6.1.194) | VLAN 设备创建和收发、网桥默认 PVID、已有成员标志更新、入口分类和出口标签 |
| [`br_stp_if.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_stp_if.c?h=v6.1.194)、[`br_stp.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_stp.c?h=v6.1.194)、[`br_stp_timer.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_stp_timer.c?h=v6.1.194)、[`br_stp_bpdu.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_stp_bpdu.c?h=v6.1.194)、[`br_mst.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_mst.c?h=v6.1.194) | 经典 STP 控制模式、选根、状态转换与 BPDU 检查，MST 实例映射与端口状态 |
| [`br_multicast.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_multicast.c?h=v6.1.194)、[`br_mdb.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_mdb.c?h=v6.1.194) | IGMP/MLD 处理和 MDB 查找、列举。查询器条件与复制分支另见上表的 `br_private.h`、`br_input.c` 和 `br_forward.c` |
| [`in.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/in.h?h=v6.1.194)、[`ip_sockglue.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_sockglue.c?h=v6.1.194) | 共用实验中 `ip_mreq` 的字段顺序和 `IP_ADD_MEMBERSHIP` 请求长度分支。另查 Linux man-pages 6.20 [IP_ADD_MEMBERSHIP(2const)](https://man7.org/linux/man-pages/man2/IP_ADD_MEMBERSHIP.2const.html) |
| [Bonding 文档](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/bonding.rst?h=v6.1.194)、[`bond_main.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/bonding/bond_main.c?h=v6.1.194)、[`bond_3ad.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/bonding/bond_3ad.c?h=v6.1.194)、[`bond_procfs.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/bonding/bond_procfs.c?h=v6.1.194) | 第 22 章模式和监测参数、成员加入与切换、发送散列、LACP 状态机及 procfs 中的状态字段 |

## 第 24—28、32—36 章双栈网络与转发

2026-12-14 复核 Linux 6.1.194 发布包的 SHA-256 与留存的官方清单一致，按稳定树 `v6.1.194` 对应版本阅读以下文件。仅核对列出的机制，未编译、启动内核或运行网络实验。

| 源码与文档 | 核对范围 |
| --- | --- |
| [`net/ipv4/fib_frontend.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_frontend.c?h=v6.1.194)、[`net/ipv4/ip_input.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_input.c?h=v6.1.194)、[`net/ipv4/ip_forward.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_forward.c?h=v6.1.194)、[`include/net/ip.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/ip.h?h=v6.1.194) | 第 24、36 章配址产生的路由、IPv4 版本与长度、首部校验、TTL 和本地交付 |
| [`net/ipv6/ip6_input.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ip6_input.c?h=v6.1.194)、[`net/ipv6/exthdrs.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/exthdrs.c?h=v6.1.194)、[`net/ipv6/ip6_output.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ip6_output.c?h=v6.1.194) | 第 25、27、28、36 章 IPv6 长度与逐跳选项、本地分派、转发开关、跳数与过大报告 |
| [`net/core/neighbour.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/neighbour.c?h=v6.1.194)、[`net/ipv4/arp.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/arp.c?h=v6.1.194)、[`net/ipv6/ndisc.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ndisc.c?h=v6.1.194) | 第 26、34 章邻居解析、状态转换、NS/NA 处理及 RA 的路由与前缀选项 |
| [`include/uapi/linux/icmp.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/icmp.h?h=v6.1.194)、[`include/uapi/linux/icmpv6.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/icmpv6.h?h=v6.1.194)、[`net/ipv4/icmp.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/icmp.c?h=v6.1.194)、[`net/ipv6/icmp.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/icmp.c?h=v6.1.194) | 第 27 章类型与代码、差错发送限制、入站分派和通知 |
| [`net/ipv4/ip_output.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_output.c?h=v6.1.194)、[`net/ipv6/reassembly.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/reassembly.c?h=v6.1.194)、[`net/ipv4/tcp_output.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_output.c?h=v6.1.194) | 第 28 章 IPv4 分片、IPv6 重组、路径 MTU 与 TCP 发送数据长度 |
| [`net/ipv4/Kconfig`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/Kconfig?h=v6.1.194)、[`net/ipv4/route.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/route.c?h=v6.1.194)、[`net/ipv4/fib_semantics.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_semantics.c?h=v6.1.194)、[`net/ipv4/fib_frontend.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_frontend.c?h=v6.1.194) | 第 32 章多路径构建选项、查询中的端口、散列输入、权重区间和反向源地址校验 |
| [`drivers/net/Kconfig`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/Kconfig?h=v6.1.194)、[`drivers/net/vrf.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/vrf.c?h=v6.1.194)、[`net/core/fib_rules.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/fib_rules.c?h=v6.1.194)、[`net/l3mdev/l3mdev.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/l3mdev/l3mdev.c?h=v6.1.194)、[`Documentation/networking/vrf.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/vrf.rst?h=v6.1.194) | 第 31、33 章设备与表号、成员加入、规则优先级、应用绑定和抓包范围 |
| [`include/net/ipv6.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/ipv6.h?h=v6.1.194)、[`net/ipv6/addrconf.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/addrconf.c?h=v6.1.194)、[`net/ipv6/route.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/route.c?h=v6.1.194) | 第 34、36 章接受 RA 的条件、链上前缀与自动配址、DAD、弃用标志、源地址选择和入站查询 |
| [`net/ipv4/igmp.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/igmp.c?h=v6.1.194)、[`net/ipv6/mcast.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/mcast.c?h=v6.1.194)、[`net/ipv4/ipmr.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ipmr.c?h=v6.1.194)、[`net/ipv6/ip6mr.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ip6mr.c?h=v6.1.194) | 第 35 章套接字加组、接口成员、转发缓存配置、上游接口检查与复制 |
| [IP 参数说明](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/ip-sysctl.rst?h=v6.1.194) | IPv4 多路径散列、`rp_filter`、`src_valid_mark` 和 IPv6 转发、接收 RA、学习默认路由与前缀、自动配址的参数语义 |

## 第 29—31 章已核对的路由源码

按 [Linux 6.1.194 发布包](https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-6.1.194.tar.xz)和[官方校验清单](https://cdn.kernel.org/pub/linux/kernel/v6.x/sha256sums.asc)核对，以下链接均固定到稳定树 `v6.1.194`。核对限于表中列出的 IPv4 机制。

| 源码 | 核对范围 |
| --- | --- |
| [`include/uapi/linux/rtnetlink.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/rtnetlink.h?h=v6.1.194)、[`include/net/ip_fib.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/ip_fib.h?h=v6.1.194) | 路由类型、表号、`fib_lookup()` 的查找分支 |
| [`fib_frontend.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_frontend.c?h=v6.1.194)、[`route.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/route.c?h=v6.1.194) | 地址路由、建表、度量属性、`RTM_GETROUTE` 和 `fibmatch` |
| [`fib_trie.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_trie.c?h=v6.1.194)、[`fib_semantics.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_semantics.c?h=v6.1.194) | 前缀树、候选顺序、网关校验和特殊路由类型 |
| [`net/core/fib_rules.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/fib_rules.c?h=v6.1.194)、[`net/ipv4/fib_rules.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_rules.c?h=v6.1.194) | 规则遍历、标记掩码、初始规则和查表动作 |
| [`ip_input.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_input.c?h=v6.1.194)、[`nft_chain_route.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nft_chain_route.c?h=v6.1.194)、[`nft_meta.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nft_meta.c?h=v6.1.194)、[`nft_ct.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nft_ct.c?h=v6.1.194) | 入站查找时机、IPv4 输出链重新选路条件、包标记与连接标记 |

## 第 37—51 章的路由器与 Netfilter

2026-12-15 使用已校验的 Linux 6.1.194 发布包，复核版本字段和发布提交。下表链接均固定到 `v6.1.194`。这里只核对书稿涉及的条件与处理入口，未构建内核或运行[软件路由器实验](../labs/linux-router/README.md)。

| 相关入口 | 核对范围 |
| --- | --- |
| [IP 参数说明](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/ip-sysctl.rst?h=v6.1.194)、[`devinet.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/devinet.c?h=v6.1.194)、[`route.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/route.c?h=v6.1.194)、[`fib_frontend.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_frontend.c?h=v6.1.194)、[`inetdevice.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/inetdevice.h?h=v6.1.194) | 第 38、46 章的转发联动、IPv4 入接口、反查模式和是否带入标记 |
| [`ipv6.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/ipv6.h?h=v6.1.194)、[`ndisc.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ndisc.c?h=v6.1.194)、[`addrconf.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/addrconf.c?h=v6.1.194)、[`addrconf.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/addrconf.h?h=v6.1.194) | 第 38、43、49 章的 RA 接收条件、默认路由器、前缀信息与既有地址的有效寿命下限 |
| IPv4 的[输入](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_input.c?h=v6.1.194)、[转发](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_forward.c?h=v6.1.194)、[输出](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_output.c?h=v6.1.194)，IPv6 的[输入](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ip6_input.c?h=v6.1.194)、[输出与转发](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ip6_output.c?h=v6.1.194) | 第 37—39 章普通本地与转发路径的挂接点，IPv6 全局转发开关 |
| [`netfilter_ipv4.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/netfilter_ipv4.h?h=v6.1.194)、[`core.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/core.c?h=v6.1.194)、[`nf_tables_core.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_tables_core.c?h=v6.1.194)、[`nft_lookup.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nft_lookup.c?h=v6.1.194) | 第 39、40 章的优先级、挂接点裁决、规则遍历与集合查找 |
| [连接信息枚举](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/netfilter/nf_conntrack_common.h?h=v6.1.194)、[`nf_conntrack_core.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_conntrack_core.c?h=v6.1.194)、[`nft_ct.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nft_ct.c?h=v6.1.194)、[`nft_meta.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nft_meta.c?h=v6.1.194) | 第 41 章的原始与应答方向、状态、连接与包标记 |
| [`nf_nat_core.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_nat_core.c?h=v6.1.194)、[`nf_nat_masquerade.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_nat_masquerade.c?h=v6.1.194) | 第 42 章 NAT 初始化、报文改写和出口地址选择 |
| [`if_ether.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/if_ether.h?h=v6.1.194)、[`pppoe.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ppp/pppoe.c?h=v6.1.194)、[`ppp_generic.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ppp/ppp_generic.c?h=v6.1.194) | 第 45 章 PPPoE 类型、会话查找、通道注册和 MTU 开销 |
| [流表概述](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/nf_flowtable.rst?h=v6.1.194)、[`nft_flow_offload.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nft_flow_offload.c?h=v6.1.194)、[`nf_conntrack_l4proto.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/netfilter/nf_conntrack_l4proto.h?h=v6.1.194) | 第 50 章建流条件。TCP 还要求跟踪状态已建立且置有保证位，不按概述中的 SYN-ACK 示例判定成功时点 |
| [`nf_flow_table_inet.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_flow_table_inet.c?h=v6.1.194)、[`nf_flow_table_ip.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_flow_table_ip.c?h=v6.1.194)、[`net/netfilter/Kconfig`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/Kconfig?h=v6.1.194) | 第 50、51 章流表分派、命中与回退、跳数和实验配置项。实际内核的编译选项待记录 |

## 第 4、6 章待核对源码入口

下列链接固定到 Linux 稳定树 Tag `v6.1.194`。第 4、6 章编写时在线访问未成功，原计划的内容尚未逐项核对。后续章节对同一文件的局部核对只覆盖上文列出的范围。

| 入口 | 计划核对范围 |
| --- | --- |
| [`tcp_input.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_input.c?h=v6.1.194)、[`tcp_output.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_output.c?h=v6.1.194) | TCP 接收、确认、发送与重传 |
| [`tcp_timer.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_timer.c?h=v6.1.194)、[`tcp_cong.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_cong.c?h=v6.1.194) | TCP 定时器和拥塞控制框架 |
| [`include/uapi/linux/if.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/if.h?h=v6.1.194) | 接口标志与运行状态定义 |
| [`net/core/dev.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194)、[`link_watch.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/link_watch.c?h=v6.1.194) | 设备管理和链路状态处理；结构入口复用上表 `netdevice.h` |

**TODO：需要进一步查阅 Linux 6.1.194 源码或对应项目源码确认。**
