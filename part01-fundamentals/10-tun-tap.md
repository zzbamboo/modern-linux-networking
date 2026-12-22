# 第 10 章 TUN/TAP 与用户空间数据包接口

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已核对报文格式、队列、载波和持久性。
> 软件与文档版本：iproute2 `v6.1.0`，Linux 6.1 系列 TUN/TAP 文档。
> 实验状态：未验证。

## 1. 概述

在[第 9 章](09-veth-dummy-loopback.md)中，Veth 一端发出的帧由另一端接收。如果改用用户进程作为接收方，就需要一个连接内核接口和程序的端点。Linux 的 TUN/TAP 驱动提供这个端点。程序应先确定要处理 IP 包，还是包含链路首部的以太网帧。

同一个驱动向内核提供网络设备，向用户程序提供可读写的文件描述符（File Descriptor，FD）。理解这个接口的关键是先选定观察方向。

## 2. 基本概念

| 特性 | TUN，三层虚拟设备 | TAP，二层虚拟设备 |
| --- | --- | --- |
| 程序处理的数据单元 | IP 包，能直接看到版本和网络层地址 | 以太网帧，还要解释目的 MAC 与协议类型，可承载 ARP。两种接口是否另有包信息头取决于创建标志 |
| 程序看到的开头 | IP 首部 | 目的 MAC、源 MAC 等以太网首部 |
| 目的地选择 | 路由决定哪些 IP 包交给 TUN | 路由、邻居解析或网桥转发决定哪些帧交给 TAP |
| 常见用途 | 三层隧道、用户空间 IP 处理 | 虚拟机网卡、二层互联 |

表中假设使用 `IFF_NO_PI` 且没有启用 `IFF_VNET_HDR`。若未指定 `IFF_NO_PI`，驱动还会在数据前放置 4 字节包信息（Packet Information，PI），包括标志和协议字段。若启用虚拟网络首部，还需按协商格式处理额外元数据。

例如，两个设备都用于访问同链路的 IPv4 目标。TUN 程序可以直接读到 IP 包。TAP 模拟以太网，邻居缓存为空时，先读到的可能是 ARP 请求。只解析 IPv4 帧、却不处理或转交 ARP，后续 IP 通信就可能停在地址解析阶段。

## 3. 工作原理

### 3.1 设备发送对应程序读取

下图按同一个虚拟接口的视角表示两条数据流，省略队列、过滤和错误处理。

```mermaid
flowchart LR
    S["内核选择虚拟设备发送"] --> TX["设备 TX"] --> R["程序 read"]
    W["程序 write"] --> RX["设备 RX"] --> K["内核按入站包处理"]
```

- 内核把包交给虚拟设备发送。用户程序从关联的 FD 读取这个包。
- 用户程序向 FD 写入符合设备格式的包。内核把它当作从该接口收到的数据，继续做本地交付或转发等处理。

每次读取面向一个包或帧。缓冲区太小可能丢失本包尾部，下一次读取不能接着补齐。写入时也要提供完整的数据单元。具体格式见 [Universal TUN/TAP device driver](https://docs.kernel.org/6.1/networking/tuntap.html)。

以启用 `IFF_NO_PI` 的 TUN 为例，普通 IPv4 包起始字节可以是 `0x45`，高四位表示版本 4，低四位表示 20 字节首部。如果同时启用了 PI 与虚拟网络首部，Linux 6.1.194 在设备数据前依次放置 PI 和虚拟网络首部。程序应按自己配置的格式定位 IP 首部。若读缓冲甚至装不下所需的头部，驱动可能返回错误；若只截掉包尾且使用 PI，驱动会在 PI 中设置 `TUN_PKT_STRIP`。见第 5 节的 `tun_put_user()`。

### 3.2 一个三层隧道还缺什么

假设应用发往远端子网，路由把内层 IP 包交给 `tun0`。程序读出内层包，自行封装，通过另一个普通 Socket 把外层包送给隧道对端。对端程序解封装，再向自己的 TUN FD 写入内层包。

这里有两次独立的路径选择。内层目的地址应走虚拟接口，外层对端地址必须能通过承载网络到达。如果外层包又被送回 `tun0`，程序可能反复读到自己的封装流量。TUN 本身只负责交接包，远端协议、认证、加密和封装开销都由具体方案处理，见[第 78 章](../part06-advanced-networking/78-overlay-underlay-and-tunnel-forwarding.md)。

### 3.3 从一份带 ARP 的输入判断该用 TUN 还是 TAP

假设用户程序的任务是把两个以太网段桥接起来。A 尚不知道 B 的 MAC，最先产生的是广播 ARP 请求。接到 TAP 时，程序可以读到带目的广播 MAC 和 ARP 类型的以太网帧，在另一端向 TAP 写入同样语义的帧，让远端网段参与解析。应答回来后，桥才有条件沿学到的端口传递单播。程序还要为广播和重复路径承担二层域的约束。

若改用 TUN，读写的网络层数据不包含这份以太网 ARP 帧。两端应分别处理本地链路的邻居关系，通过 IP 路由把远端前缀指向隧道。把原来的二层广播复制逻辑原样搬来，连第一份输入都等不到。设计接口时可以先写明程序接手的协议数据单元，再确定需要跨端保存的是 MAC 学习状态还是前缀可达性。

## 4. Linux 实现概览

| 步骤 | 程序与内核的分工 |
| --- | --- |
| 打开入口 | 程序以读写方式打开字符设备 `/dev/net/tun`，TUN 与 TAP 共用此入口 |
| 选择设备 | 用 `struct ifreq` 提供名称和标志，经 `ioctl(fd, TUNSETIFF, &ifr)` 创建或附着到设备，选择 `IFF_TUN` 或 `IFF_TAP` |
| 完成配置 | 另行启用接口、配置地址和路由，或把 TAP 接入网桥 |
| 处理数据 | 普通单队列程序通过关联的 FD 收发，等待可读事件的方法见[第 11 章](11-socket-programming-and-event-driven-io.md) |
| 结束使用 | 关闭最后的队列引用后，通常的非持久设备注销。设置了 `TUNSETPERSIST` 的设备可在程序退出后继续存在 |

创建新设备通常需要在目标网络命名空间对应的用户命名空间中具有 `CAP_NET_ADMIN`，还需有权打开字符设备。已存在设备可设置所有者或组，供符合条件的进程附着。创建失败时应分别检查驱动、设备节点、权限和名称冲突。

`ip tuntap add` 会设置持久标志，然后关闭它使用的 FD。此处的“持久”描述设备与队列 FD 的生命周期，不保证系统重启后重新创建，也不说明后台已有程序在转送数据。

### 4.1 队列与设备各自的生命周期

打开 `/dev/net/tun` 时，驱动记录调用线程所在的网络命名空间。随后 `TUNSETIFF` 使用这个归属查找或创建接口，所以应先进入所需空间，再打开设备节点。设置 `IFF_MULTI_QUEUE` 时，可以用多个打开的 FD 附着到同名设备，各自处理一个队列，设备发送时根据所选队列把包交给相应的 FD。

对单队列设备，最后一个 FD 释放时，驱动清掉队列并关闭载波。非持久设备随后被注销；持久设备可继续保留名称和配置，直到重新附着或删除。如果包仍进入设备发送入口，却找不到已附着的队列，发送会丢弃该包。即使队列还在，程序读得过慢也可能让发送环满。区分接口可查询、队列可用和程序能持续处理三个条件，有助于解释持久接口上的通信中断。

## 5. 源码索引

| 项目与入口 | 已核对的内容 |
| --- | --- |
| Linux `v6.1.194` [`include/uapi/linux/if_tun.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/if_tun.h?h=v6.1.194) | `TUNSETIFF`、`TUNSETPERSIST`、设备标志及 `struct tun_pi` |
| Linux `v6.1.194` [`drivers/net/tun.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/tun.c?h=v6.1.194) | `tun_chr_open()` 记录空间，`tun_set_iff()` 创建或附着，`tun_net_xmit()` 投递到发送队列，`tun_put_user()` 与 `tun_get_user()` 处理程序读写的数据格式，`__tun_detach()` 处理队列关闭 |
| iproute2 `v6.1.0` [`ip/iptuntap.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iptuntap.c?h=v6.1.0) | `tap_add_ioctl()` 和 `tap_del_ioctl()` 分别设置和撤销持久标志，参数解析默认设置 `IFF_NO_PI` |

## 6. 基础实验

目标是区分设备类型、管理状态和队列是否有人使用。在自有或授权的 Linux 6.1.194 虚拟机中，准备 `sudo`、iproute2、网络命名空间、`CONFIG_TUN` 驱动及可用的 `/dev/net/tun`。整块执行，不改默认路由。

```sh
sudo sh -eu <<'TUNTAP'
ns="mln-tun-$$"
ip netns add "$ns"
trap 'ip netns del "$ns"' EXIT
printf '实验命名空间 %s\n' "$ns"
ip -n "$ns" tuntap add dev tun0 mode tun
ip -n "$ns" tuntap add dev tap0 mode tap
ip -n "$ns" link set tun0 up
ip -n "$ns" link set tap0 up
ip -n "$ns" tuntap show
ip -n "$ns" -d link show dev tun0
ip -n "$ns" -d link show dev tap0
ip -n "$ns" tuntap del dev tun0 mode tun
ip -n "$ns" tuntap del dev tap0 mode tap
ip -n "$ns" tuntap show
TUNTAP
```

**预期结果**是创建命令退出后，两个设备仍能查到。比较 `tun` 与 `tap` 类型、点对点与以太网标志及链路地址。没有程序附着时，即使管理状态已启用，也预期缺少载波。删除后再次查询应不再列出这两个设备。

**未验证**。本次只观察设备生命周期，没有程序读写数据，也未建立隧道。退出时清理新建空间，使用 `sudo ip netns list` 复查。若强制中断，核实打印的名称和归属后只删除该实验空间。

## 7. 本章小结

选择 TUN 或 TAP 取决于程序需要处理 IP 包还是以太网帧。设备 TX 对应程序读，程序写对应设备 RX。确认设备存在之后，还要核对队列、报文格式和内外层的路径。

## 8. TODO

- [ ] 在基线环境附着单队列读包程序，比较首个 IPv4 包和 ARP 帧，并记录附着前后的载波。

## 9. 参考资料

- Linux `v6.1.194` [`Documentation/networking/tuntap.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/tuntap.rst?h=v6.1.194)，含设备分配示例和多队列说明。
- 2026-12-18 补核虚拟网络首部顺序、打开时的命名空间、队列分派和关闭。汇总见[内核资料](../references/kernel.md)与[工具源码](../references/projects.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](09-veth-dummy-loopback.md) · [下一章](11-socket-programming-and-event-driven-io.md)
