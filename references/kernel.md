# Linux 内核与系统接口资料

查阅日期：2026-12-11。当前服务于[第 1 章](../part01-fundamentals/01-linux-network-overview.md)、[第 2 章](../part01-fundamentals/02-network-models-and-encapsulation.md)和[第 3 章](../part01-fundamentals/03-ethernet-ip-tcp-udp-overview.md)的内核与用户空间接口说明。最终源码基线为 Linux 6.1.194，稳定树 Tag `v6.1.194`；版本身份已确认，第 1 章源码入口的补丁级内容待逐项复核。

| 资料 | 版本与用途 |
| --- | --- |
| [Linux 6.1.194 官方变更记录](https://cdn.kernel.org/pub/linux/kernel/v6.x/ChangeLog-6.1.194) | 已核对发布版本及首个提交，即版本基线记录的发布 Commit |
| [Linux 6.1.194 Makefile](https://raw.githubusercontent.com/gregkh/linux/v6.1.194/Makefile) | 已核对版本字段 6、1、194 |
| [Linux Networking](https://docs.kernel.org/6.1/networking/index.html) | 6.1 系列辅助文档，网络子系统主题入口 |
| [Network Devices, the Kernel, and You](https://docs.kernel.org/6.1/networking/netdevices.html) | 6.1 系列辅助文档，网络设备模型 |
| [网络源码入口](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net?h=v6.1.194) | 稳定树 Tag `v6.1.194`，内容待复核 |
| [`netdevice.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/netdevice.h?h=v6.1.194) | 稳定树 Tag `v6.1.194`，网络设备结构入口，内容待复核 |
| [`skbuff.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/skbuff.h?h=v6.1.194) | 稳定树 Tag `v6.1.194`，数据包缓冲结构入口，内容待复核 |
| [socket(7)](https://man7.org/linux/man-pages/man7/socket.7.html) | 在线 man-pages 6.19，Socket 接口概念 |
| [network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html) | 在线 man-pages 6.19，网络命名空间隔离范围 |
| [ip(8)](https://man7.org/linux/man-pages/man8/ip.8.html) | 在线 iproute2 手册，接口和路由查询命令；未固定实验安装版本 |
| [ss(8)](https://man7.org/linux/man-pages/man8/ss.8.html) | 在线 iproute2 手册，监听 Socket 查询；未固定实验安装版本 |
| [udp(7)](https://man7.org/linux/man-pages/man7/udp.7.html) | 在线 man-pages 6.19，UDP 数据报及 `connect` 等接口语义 |
| [tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html) | 上游工具手册的 man7 镜像，核对抓包参数；实验安装版本待记录 |
| [ping(8)](https://man7.org/linux/man-pages/man8/ping.8.html) | 在线页面标注 iputils 20250605，核对 Echo 数据长度等参数；实验安装版本待记录 |

在线 man-pages 的版本独立于 Linux 内核版本；以上资料不构成实验运行记录。全书稳定补丁基线见[版本基线](../docs/version-baseline.md)。
