# 第 70 章 UDP 与 IP 组播内核实现

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Python 3.9 系列文档，Linux 实际解释器版本待记录。
> 实验状态：Linux 实验未验证。

## 1. 概述

两个进程在同一空间、同一 UDP 端口加入同一个组，只发送一次数据报，两个进程都能收到吗？要先判断 IP 层是否向本机交付，再看用户数据报协议（UDP）怎样筛选和复制给本地套接字。

## 2. 单播查找与组播分发

IPv4 普通发送从 `udp_sendmsg()` 处理目的端点、选路与数据组装，`udp_send_skb()` 准备 UDP 首部和校验和。若使用已连接的 UDP 套接字，可复用默认对端，内核仍按数据报处理。

接收端 `udp_rcv()` 进入 `__udp4_lib_rcv()`，检查首部和长度、初始化校验和处理。已有早期分用结果时可直接使用。需要重新选择时有两条常见分支。

| 输入 | 如何选接收者 | 分发结果 |
| --- | --- | --- |
| 普通单播 | `__udp4_lib_lookup_skb()` 根据地址、端口和设备等条件查找 | 选出一个合适端点后尝试入队 |
| 组播或广播 | `__udp4_lib_mcast_deliver()` 查找符合本地端口、绑定条件等要求的 Socket，组播还要考虑成员和源过滤 | 原 skb 留给首个匹配者，对额外匹配者尝试克隆；各副本能否进入目标 Socket 的接收队列还要分别判断 |

各套接字有独立接收内存限制，一个接收者入队失败不必然影响其他接收者。`udp_recvmsg()` 从套接字读取数据报。[第 56 章](56-skbuff-page-pool-and-memory.md)解释了为何多份元数据可以共用载荷。

## 3. 哪些表决定组播去向

1. `IP_ADD_MEMBERSHIP` 经 `ip_mc_join_group()` 建立套接字成员关系，并更新接口级成员。成员协议 IGMP 负责 IPv4 主机报告。IPv6 的套接字加入可从 `ipv6_sock_mc_join()` 阅读，接收分发另见 `__udp6_lib_mcast_deliver()`。
2. 本地 UDP 匹配还要看端口、绑定地址、设备、对端及源过滤。Linux IPv4 的 `mc_all` 默认置位。`ip_mc_sf_allow()` 找不到该套接字的匹配成员时会参考它，因此不能断言所有未显式加组的通配绑定套接字都收不到包。
3. [第 21 章](../part02-layer2/21-multicast-snooping-and-mdb.md)的桥组播数据库决定二层端口复制。[第 35 章](../part03-layer3/35-ip-multicast-routing.md)的组播路由缓存供 `ip_mr_input()` 和 `ip_mr_forward()` 等跨接口路径使用。本机成功加组不会自动建立组播路由。

### 一次本机发送经过两次分发选择

取下面的 `239.1.2.3:39070`。发送端指定出口为 A 的直连接口，并启用本机组播回送。`ip_mc_output()` 可以先克隆一份进入本机回送，再检查原包的 TTL。TTL 为 0 时，原包停止外发。回送副本进入本地输入后，UDP 才依据各套接字的绑定和接收条件分发。

同一命名空间内，显式加入成员的套接字按自己的源过滤状态判断。在组已经由其他套接字加入并由 IP 层交付的前提下，未加组的通配绑定者若保持 `IP_MULTICAST_ALL=1`，仍可能匹配。关闭该选项后，没有匹配成员的套接字会被 `ip_mc_sf_allow()` 拒绝。因而“这个接口收到组流量”和“某个进程有资格收这份数据报”需要分别核对。

### 同一份组播可以只在一个进程里出现缺号

假设两个 UDP Socket 都符合端口、入接口、组和源过滤条件。IP 层只需向本机提交一份组播数据，UDP 的分发逻辑为多个匹配者准备接收表示。每个 Socket 都有自己的接收内存和排队结果。若 A 持续读取，而 B 长时间不读，B 的队列可能因容量而拒绝后续数据，A 却仍可正常推进。

因此，“链路上只发一次”“两个订阅者都符合条件”“每个进程都成功读到”是三个独立判断。用带连续序号的数据报核对时，可在主机入口按包计数，在两个应用分别按序号记账。若只有 B 缺号，优先核对 B 的接收队列、读取速度和套接字级丢弃，再考虑公共入站路径。[Linux `v6.1.194` 的 UDP 组播分发](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/udp.c?h=v6.1.194#n2373)

## 4. 内核源码索引与参考资料

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`ip_mc_output()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_output.c?h=v6.1.194#n359)、[`ip_mc_sf_allow()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/igmp.c?h=v6.1.194#n2661)、[`IP_MULTICAST_ALL` 定义](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/in.h?h=v6.1.194#n163) | 先做本机回送再检查 TTL，按各套接字成员状态过滤 |
| [`net/ipv4/udp.c` 第 2476 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/udp.c?h=v6.1.194#n2476)、[`net/ipv4/udp.c` 第 2339 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/udp.c?h=v6.1.194#n2339)、[`net/ipv6/udp.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/udp.c?h=v6.1.194#n920) | 长度检查、端点筛选、克隆与接收队列 |
| [`net/ipv4/ip_sockglue.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_sockglue.c?h=v6.1.194#n1210)、[`net/ipv4/igmp.c` 第 2187 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/igmp.c?h=v6.1.194#n2187)、[`net/ipv6/mcast.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/mcast.c?h=v6.1.194#n172) | 套接字加入及接口成员维护 |
| [`net/ipv4/af_inet.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/af_inet.c?h=v6.1.194#n358)、[`net/ipv4/igmp.c` 第 2661 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/igmp.c?h=v6.1.194#n2661) | IPv4 默认组播接收范围和源过滤 |
| [`net/ipv4/ip_output.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_output.c?h=v6.1.194#n359)、[`net/ipv4/ipmr.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ipmr.c?h=v6.1.194#n2123) | 本地组播回送和独立的路由转发路径 |

示例接口见 Python 3.9 [socket](https://docs.python.org/3.9/library/socket.html) 与 [ExitStack](https://docs.python.org/3.9/library/contextlib.html#contextlib.ExitStack)。

## 5. 基础验证

只需[基础网络隔离实验](../labs/network-basics/README.md)的直连拓扑。确认 A 的 UDP 39070 端口空闲。在 A 内建立四个独立接收者，对照显式加组、采用默认接收选项及只允许本套接字所加组的情况。先确认 `mln-a0` 已启用并具有 `192.0.2.1`，命名空间中没有其他测试流量。

```sh
sudo ip netns exec mln-a python3 - <<'PY'
import socket
from contextlib import ExitStack

group, port = "239.1.2.3", 39070
interface = socket.inet_aton("192.0.2.1")
membership = socket.inet_aton(group) + interface
# Python 可能未导出此常量。49 来自本章所引的 Linux UAPI。
multicast_all = getattr(socket, "IP_MULTICAST_ALL", 49)
cases = (
    ("joined-a", True, False),
    ("joined-b", True, True),
    ("default-without-join", False, False),
    ("restricted-without-join", False, True),
)
with ExitStack() as stack:
    receivers = []
    for label, joined, restricted in cases:
        rx = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
        rx.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        rx.bind(("", port))
        if restricted:
            rx.setsockopt(socket.IPPROTO_IP, multicast_all, 0)
        if joined:
            rx.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, membership)
        rx.settimeout(2)
        receivers.append((label, rx, joined or not restricted))
    tx = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
    tx.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, interface)
    tx.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
    tx.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 0)
    tx.sendto(b"one-datagram", (group, port))
    for label, rx, expected_data in receivers:
        try:
            payload, peer = rx.recvfrom(128)
        except socket.timeout:
            if expected_data:
                raise
            print(label, "no datagram")
            continue
        if not expected_data or payload != b"one-datagram":
            raise ValueError((label, peer, payload))
        print(label, peer, payload)
PY
```

**预期结果**为两个已加组者和采用默认选项的未加组者都读到相同源端点和载荷。关闭 `IP_MULTICAST_ALL` 且未加组的接收者超时。前三个接收者已有结果后，第四个超时才有对照意义。TTL 设为 0，实验范围为本机回送。若应当收包的接收者超时，先查接口、成员、绑定、过滤策略和回送选项。退出上下文会关闭套接字，随后按原实验清理。

## 6. 本章小结

把接口是否为成员、哪个套接字可收、是否跨接口转发分成三个问题。每一项都需要自己的证据。

## 7. TODO

- [ ] 在目标 Linux 上运行四个接收者的回送对照，另行比较带源过滤的组成员。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](69-tcp-stack-and-congestion-control-internals.md) · [下一章](71-netfilter-and-nf-tables-internals.md)
