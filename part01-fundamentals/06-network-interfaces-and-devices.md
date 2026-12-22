# 第 6 章 网络接口、链路状态与设备模型

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已核对第 5 节所列设备与链路状态入口。
> 软件与文档版本：Linux 6.1 系列网络设备文档及在线 iproute2、ethtool 手册；实验工具版本待记录。
> 实验状态：未验证；接口状态与计数器变化均为预期现象。

## 1. 概述

关闭一对 Veth 的 B 端后，A 的接口仍然存在，`ip link` 也仍可能显示 `<UP>`，但 A 已经无法访问 B。理解这种现象，要分别追踪接口对象、管理员的启用设置、设备报告的载波和网络层配置。这个模型也适用于物理端口、回环、VLAN、Bridge 和隧道等接口，具体的状态来源由设备类型决定。

本章建立接口身份、链路状态和设备模型的基本认识。配置管理在[第 7 章](07-iproute2-and-network-configuration.md)展开，网络设备生命周期与驱动实现在[第 55 章](../part05-kernel-networking/55-net-device-lifecycle.md)及[第 59 章](../part05-kernel-networking/59-network-driver-dma-and-rings.md)展开。

## 2. 基本概念

| 概念 | 含义与边界 |
| --- | --- |
| 物理网卡（Network Interface Card，NIC） | 硬件设备，可能含多个端口或提供多个逻辑接口，不能与接口数量一一对应 |
| 网络设备（Network Device） | Linux 统一表示物理和虚拟网络接口的对象，核心抽象是 `struct net_device` |
| 接口名 | 如 `lo`、`enp1s0`；在同一网络命名空间内区分接口，可被重命名 |
| 接口索引（ifindex） | 内核用于标识接口的数字；需连同网络命名空间理解，删除后可能复用 |
| MAC 地址 | Ethernet 等链路使用的地址，可以被配置；不适合作为所有接口的永久身份 |
| 最大传输单元（Maximum Transmission Unit，MTU） | 设备承载的网络层包大小限制；Ethernet MTU 通常不包含其链路首部和 FCS |
| 下层与主设备 | VLAN 的承载接口、Bridge/Bond 的主从关系等不同设备关系，不能只看接口名推断 |

网络命名空间划分接口可见范围。两个命名空间可以各自有 `lo` 和同名接口；仅凭名字或数字索引不能跨命名空间识别对象。地址和路由属于更高层配置，查询接口与查询地址应分别进行，见 [network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html)和 [ip-address(8)](https://man7.org/linux/man-pages/man8/ip-address.8.html)。

## 3. 工作原理

### 3.1 从应用到设备的抽象关系

```mermaid
flowchart TB
    A[应用与 Socket] --> P[协议处理与出接口选择]
    P --> N[网络设备抽象：net_device]
    N --> H[物理网卡驱动与硬件]
    N --> V[虚拟设备实现]
    V --> L[其他接口、对端或用户空间]
```

这是职责关系图，不是逐包调用图。虚拟设备还可能继续进入其他设备或协议处理，不一定经过物理网卡。IP 地址不等于驱动对象，驱动也不负责独立完成全部地址、路由和应用配置。

| 类型 | 数据去向或用途 | 状态判断时的注意点 |
| --- | --- | --- |
| 物理 Ethernet 接口 | 由驱动与硬件收发链路帧 | 链路通常涉及 MAC、PHY、线缆或光模块等，具体依平台而定 |
| Loopback | 供本机协议栈回环通信 | 没有外部线缆；`state UNKNOWN` 不能直接解释为故障 |
| Veth | 一端发送的数据交给成对的另一端 | 两端管理状态共同影响链路状态 |
| VLAN | 在承载接口上表示特定 VLAN 的逻辑接口 | 依赖下层接口，逻辑 MTU 与标签开销需结合封装理解 |
| Bridge / Bond | 分别组织交换端口或聚合链路 | 主设备与端口都有各自状态，关系不等于 VLAN 的上下层关系 |
| TUN/TAP 与隧道 | 连接用户空间或封装后的传送路径 | 接口存在不代表用户进程、隧道对端或底层路径已经可用 |

虚拟设备的详细机制在后续专题说明。本章只用 Veth 演示状态观察，成对链路规则依据 [veth(4)](https://man7.org/linux/man-pages/man4/veth.4.html)。

### 3.2 管理状态、下层状态与运行状态

`ip link` 输出中的 `<UP,...>` 标志与 `state UP` 不是同一字段。Linux 区分管理员的启用意愿、驱动报告的下层状态以及综合得到的运行状态，见 [Linux 6.1 Operational States](https://docs.kernel.org/6.1/networking/operstates.html)。

| 信息 | 含义 | 不能据此证明 |
| --- | --- | --- |
| `IFF_UP`，常显示为 `<UP>` | 管理状态已启用，如执行 `ip link set ... up` | 下层链路或业务可达 |
| `IFF_LOWER_UP`，常显示为 `<LOWER_UP>` | 驱动/设备实现报告下层可用，即载波（carrier）状态 | IP 地址、路由、认证和远端服务全部正常 |
| `IFF_DORMANT` | 等待外部事件，如链路认证完成 | 单靠线缆连接即可开始传送业务 |
| `IFLA_OPERSTATE`，显示为 `state ...` | 综合下层状态与策略的运行状态 | 端到端可达性 |
| `IFF_RUNNING` | 为兼容接口保留的标志，对应运行状态为 `UP` 或 `UNKNOWN` | 某应用正在发送数据 |

常见运行状态包括 `DOWN`、`LOWERLAYERDOWN`、`DORMANT`、`UP`、`UNKNOWN`，另有测试等状态。`UNKNOWN` 表示未提供明确的运行状态，仍可能可以传送数据；上层设备可能因下层不可用显示 `LOWERLAYERDOWN`。具体设备如何报告状态，需要结合其实现判断。

物理接口有 carrier 只说明其下层状态，不能证明跨网段路由或 TCP 握手成功。反过来，仅配置 IP 地址也不会自动修复 carrier。排查时应依次查看管理状态、下层状态、地址、邻居与路由，再看传输层和应用。

### 3.3 从关闭 B 到 A 的状态变化

在直连拓扑中，关闭 B 会清除 B 的管理启用状态。Veth 的关闭操作还会让两端设备失去 carrier。A 的管理设置没有被改动，因而可以同时观测到 `<UP>` 和 `carrier=0`。反过来，重新启用 B 时，如果 A 仍处于管理启用状态，Veth 会为两端重新报告载波。

载波变化通过链路事件处理更新运行状态。Linux 6.1.194 在处理管理启用的设备时，还会根据载波激活或停用设备发送队列。因此，链路通知、状态字段和一次查询的采样时刻可能有差异。报告时保留 `IFF_UP`、`IFF_LOWER_UP` 与 `state` 三项，并使用恢复后的 Echo 应答确认路径。

如果两端都有载波，但修改了 B 的 IPv4 地址，A 的管理和下层状态可以维持原样。此时应从地址、路由和地址解析验证请求去向。这两类故障在应用侧都可能表现为超时，链路快照和邻居项提供不同的定位证据。

### 3.4 接口身份、关系与计数器

`ip -d link show` 用于查看接口类型及详细属性，`ip -s link show` 查看收发统计。输出中的 `master` 表示主设备关系；接口名后的 `@...` 则可能表示下层接口或 Veth 对端关联，需结合设备类型、ifindex 和命名空间解释，不把它一律当作 Bridge 主设备。

计数器适合比较同一观察点在操作前后的变化。RX/TX 表示相对当前接口的方向；Veth 一端 TX 和另一端 RX 可以帮助理解交接，但后台协议报文和统计口径可能使数值无法简单逐项相等。标准接口统计与驱动定义统计也不能混用，见 [Linux 6.1 Interface statistics](https://docs.kernel.org/6.1/networking/statistics.html)。

### 3.5 换一块同名设备后，哪一段统计还能比较

管理员先读到 `lab0` 的接收包数为 900，稍后读到 40。这个变化不足以计算丢包率。若管理员在两次读取之间将原接口改名，设备仍是同一个对象。若删除 Veth 后重新创建同名接口，第二个读数属于新设备，旧的对端、配置和计数不能自动接续。名字只帮助人在当前视图中找到对象。

采样时同时记下网络命名空间、接口索引、名字和采样时刻，结合链路增删通知划分统计区间。同一设备只经历启停时，再结合载波、队列和下层设备判断停流发生在哪一步；跨过注销和重建时则从新基线开始。接口索引也可能被重新分配，脱离命名空间和生命周期单独保存一个整数仍会混淆对象。见[第 55 章](../part05-kernel-networking/55-net-device-lifecycle.md)。

## 4. Linux 实现概览

| 查询入口 | 用途 |
| --- | --- |
| `ip link` | 名称、索引、标志、MTU、主从及类型信息 |
| `ip address` | 分别查看接口上的 IPv4/IPv6 地址，避免把链路状态当成地址配置 |
| `ip monitor link` | 观察后续链路变更事件；完整当前状态仍需先查询快照 |
| `/sys/class/net/` | 查询网络设备导出的属性；并非所有设备都有物理总线或驱动关联 |
| `ethtool <接口>` | 在支持的设备上查询速率、双工、链路检测等 |
| `ethtool -i <接口>`、`ethtool -k <接口>` | 分别查询驱动信息与卸载特性；结果取决于驱动与设备支持 |

本章实验中的详细查询命令统一放在[基础网络隔离实验](../labs/network-basics/README.md)。若只观察专用 VM 的物理或虚拟网卡，可先用 `ip link` 确定真实名称，再替换下列示例变量：

```sh
dev=enp1s0
ip -d -s link show dev "$dev"
ip address show dev "$dev"
cat "/sys/class/net/$dev/ifindex"
cat "/sys/class/net/$dev/operstate"
ethtool "$dev"
ethtool -i "$dev"
ethtool -k "$dev"
```

这些是只读查询，字段与权限要求以实际设备和工具版本为准。虚拟设备未实现某个 ethtool 查询而返回“不支持”，不能直接判定接口故障；VM 中看到的驱动、速率和卸载信息也不代表宿主机物理端口。命令参考 [ip-link(8)](https://man7.org/linux/man-pages/man8/ip-link.8.html)与 [ethtool(8)](https://man7.org/linux/man-pages/man8/ethtool.8.html)。

设备对象的注册、启停与注销是不同操作：`ip link set ... down` 不等于删除对象，也不保证清除全部地址；虚拟设备的删除会销毁相应对象及关联资源。生命周期的系列文档见 [Network Devices, the Kernel, and You](https://docs.kernel.org/6.1/networking/netdevices.html)，具体锁、回调和对象释放规则留待指定版本源码分析。

## 5. 内核源码索引

按 Linux `v6.1.194` 发布包核对以下入口，2026-12-18 补核第 3.3 节的状态变化和队列处理。

| 入口 | 已核对的对象与机制 |
| --- | --- |
| [`include/linux/netdevice.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/netdevice.h?h=v6.1.194#n2042) | `struct net_device` 表示设备，`struct net_device_ops` 定义操作表，`netif_carrier_ok()` 查询载波状态 |
| [`include/uapi/linux/if.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/if.h?h=v6.1.194#n85) | `IFF_UP`、`IFF_LOWER_UP` 等接口标志和 `IF_OPER_*` 运行状态枚举 |
| [`net/core/dev.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n8666) | `dev_get_flags()` 组合导出的标志。注册看 `register_netdevice()`，启停看 `dev_open()` 和 `dev_close()`。通用收发入口包括 `netif_receive_skb()`、`__dev_queue_xmit()` |
| [`net/core/link_watch.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/link_watch.c?h=v6.1.194#n148) | `linkwatch_do_dev()` 调用 `rfc2863_policy()` 更新运行状态。默认状态计算见 `default_operstate()` |
| [`drivers/net/veth.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/veth.c?h=v6.1.194#n1321) | `veth_open()` 和 `veth_close()` 根据两端状态报告载波 |

## 6. 基础实验

复用[基础网络隔离实验](../labs/network-basics/README.md)的“接口状态观察”：查询两个 Veth 端点，关闭其中一端，再比较另一端的管理状态、carrier 与运行状态，最后恢复。

预期结果是：被关闭端不再处于管理启用状态；另一端即使仍有 `<UP>`，下层状态也会受到影响。接口对象和配置的 IPv4 地址仍可查询，但 Echo 测试预期失败。恢复两端后再检查连通性，不能只以某个状态字段判定恢复成功。

验证状态：**未验证**。该实验展示虚拟设备状态依赖，不模拟真实网卡的自动协商、PHY、线缆或交换机故障。操作与清理范围仅限实验专属接口和命名空间。

## 7. 本章小结

`UP` 表示管理员请求启用设备，载波的来源则取决于设备类型。Veth 的 B 端停止工作时，A 的对象和地址仍可能存在，但数据已不能经这对接口交付。排查时先在相应命名空间认准设备实例，再比较管理状态、下层链路和实际收发。跨过删除重建的计数应另起基线。

## 8. TODO

- [ ] 在基线环境完成 Veth 状态实验，记录状态字段与事件顺序的实际差异。
- [x] 核对 Linux `v6.1.194` 的设备模型、接口标志和运行状态处理入口。
- [ ] 对照[虚拟机网卡](../part06-advanced-networking/114-virtio-vhost-and-sriov.md)、[PHY 链路管理](../part07-embedded-router/126-phylib-phylink-and-link-management.md)与 [DSA 端口](../part07-embedded-router/127-dsa-and-bridge-vlan-integration.md)，记录各自的状态来源。
- [ ] 结合[第 63 章](../part05-kernel-networking/63-segmentation-and-checksum-offloads.md)和[第 118 章](../part06-advanced-networking/118-network-observability.md)，对照分段聚合前后的抓包和接口计数。

## 9. 参考资料

- [Linux 6.1 Operational States](https://docs.kernel.org/6.1/networking/operstates.html)：管理、下层与运行状态。
- [Linux 6.1 Network Devices](https://docs.kernel.org/6.1/networking/netdevices.html)、[Interface statistics](https://docs.kernel.org/6.1/networking/statistics.html)：设备生命周期概念与统计入口。
- [ip-link(8)](https://man7.org/linux/man-pages/man8/ip-link.8.html)、[ip-address(8)](https://man7.org/linux/man-pages/man8/ip-address.8.html)、[ethtool(8)](https://man7.org/linux/man-pages/man8/ethtool.8.html)：用户空间查询接口。
- [veth(4)](https://man7.org/linux/man-pages/man4/veth.4.html)、[network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html)：实验设备与隔离范围。

系列文档与工具手册于 2026-12-11 查阅，设备与链路状态源码入口于 2026-12-15 核对。实验安装版本待记录，统一索引见[内核与系统接口资料](../references/kernel.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](05-network-lab-environment.md) · [下一章](07-iproute2-and-network-configuration.md)
