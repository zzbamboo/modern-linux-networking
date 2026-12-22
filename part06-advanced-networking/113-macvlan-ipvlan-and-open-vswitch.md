# 第 113 章 Macvlan、IPvlan 与 Open vSwitch

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`，Open vSwitch `v3.3.0`，内核路径取 Linux 稳定树。
> 实验状态：未验证。

## 1. 概述

宿主机只有一个物理端口，却要接入多个隔离工作负载。上游允许学习多少个 MAC 地址？工作负载需要二层广播吗？是否需要按多字段流表执行动作？这三个条件会把设计引向不同的实现。本章比较 Macvlan、IPvlan，并说明 OVS 的两层规则视图。

## 2. 为什么需要这些虚拟多接口方案

把多个工作负载接到同一个物理口，本质是「复用一个下层接口」并为每个端点提供独立视图。Macvlan 用不同 MAC 区分端点，IPvlan 用三层地址区分，OVS 则用流表提供更丰富的动作。三者对上游和广播的假设不同，选错会导致「端口正常但只有一端通」或「自动发现失效」。

## 3. 复用一个下层接口

| 方式 | 收发依据 | 上游与本机约束 |
| --- | --- | --- |
| Macvlan | 子接口通常使用独立 MAC，按目的 MAC 分派 | 上游需接受多个 MAC |
| IPvlan L2 | 共享下层二层身份，用三层地址区分端点 | 可处理广播与组播，检查上游邻居学习 |
| IPvlan L3 | 由父侧网络栈参与路由，子口不收发普通广播、组播 | 上游须有到子网的路由 |
| IPvlan L3S | 在三层模式基础上提供对称的跟踪路径 | 核对编译支持及连接跟踪所在的命名空间 |

Linux 的 `macvlan_handle_frame()` 与 `ipvlan_handle_frame()` 是比较接收分派的入口。共享父接口不会自动把这些子接口放进[第 16 章](../part02-layer2/16-linux-bridge.md)的 Linux Bridge。

## 4. Open vSwitch 的两层规则视图

开放虚拟交换机（OVS）可连接虚拟端口、物理口和隧道。以 Linux 内核数据路径为例，`ovs_dp_process_packet()` 根据流键查表：命中时执行动作，未命中时通过 `ovs_dp_upcall()` 交给用户空间，用户空间按逻辑规则处理并可安装供后续包使用的数据路径流。

逻辑流表可能涉及多表与优先级，数据路径里则可缓存按掩码匹配的结果，两边条目数量和计数不要求相等。用户空间数据路径或硬件卸载另查实际执行者。

### 同样的两个 IP，三套不同的控制状态

两个工作负载接在同一物理接口下。用 Macvlan 二层模式时，上游可以为两个 IP 学到不同 MAC，若只准一个源 MAC，物理口链路正常也可能只通过其中一端；换成 IPvlan L2 后，两端共享下层 MAC，接收侧按三层地址区分；改用 IPvlan L3 时，还需上游明确知道子网经宿主机可到达，普通邻居广播不会按 L2 模式转交。

用 OVS 时，一个来自新流的包可以先在内核数据路径查找，未命中再由用户空间根据逻辑规则决定动作并尝试安装缓存，第二个相同流的包可以直接命中数据路径。调整 OpenFlow 规则后，用户空间的重新验证可更新数据路径。

## 5. 局限

- **上游 MAC 限制**：上游只允许一个源 MAC 时，Macvlan 部分端点会失效。
- **广播依赖**：IPvlan L3 不收发普通广播/组播，依赖广播的自动发现受限。
- **OVS 两层视图**：逻辑流表与 datapath 条目数不能直接相减，需记录入口、掩码、动作和时间窗。

## 6. 基础验证

在已分别建立 Macvlan 和 IPvlan 的两组隔离节点上，用 `ip -d link show` 记下父子关系和模式，再从上游用 `ip neigh show` 对照两个工作负载的地址。**预期结果**为二层模式下 Macvlan 的不同地址可对应不同 MAC，IPvlan 可共享一个 MAC。本实验未运行。

## 7. 本章小结

Macvlan 和 IPvlan 的关键差别在于下层如何区分端点。OVS 还需区分用户策略和实际执行的数据路径流。

## 8. TODO

- [ ] 补充上游只允许一个源 MAC 时的两组抓包，并对照 OVS 首次未命中与后续命中。

## 9. 参考资料

- 项目与工具 · [`ip-link.8.in`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0)、[`ip-neighbour.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-neighbour.8?h=v6.1.0)、[Open vSwitch v3.3.0 的内核数据路径](https://github.com/openvswitch/ovs/blob/v3.3.0/Documentation/topics/datapath.rst)。
- Linux `v6.1.194` · [`drivers/net/macvlan.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/macvlan.c?h=v6.1.194#n445)、[`drivers/net/ipvlan/ipvlan_core.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ipvlan/ipvlan_core.c?h=v6.1.194#n767)、[`Documentation/networking/ipvlan.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/ipvlan.rst?h=v6.1.194)、[`net/openvswitch/datapath.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/openvswitch/datapath.c?h=v6.1.194#n224)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](112-container-networking-and-cni.md) · [下一章](114-virtio-vhost-and-sriov.md)
