# 第 14 章 数据包本地收发与转发路径概览

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已核对普通 IPv4 本地收发、路由分流与 TTL 检查。
> 软件与文档版本：iproute2 `v6.1.0`、iputils 与 tcpdump 在线手册，RFC 792、RFC 1812。
> 实验状态：未验证。

## 1. 概述

A 通过路由器 R 访问 B。A 分别给 R 和 B 发送一个 IPv4 包，两个以太网帧的目的 MAC 都可以是 R 的入接口地址。R 为什么会把一个包留在本地处理，却把另一个包送到下一条链路？

[第 2 章](02-network-models-and-encapsulation.md)区分了当前链路上的接收者与 IP 目的地址。本章站在 R 的位置，跟踪报文在**本地接收、本地发送和 IP 转发**之间如何分流，再用[第 13 章](13-network-observation-and-packet-capture.md)的观察方法检验判断。

## 2. 基本概念

本章从处理节点所在的网络命名空间解释普通 IPv4 单播。在 R 收到的帧中，目的 MAC 可以是 R，而目的 IP 可以是 R 或 B。以下两条路径均先经过同一个入接口，再由路由结果分开。先假设没有网桥、隧道、NAT 或快速转发；末尾再把普通透明网桥作为改变处理角色的对照。

| 路径 | 报文从哪里来 | 本节点做什么 |
| --- | --- | --- |
| 本地接收（Local Input） | 经设备进入，在本机交付 | 分派给本机协议处理，符合条件的数据可进入 Socket |
| 本地发送（Local Output） | 由本机应用或内核协议生成 | 为新包选择路径，交给相应出口 |
| IP 转发（Forwarding） | 经设备进入，要送往其他节点 | 在允许转发时处理原包，按下一跳重新组织链路封装 |

同一个包在不同节点上可以有不同的路径分类。A 发往 B 的请求，在 A 属于本地发送，在 R 属于转发，在 B 属于本地接收。B 的应答要独立分析。

## 3. 工作原理

### 3.1 路由决定在哪里分流

下图是常规 IPv4 路径的概念图，包含 Netfilter 的五个典型处理位置。为突出主干，省略了丢弃、分片、重新选路和回环重新入栈等分支。

```mermaid
flowchart TD
    I["入接口接收"] --> P["PREROUTING"] --> R{"入站路由结果"}
    R -->|本地| L["INPUT"] --> S["本地协议处理与交付"]
    R -->|允许转发的单播| F["转发检查与 TTL 递减"] --> H["FORWARD"]
    A["本机应用或内核生成"] --> Q["初始路由选择"] --> O["OUTPUT"]
    H --> T["POSTROUTING"]
    O --> T
    T --> N["下一跳与链路封装"] --> D["出接口发送"]
```

图中的英文名称表示内核可挂接处理逻辑的位置（Hook）。经过某个位置不代表系统一定安装了对应的过滤规则。没有适用路由、转发被禁止或策略拒绝时，报文可能提前结束。详细规则见[第 39 章](../part04-linux-router/39-netfilter-packet-path.md)。

### 3.2 给 R 的请求与 R 的应答

A 把 Echo 请求发给 R 的左侧地址 `192.0.2.254`。R 接收后，入站路由判定目的地址属于本机，经 `INPUT` 进入本地协议处理。若允许应答，内核的网际控制报文协议（ICMP）处理逻辑生成 Echo Reply。

应答以 A 为目的地址，重新选路，经 `OUTPUT` 和 `POSTROUTING` 发出。虽然请求和应答都出现在 R 的左侧接口，它们是两个方向的两个包。这个过程不需要 R 帮其他节点转发，也不需要用户程序监听 TCP 端口。

对普通 TCP/UDP 包，本地接收还要经过相应的传输层处理和 Socket 匹配。目的地址属于本机，并不保证目标端口存在，更不能证明应用读到了数据。

### 3.3 经 R 转发给 B 的请求

A 把目的 IP 写成 B 的 `198.51.100.2`，路由指向网关 `192.0.2.254`，所以第一跳仍把帧交给 R。R 查到通往 B 的出口，在转发被允许、寿命和长度等检查通过时，将包从右侧发出。

| 对照同一个 Echo 请求 | R 左侧入站 | R 右侧出站 |
| --- | --- | --- |
| 以太网源 → 目的 | A → R 左端口 | R 右端口 → B |
| IPv4 源 → 目的 | `192.0.2.1 → 198.51.100.2` | `192.0.2.1 → 198.51.100.2` |
| 生存时间（Time to Live，TTL） | 假设为 8 | 预期为 7，IPv4 首部校验和相应更新 |
| ICMP 类型、标识符、序号 | Echo Request 及本次取值 | 仍是同一次请求，便于关联两侧记录 |

[RFC 1812 第 5.3.1 节](https://www.rfc-editor.org/rfc/rfc1812.html#section-5.3.1)要求转发时将 TTL 至少减 1。Linux 6.1.194 的普通 IPv4 转发路径在此减 1。若入站 TTL 已为 1，R 不能继续转发，通常会向源端返回 ICMP 超时差错。发给 R 自己的包不执行这一步转发递减。

### 3.4 只改变请求的初始 TTL

保留原拓扑和路由，只把 A 的请求 TTL 从 8 改为 1。目的为 R 的包到达第一个节点就已到达终点，仍可由 R 本地回应。目的为 B 的包在 R 上还要继续转发，TTL 检查会在 `FORWARD` 之前结束该请求。允许发送差错时，R 会向 A 新发一个 ICMP Time Exceeded，内含原报文的部分内容，便于识别触发差错的请求。这个差错走本地输出路径。可对照[双栈实验的跳数步骤](../labs/dual-stack-routing/README.md#c-让请求在-r-耗尽跳数)和[第 27 章](../part03-layer3/27-icmp-and-icmpv6.md)。

| TTL 为 1 的请求 | R 的左侧 | R 的右侧 |
| --- | --- | --- |
| A 发给 R | 入站为 Echo Request，预期出站为 Echo Reply | 无对应报文 |
| A 发给 B | 入站为 Echo Request，预期出站为 Time Exceeded | 无对应请求 |

若把转发关闭，发给 R 的请求仍可本地交付，发给 B 的请求会在入站选路时受入接口的转发开关限制。此时应先查转发状态。单凭右侧没有请求，无法区分选路被拒绝和通过选路后的 TTL 耗尽。

### 3.5 同一个请求在桥和路由器上怎样留下不同证据

在无 NAT、无隧道的拓扑中，把两个网段经 R 相连。对齐两侧 Echo 标识符、序号及载荷，若请求在左侧的目的 MAC 是 R、右侧源 MAC 是 R 的出口且 TTL 少 1，可把两份记录解释为一次 IP 转发。右侧的下一跳邻居由 R 自己解析，左侧主机无需知道 B 的 MAC。

若把拓扑改成同一个 VLAN 中的普通透明网桥，两端在同一子网直接解析对方。桥在两个端口间传递这份单播，普通桥接没有递减 IP TTL 的步骤，目的 MAC 仍是 B。此时抓到了两个位置并不等于经过两跳 IP 路由。最后再检查网桥自身地址的流量，它可以在桥设备处本地交付，同一台机器因此会同时呈现桥接和端点两种证据。

## 4. Linux 实现概览

排查转发问题时，首先确定本次查询是在模拟本机发送还是接口入站。下列命令参数对应本章实验的 R。

| 查询 | 问题 |
| --- | --- |
| `ip -n mln-router -4 route get 198.51.100.2` | R 自己发往 B 会使用什么路径？ |
| `ip -n mln-router -4 route get 198.51.100.2 from 192.0.2.1 iif r0` | 以 A 为源、从 `r0` 进入的包，入站查找如何处理？ |
| `ip -n mln-router -4 neigh show dev r1` | 在 R 的右侧，能否找到下一跳 B 的邻居项？ |
| `ip -n mln-right -4 route get 192.0.2.1` | B 自己生成发往 A 的应答，会使用哪条回程？ |
| `ip -n mln-router -4 route get 192.0.2.1 from 198.51.100.2 iif r1` | R 收到从右侧过来的应答后，会使用哪个出接口？ |

`iif` 指定入接口。两次查询即使选中同一出口，也不能替代真实流量验证。还要查 R 所在空间的 `net.ipv4.ip_forward`、相关接口转发设置、过滤策略和 B 返回 A 的路由。开启转发不会自动为 B 补上回程路由。参见[第 29 章](../part03-layer3/29-linux-routing-model-and-fib.md)和[第 38 章](../part04-linux-router/38-ip-forwarding-and-return-paths.md)。

还要区分三种看起来都是“一侧进、另一侧出”的处理方式。

- 普通二层网桥按链路层信息转发帧，不消耗一次 IP 路由跳的 TTL。入口见[第 15 章](../part02-layer2/15-ethernet-and-layer2-forwarding.md)。
- IP 路由器转发原来的 IP 包，不需要为经过的 TCP 流在本机建立两条应用连接。
- 终止入站 TCP 连接并新建出站连接的代理涉及本地接收和本地发送。两条连接各有自己的序号和传输状态，见[第 82 章](../part06-advanced-networking/82-proxy-architecture-and-tls.md)。

## 5. 内核源码索引

以下入口按 Linux 稳定树 `v6.1.194` 核对，只列图中关键分支。批量接收、设备排队与驱动处理见[第 61 章](../part05-kernel-networking/61-packet-receive-path.md)和[第 62 章](../part05-kernel-networking/62-packet-transmit-path.md)。

| 入口 | 核对点 |
| --- | --- |
| [`ip_input.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_input.c?h=v6.1.194)、[`route.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/route.c?h=v6.1.194#n2391) | `ip_rcv()` 的预路由位置，入站查找分别处理 `RTN_LOCAL` 和需要检查入口转发设置的单播转发分支 |
| [`icmp.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/icmp.c?h=v6.1.194) | `icmp_echo()` 检查应答条件，`icmp_reply()` 为回复选择路径 |
| [`ip_forward.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_forward.c?h=v6.1.194)、[`include/net/ip.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/ip.h?h=v6.1.194) | TTL 检查、`ip_decrease_ttl()` 更新校验和及 TTL、`NF_INET_FORWARD` 位置 |
| [`ip_output.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_output.c?h=v6.1.194) | `__ip_local_out()`、`ip_output()` 的本地输出和后路由位置，`ip_finish_output2()` 的邻居输出 |
| [`devinet.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/devinet.c?h=v6.1.194) | 网络命名空间内的 `ip_forward` 参数以及 `inet_forward_change()` 对接口转发设置的影响 |

## 6. 基础实验

按[IPv4 本地交付与单跳转发实验](../labs/ipv4-forwarding/README.md)建立 A、R、B 三个命名空间。仅在实验节点 R 开启 IPv4 转发，同时观察其左右两个接口。先从 A 访问 R，再访问 B。

**预期结果**是第一组请求和应答只出现在左侧。第二组请求在两侧都能找到，IP 地址保持不变，链路地址变化，TTL 从 8 减至 7。用同一个请求的标识符与序号对照，不能用 A 收到的应答 TTL 替代右侧请求 TTL。

**未验证**。若只能看到去程，按实验说明从 B 向 A 检查返回路径。停止两处抓包后，只删除本次创建的三个命名空间。

## 7. 本章小结

先确定观察节点，再判断包是本机生成、交给本机，还是由本机转发。下一跳的 MAC 解释帧为什么到了这里，入站路由结果解释 IP 包将去哪里。用两处抓包关联同一个包，再单独验证回程。

## 8. TODO

- [ ] 在基线环境记录两组请求的双侧抓包，对照目的 MAC、TTL、ICMP 标识符与回程路由。

## 9. 参考资料

- [RFC 792](https://www.rfc-editor.org/rfc/rfc792.html)、[RFC 1812](https://www.rfc-editor.org/rfc/rfc1812.html)，分别用于 Echo 报文关联和 IPv4 转发要求。
- Linux `v6.1.194` [IP Sysctl](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/ip-sysctl.rst?h=v6.1.194)、iproute2 `v6.1.0` [ip-route(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0)。
- 2026-12-18 补核入接口转发开关、TTL 检查和差错回复。统一索引见[协议资料](../references/rfcs.md)和[内核资料](../references/kernel.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](13-network-observation-and-packet-capture.md) · [下一章](../part02-layer2/15-ethernet-and-layer2-forwarding.md)
