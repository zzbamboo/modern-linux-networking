# Linux 内核与系统接口资料

查阅日期：2026-12-11。当前服务于第 1—6 章的内核与用户空间接口说明，章节顺序见[全书目录](../SUMMARY.md)。最终源码基线为 Linux 6.1.194，稳定树 Tag `v6.1.194`；版本身份已确认，第 1、4、6 章源码入口的补丁级内容待逐项复核。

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
| [socket(7)](https://man7.org/linux/man-pages/man7/socket.7.html) | 在线 man-pages 6.19，Socket 接口概念 |
| [network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html) | 在线 man-pages 6.19，网络命名空间隔离范围 |
| [tcp(7)](https://man7.org/linux/man-pages/man7/tcp.7.html) | 在线 man-pages 6.19，TCP Socket 与用户空间接口概念 |
| [veth(4)](https://man7.org/linux/man-pages/man4/veth.4.html) | 在线 man-pages 6.19，Veth 成对收发、状态依赖与销毁语义 |
| [ip(8)](https://man7.org/linux/man-pages/man8/ip.8.html) | 在线 iproute2 手册，接口和路由查询命令；未固定实验安装版本 |
| [ip-link(8)](https://man7.org/linux/man-pages/man8/ip-link.8.html) | 在线 iproute2 手册，第 5、6 章虚拟链路创建、属性与状态查询 |
| [ip-address(8)](https://man7.org/linux/man-pages/man8/ip-address.8.html) | 在线 iproute2 手册，接口地址配置与查询 |
| [ip-netns(8)](https://man7.org/linux/man-pages/man8/ip-netns.8.html) | 在线 iproute2 手册，命名空间创建、执行命令、进程与清理 |
| [ss(8)](https://man7.org/linux/man-pages/man8/ss.8.html) | 在线 iproute2 手册，监听/连接状态、TCP 信息和过滤语法；未固定实验安装版本 |
| [ethtool(8)](https://man7.org/linux/man-pages/man8/ethtool.8.html) | 在线工具手册，第 6 章驱动、链路和卸载特性查询；安装版本待记录 |
| [udp(7)](https://man7.org/linux/man-pages/man7/udp.7.html) | 在线 man-pages 6.19，UDP 数据报及 `connect` 等接口语义 |
| [tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html) | 上游工具手册的 man7 镜像，核对抓包参数；实验安装版本待记录 |
| [ping(8)](https://man7.org/linux/man-pages/man8/ping.8.html) | 在线页面标注 iputils 20250605，核对 Echo 数据长度等参数；实验安装版本待记录 |

在线 man-pages 的版本独立于 Linux 内核版本；以上资料不构成实验运行记录。全书稳定补丁基线见[版本基线](../docs/version-baseline.md)。

## 第 4、6 章待核对源码入口

下列链接固定到 Linux 稳定树 Tag `v6.1.194`；在线访问未成功，尚未逐项核对内容。已查阅的 6.1 系列文档不替代这些文件的补丁级核对。

| 入口 | 计划核对范围 |
| --- | --- |
| [`tcp_input.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_input.c?h=v6.1.194)、[`tcp_output.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_output.c?h=v6.1.194) | TCP 接收、确认、发送与重传 |
| [`tcp_timer.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_timer.c?h=v6.1.194)、[`tcp_cong.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_cong.c?h=v6.1.194) | TCP 定时器和拥塞控制框架 |
| [`include/uapi/linux/if.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/if.h?h=v6.1.194) | 接口标志与运行状态定义 |
| [`net/core/dev.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194)、[`link_watch.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/link_watch.c?h=v6.1.194) | 设备管理和链路状态处理；结构入口复用上表 `netdevice.h` |

**TODO：需要进一步查阅 Linux 6.1.194 源码或对应项目源码确认。**
