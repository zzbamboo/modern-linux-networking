# 第 8 章 网络命名空间与隔离实验

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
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

通常子进程继承创建者的网络命名空间。`unshare(CLONE_NEWNET)` 可让调用者进入新建的网络命名空间，`setns()` 可借助文件描述符（File Descriptor，FD）加入已有空间。两种操作都受权限限制。

`ip netns add mln-a` 除了创建空间，还会把命名空间引用绑定挂载到约定的运行目录，通常可见为 `/var/run/netns/mln-a`。借助这个名字，后续命令可以再次进入同一空间。名字、进程和内核对象的寿命可以不同。

- `ip netns list` 枚举命名入口。没有命名入口的空间仍可能被进程使用。
- `/proc/<PID>/ns/net` 指向进程所属的网络命名空间。比较同一时刻的命名空间标识，可以检查两个进程是否处在同一个网络环境。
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

A 只拥有 `192.0.2.1/24`，要去 `.2` 就经 Veth 直达 B。B 拥有 `192.0.2.2/24`，从 B 自己访问 `.2` 可在本地完成。两个节点直接相连，不需要第三个节点做 IP 转发。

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
| Linux `v6.1.194` [`net/core/net_namespace.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/net_namespace.c?h=v6.1.194) | `copy_net_ns()` 区分共享与新建，`setup_net()` 和 `cleanup_net()` 分别涉及初始化和清理 |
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
- 2026-12-14 查阅。版本与核对范围见[系统接口资料](../references/kernel.md)和[项目资料](../references/projects.md)。内核初始化细节见[第 54 章](../part05-kernel-networking/54-network-initialization-and-netns.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](07-iproute2-and-network-configuration.md) · [下一章](09-veth-dummy-loopback.md)
