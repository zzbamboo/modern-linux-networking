# 第 12 章 Netlink 与用户空间网络控制

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已核对 Rtnetlink 分派、确认、列举一致性和接收溢出。
> 软件与文档版本：iproute2 `v6.1.0`，Linux man-pages 6.20。
> 实验状态：未验证。

## 1. 概述

一个终端执行 `ip address add`，另一个终端的 `ip monitor` 随即显示地址和路由变化。两个程序没有直接通信，后者怎么知道发生了什么？

[第 7 章](07-iproute2-and-network-configuration.md)从命令看内核配置，本章从消息看同一次操作。配置程序向内核提交请求，监听程序订阅内核发出的事件，查询程序还可以随时重新读取当前状态。

## 2. 基本概念

Netlink 是 Linux 的消息式 Socket 接口。本章关注用户程序与内核间的路由 Netlink。一次系统调用可以收到含多条 Netlink 消息的数据，解析者须按每条消息头中的长度和对齐规则前移；一次完整的对象转储又可能跨越多次接收。因此“读到一批字节”“读到一条消息”和“本次请求已结束”有不同的判断条件。

| 名称 | 作用 |
| --- | --- |
| `AF_NETLINK` | Socket 地址族，应用可用 `socket(AF_NETLINK, SOCK_RAW, NETLINK_ROUTE)` 打开路由控制通道 |
| `NETLINK_ROUTE` | 也称路由 Netlink（Rtnetlink），管理链路、地址、路由和邻居等对象 |
| `NETLINK_GENERIC` | 通用 Netlink（Generic Netlink），在同一个 Netlink 协议下组织多个功能族，各族定义自己的命令与属性 |
| 端口标识（Port ID） | 在相应网络命名空间和 Netlink 协议范围内标识 Socket。内核使用 0，用户端标识不能一律当作进程号 |
| 多播组（Multicast Group） | 按主题分发通知，如链路、IPv4 地址或 IPv4 路由变化，与网络上的 IP 组播分开理解 |

Netlink 的 `SOCK_RAW` 在这里传递控制消息。要读取实际流经接口的以太网帧，见[第 13 章](13-network-observation-and-packet-capture.md)的包套接字。

## 3. 工作原理

### 3.1 三类交互

| 用户意图 | 典型交互 | 结束或判断条件 |
| --- | --- | --- |
| 列举接口 | 发送带 `NLM_F_REQUEST` 和 `NLM_F_DUMP` 的 `RTM_GETLINK` | 收集同一请求的多段响应，检查 `NLMSG_DONE`、错误与中断标志 |
| 增加地址 | 发送 `RTM_NEWADDR`，设置创建标志并请求确认（ACK） | 收到匹配的 `NLMSG_ERROR` 时检查内部的 `error` 值，0 表示成功，负值表示失败 |
| 跟踪变化 | 订阅地址和路由等多播组 | 持续接收后续通知，主动停止或遇错退出，没有一次列举的结束标志 |

列举时，`NLMSG_DONE` 结束该序号的多段回复，仍需检查结束消息中的状态以及整次列举是否出现中断标志。对修改请求，`NLMSG_ERROR` 的整数错误字段需要结合原请求判断，值为 0 的消息就是 ACK。订阅端无需通过这条 ACK 判断是否收到了配置通知，两者面向不同的接收方。

下面是一次成功配址的概念时序。图中省略了查询接口索引等准备工作，通知与应答的显示先后不作保证。

```mermaid
sequenceDiagram
    participant M as ip monitor
    participant K as 内核
    participant C as ip address add
    M->>K: 订阅 IPv4 地址与路由组
    C->>K: RTM_NEWADDR 请求并要求确认
    K-->>M: 地址与相关路由的变更通知
    K-->>C: NLMSG_ERROR，error 为 0
```

成功 ACK 只说明该请求处理成功。随后地址可能被撤销，监视器也可能丢失通知。还要注意 `RTM_NEWLINK` 既可以承载接口列举的响应，也可以报告已有接口的新状态。只看消息类型，无法判断系统刚创建了一块网卡。

### 3.2 拆开一条接口消息

以 `RTM_NEWLINK` 为例，数据报内一条消息可按以下结构理解。

```text
nlmsghdr  消息长度、类型、标志、序号、端口标识
ifinfomsg 地址族、设备类型、接口索引、接口标志及变更掩码
属性列表   IFLA_IFNAME、IFLA_MTU 等，每项包含长度、类型和值
```

请求端分配序号 `nlmsg_seq`，用它关联应答，还应检查 `recvmsg()` 给出的来源地址。不要仅凭消息头中的 `nlmsg_pid` 推断发送进程。属性采用类型、长度、值（TLV）形式，具体载荷格式由属性类型决定。

一次接收可能带回多条消息，一次列举也可能跨越多个数据报。解析时先检查截断和长度，再用 `NLMSG_OK()`、`NLMSG_NEXT()` 遍历消息，用 `RTA_OK()`、`RTA_NEXT()` 遍历路由属性。这些宏处理相应的边界与对齐，读取固定字段和属性值前仍需确认其载荷足够长。

### 3.3 怎样维护一份可信的状态副本

假设程序把接口信息缓存在内存中。第一次列举看到 `mln-a0` 的 MTU 为 1500；在列举结束到开始订阅之间，另一个程序把它改成 1400。若此后再无事件，缓存就会一直停在 1500。

持续监视的程序可以先订阅，再发起列举。在等待完成期间收集应答和通知，用来源、序号和消息类型区分两者，记录发生过变化的对象。列举完成后，对仍有冲突的接口重新查询。在同一个网络命名空间里，以接口索引关联链路事件和地址；删除接口时同时清除其缓存状态，新的设备可能复用该索引。

列举期间对象仍可能变化。如果收到带 `NLM_F_DUMP_INTR` 的消息，应重新列举，得到完整结果后再更新缓存。如果 `recvmsg()` 报 `ENOBUFS`，则接收队列可能已经漏掉了通知。如果返回标志带 `MSG_TRUNC`，则本次接收缓冲区装不下完整数据报。两种情况都需要按范围重新同步。即便内核接受了另一个进程的修改请求，监听者也可能因这些原因没有观察到变化。

### 3.4 应答、通知与超时对应三个不同判断

设管理器发送一条设置 MTU 的请求，同时另一个进程也在修改同一接口。匹配本次请求序号的成功 ACK 说明内核处理过该请求。在等待期间收到的接口组播通知描述一次状态变化，另一写入者完全可能随后覆盖 MTU。用第一条通知唤醒任意一个等待请求，会把“看到了变化”和“我的请求完成”混在一起。

如果等待 ACK 超时，结果可能是请求尚未成功，也可能是成功后的应答未被程序读到。可重新查询同一命名空间内、同一接口当前的 MTU，再决定是否需要重设。对含多条消息的转储还要确认结束标志和中断状态。一个配置管理器因而需要分别维护未完成的请求、正在构建的快照，以及已经验证过的对象状态。

## 4. Linux 实现概览

在 Linux 6.1.194 中，Rtnetlink 根据消息类型、协议族和请求标志选择处理入口。一般的配置修改需要相应的 `CAP_NET_ADMIN` 权限。可以查询接口，并不意味着能够修改接口。

iproute2 把这些细节分散在不同命令里。`ip link show` 可以列举接口，`ip address add` 发送配置请求，`ip monitor address route` 订阅两类事件。并非所有 `ip` 子命令都靠同一种机制完成，例如[第 10 章](10-tun-tap.md)的 `ip tuntap add` 使用字符设备和 `ioctl()`。

## 5. 源码索引

| 项目与入口 | 已核对的内容 |
| --- | --- |
| Linux `v6.1.194` [`netlink.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/netlink.h?h=v6.1.194)、[`rtnetlink.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/rtnetlink.h?h=v6.1.194)、[`if_link.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/if_link.h?h=v6.1.194) | 消息头、标志、遍历宏、接口消息与属性编号 |
| Linux `v6.1.194` [`net/netlink/af_netlink.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netlink/af_netlink.c?h=v6.1.194)、[`net/core/rtnetlink.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/rtnetlink.c?h=v6.1.194) | `netlink_ack()` 组装确认，`rtnetlink_rcv_msg()` 处理分派，`rtnl_dump_ifinfo()` 列举接口 |
| Linux `v6.1.194` [`include/net/netlink.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/netlink.h?h=v6.1.194#n1130)、[`net/netlink/af_netlink.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netlink/af_netlink.c?h=v6.1.194#n350) | `nl_dump_check_consistent()` 检查列举代次，`netlink_overrun()` 记录接收溢出并按设置报告 `ENOBUFS` |
| iproute2 `v6.1.0` [`lib/libnetlink.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/lib/libnetlink.c?h=v6.1.0)、[`ip/ipmonitor.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/ipmonitor.c?h=v6.1.0) | 请求标志、列举结束和中断检查，地址与路由多播组选择 |

## 6. 基础实验

运行[基础网络隔离实验的地址变更与通知](../labs/network-basics/README.md)。把终端 A 的事件记录与终端 B 的三次查询并排比较。仅看最后一次查询，能否知道这个地址曾被添加过？

**预期结果**是监视器运行期间能看到 `198.51.100.7/32` 的增加和删除，以及相应本地路由的变化。操作前后两次查询中都没有这个地址。重新启动监视器不会补发之前的事件。停止监视后按实验说明清理。**未验证**，本实验也不直接展示原始消息头或 ACK 字节。

## 7. 本章小结

应答用于判断一次请求，列举用于获取对象集合，通知用于追踪后续变化。程序需要同时处理消息边界、请求关联和丢失后的重新同步。

## 8. TODO

- [ ] 在基线环境对照原始 `RTM_GETLINK` 请求与多段响应，记录序号、结束状态和接口属性。

## 9. 参考资料

- [netlink(7)](https://man7.org/linux/man-pages/man7/netlink.7.html)、[netlink(3)](https://man7.org/linux/man-pages/man3/netlink.3.html)、[rtnetlink(7)](https://man7.org/linux/man-pages/man7/rtnetlink.7.html)。
- iproute2 `v6.1.0` [ip-monitor(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-monitor.8?h=v6.1.0)。2026-12-18 补核列举一致性、中断与丢失后的重查条件。分派和并发细节见[第 58 章](../part05-kernel-networking/58-netlink-and-rtnetlink-internals.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](11-socket-programming-and-event-driven-io.md) · [下一章](13-network-observation-and-packet-capture.md)
