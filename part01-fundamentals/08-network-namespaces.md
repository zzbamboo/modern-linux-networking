# 第 8 章 网络命名空间与隔离实验

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已核对命名空间切换与 Socket 归属。
> 软件与文档版本：iproute2 `v6.1.0`，Linux man-pages 在线手册。
> 实验状态：未验证。

## 1. 概述

在一台虚拟机上运行客户端和服务端，如果把两个地址都配在同一个网络环境里，通信可能直接在本机交付。怎样让请求确实从一个接口发出，在另一个节点按入站包处理？

[第 5 章](05-network-lab-environment.md)采用两个网络命名空间模拟两台主机。本章从进程的视角解释这两个节点如何各自拥有网络状态，以及它们为什么还能通信。

## 2. 基本概念

网络命名空间（Network Namespace，简称 netns）为一组网络资源划分独立的可见范围。两个进程可以共享一个网络命名空间，同一个内核也可以同时维护许多网络命名空间。

| 资源 | 在两个命名空间中的表现 |
| --- | --- |
| 网络设备与地址 | 各有自己的回环设备 `lo`，允许出现相同的接口名、接口索引和地址 |
| 路由、策略规则与邻居 | 相同目的地址可能得到不同的出口，邻居解析结果各自维护 |
| TCP/UDP 端口 | 两边可以各自监听本空间的 `127.0.0.1:39004`，访问回环地址只会到达当前空间 |
| 过滤及参数 | 防火墙规则和部分 `/proc/sys/net/` 参数随空间隔离，具体参数需单独核对 |
| 其他系统资源 | 单独划分网络空间不会给每个节点启动一份内核，也不会自动隔离进程号、文件和用户身份 |

设备在同一时刻归属一个网络命名空间。两个空间能够交换数据，需要安排连接它们的路径。实验将一对虚拟以太网设备（Veth）的两端各放一边，不移动虚拟机的管理接口。隔离范围见 [network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html)。

## 3. 工作原理

### 3.1 进程、名称与引用

通常子进程继承创建者的网络命名空间。`unshare(CLONE_NEWNET)` 可让调用线程进入新建的网络命名空间，`setns(fd, CLONE_NEWNET)` 可借助文件描述符（File Descriptor，FD）让调用线程加入已有空间。针对网络命名空间，`setns()` 检查其所属的用户命名空间以及调用者自身用户命名空间中的 `CAP_SYS_ADMIN`。见 [setns(2)](https://man7.org/linux/man-pages/man2/setns.2.html)。

`ip netns add mln-a` 除了创建空间，还会把命名空间引用绑定挂载到约定的运行目录，通常可见为 `/var/run/netns/mln-a`。借助这个名字，后续命令可以再次进入同一空间。名字、进程和内核对象的寿命可以不同。

- `ip netns list` 枚举命名入口。没有命名入口的空间仍可能被进程使用。
- 网络命名空间是线程属性。`/proc/<PID>/ns/net` 可查看线程组组长的网络命名空间；若应用的工作线程分别执行过 `setns()`，应对照 `/proc/<PID>/task/<TID>/ns/net`。观察线程当前归属之后，还要确认被使用的 Socket 创建于哪个空间。[proc_pid_task(5)](https://man7.org/linux/man-pages/man5/proc_pid_task.5.html)
- `ip netns delete mln-a` 移除名称。仍在其中的进程、打开的命名空间 FD 或其他绑定挂载都可能延长其寿命。

[命名空间手册](https://man7.org/linux/man-pages/man7/namespaces.7.html)说明了这些引用的作用。实验应先停止进程，再删除名称，避免失去方便的管理入口。

### 3.2 一个地址，两种视角

下面是同一目的地址在直连拓扑中的概念图。箭头表示查找结果和通信方向。

```mermaid
flowchart LR
    A["mln-a 查询 192.0.2.2"] --> V["mln-a0 发往对端"]
    V -->|Veth| P["mln-b0 接收"]
    P --> B["mln-b 本地交付"]
    Q["mln-b 查询自己的 192.0.2.2"] --> B
```

A 的本地路由表只标识它自己的 `192.0.2.1`，发往 `.2` 时使用 `192.0.2.0/24` 直连路由，经 Veth 到达 B。B 的入站查找命中本地地址 `192.0.2.2`，进入本地协议处理。从 B 自己访问 `.2` 同样命中本地地址，会选择回环路径。两个节点直接相连，整个过程无需第三个节点转发。

### 3.3 切换线程之后，已有 Socket 在哪里

假设程序在 A 中打开一个 IPv4 Socket，随后让当前线程进入 B，再打开第二个 Socket。第一个 Socket 仍属于 A，通过它发出的数据继续使用 A 的网络环境。第二个 Socket 才关联 B 的接口、路由与端口空间。同理，用 Netlink 查询或订阅某个空间时，应先进入目标空间，再打开相应的 Socket。

这也解释了为什么 `ip netns pids` 与实际资源寿命有时不同。进程即使已离开 A，只要仍持有 A 中创建的用户 Socket，Socket 对网络命名空间的引用就可能继续保留 A。在排查时，接口和 Socket 的归属应结合对象创建位置，线程当前所在空间只是其中一项证据。

### 3.4 同名地址为什么有时相通，有时相互独立

在两个各自独立的命名空间中，都可在 `lo` 配置 `192.0.2.8/32` 并让一个服务监听同一端口。A 中创建的客户端访问该地址时，A 的本地路由先认出它属于本机，随后在 A 的端点集合里匹配服务。即便 A、B 之间另有一对 Veth，这次流量也未使用它，B 的同名服务不会收到请求。

若实验目标是让 A 访问 B，需为 B 选择从 A 看来确实需要经过链路的目的地址，并在 B 检查服务绑定范围。先对照两个空间各自的路由查询和监听列表，再观察 Veth 两端。这样的对照同时验证了查路作用域和端点作用域，也能解释只移动接口却沿用原有客户端 Socket 时得到的意外结果。

## 4. Linux 实现概览

| 操作 | 适用场景 |
| --- | --- |
| `ip -n mln-a link show` | 让本次 `ip` 在 A 查询接口，当前终端的 Shell 仍留在原空间 |
| `ip netns exec mln-b ss -lnt` | 在 B 运行其他程序，检查 B 的 TCP 监听端点 |
| `ip netns pids mln-b` | 查找以 B 为主要网络命名空间的进程，供清理前核对 |
| `ip netns monitor` | 观察命名入口的增删，空间内的地址、路由事件则用[第 12 章](12-netlink-fundamentals.md)的 `ip monitor` |

`ip netns exec` 还会为运行的命令准备挂载视图，可把 `/etc/netns/名称/` 下的配置文件映射到通常的位置。例如可以单独提供 `resolv.conf`。这是 iproute2 的用户空间约定，单独切换网络命名空间不会生成一套新的 DNS 配置。

`ip netns pids` 的空结果也无法排除其他进程持有该空间的 FD。若创建或进入失败，先核对 `CONFIG_NET_NS`、执行权限、挂载限制以及名称冲突，见 [ip-netns(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-netns.8.in?h=v6.1.0)。

## 5. 源码索引

| 项目与入口 | 已核对的内容 |
| --- | --- |
| Linux `v6.1.194` [`include/net/net_namespace.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/net_namespace.h?h=v6.1.194) | `struct net` 保存设备链表、回环设备引用和 IPv4 等子系统状态 |
| Linux `v6.1.194` [`net/core/net_namespace.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/net_namespace.c?h=v6.1.194) | `copy_net_ns()` 区分共享与新建，`setup_net()` 和 `cleanup_net()` 分别涉及初始化和清理，`netns_install()` 更换调用线程的网络命名空间引用 |
| Linux `v6.1.194` [`net/socket.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/socket.c?h=v6.1.194)、[`net/core/sock.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/sock.c?h=v6.1.194#n2110) | `sock_create()` 使用调用线程当前的网络命名空间，`sk_alloc()` 设置协议对象的归属并为用户 Socket 获取网络命名空间引用 |
| iproute2 `v6.1.0` [`ip/ipnetns.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/ipnetns.c?h=v6.1.0)、[`lib/namespace.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/lib/namespace.c?h=v6.1.0) | 命名入口的创建、绑定挂载、`netns_switch()` 切换和配置文件映射 |

## 6. 基础实验

在自有或授权的隔离 Linux 虚拟机中，完成[基础网络隔离实验](../labs/network-basics/README.md)的“搭建与直连验证”。另需 `readlink` 和已挂载的 `/proc`。保持两个节点同时存在，在管理终端执行以下查询。

```sh
for ns in mln-a mln-b; do
    printf '%s\n' "$ns"
    sudo ip netns exec "$ns" readlink /proc/self/ns/net
    sudo ip -n "$ns" -br link show
    sudo ip -n "$ns" -4 route get 192.0.2.2
done
```

**预期结果**是两次 `readlink` 的标识不同。两边都有 `lo`，各只能看到本端的 Veth 设备。A 选择 `mln-a0` 到达 B，B 的查询显示 `local`。不要预设标识的具体数值。若两边都显示本地交付，先核查命令位置和各自的地址列表。

进一步运行共用实验的 TCP 服务端，在 A、B 分别查监听列表。仅 B 应有该示例的监听端点。完成后按实验说明停止程序、核对进程并删除自建空间。**未验证**。

## 7. 本章小结

命名空间决定程序能看到哪一组接口、路由和端口。排查时先确认程序所在的空间，再看该空间的网络配置。清理时区分删除名称与释放最后一个引用。

## 8. TODO

- [ ] 记录两个节点的实际命名空间标识、查找差异及服务端退出前后的进程列表。

## 9. 参考资料

- [namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html)、[network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html)、[veth(4)](https://man7.org/linux/man-pages/man4/veth.4.html)。
- 2026-12-18 补核切换权限与 Socket 的生命周期。版本与核对范围见[系统接口资料](../references/kernel.md)和[项目资料](../references/projects.md)。内核初始化细节见[第 54 章](../part05-kernel-networking/54-network-initialization-and-netns.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](07-iproute2-and-network-configuration.md) · [下一章](09-veth-dummy-loopback.md)
