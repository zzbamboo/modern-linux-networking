# 第 29 章 Linux 路由模型、路由表与 FIB

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`，RFC 1812、RFC 8349。
> 实验状态：未验证。

## 1. 概述

给 `wan0` 配置 `192.0.2.2/24` 后，`192.0.2.2` 和 `192.0.2.9` 都落在同一个前缀里。为什么发给前者的数据留在本机，发给后者的数据却要从 `wan0` 发出？

关键在于区分**本机拥有的地址**与**接口可以直达的网段**。本章用普通 IPv4 单播解释一次路由查找能给出哪些结果。[第 30 章](30-longest-prefix-match-and-nexthops.md)讨论一张表内的选择，[第 31 章](31-policy-routing-and-fwmark.md)讨论多张表的查询顺序。

## 2. 基本概念

| 对象 | 回答的问题 |
| --- | --- |
| 路由信息库（Routing Information Base，RIB） | 控制平面知道哪些候选路由，它们来自哪里，哪些应当采用？ |
| 转发信息库（Forwarding Information Base，FIB） | 给定一次查找的条件，当前安装的路由能给出什么处理决定？ |
| 路由表（Routing Table） | 本次在哪一组路由中查找目标前缀？Linux 用表号区分不同的表 |
| 路由策略数据库（Routing Policy Database，RPDB） | 哪些查找条件触发哪些动作，按什么顺序尝试？ |
| 邻居表（Neighbor Table） | 已选定链路和下一跳之后，在以太网上应把帧交给哪个链路层地址？ |

RIB 和 FIB 描述不同职责。例如动态路由软件可以保留多条候选路径，把选中的路由安装到 Linux。`ip route show` 展示内核中的路由，无法据此还原路由软件收到的全部候选。直接用 `ip route add` 配置静态路由也无需运行动态路由软件。相关协议与软件见[第 47 章](../part04-linux-router/47-dynamic-routing-and-frr.md)。

## 3. 工作原理

### 3.1 从配置到一次查找

```mermaid
flowchart TD
    A[接口地址变化] --> F[内核中的路由表]
    B[管理员或路由软件] --> F
    C[目的地址及其他查找条件] --> R[按策略规则选择表]
    R --> Q[在指定表中查找]
    F --> Q
    Q -->|本地地址| L[本地交付]
    Q -->|普通单播| N[确定出接口与下一跳]
    Q -->|明确拒绝或丢弃| E[结束查找]
    Q -->|无结果且还有规则| R
```

这是配置与查找的概念图。配置变化会改变可查的路由，实际查找还取决于网络命名空间、地址族和输入条件。若所有适用规则都未给出路由，目的地不可达。收到的包即使查到单播出口，能否转发还取决于转发开关和过滤策略，见[第 38 章](../part04-linux-router/38-ip-forwarding-and-return-paths.md)。

### 3.2 一次配址，两个查找结果

设接口已启用，使用普通 IPv4 地址配置，保留初始策略规则。通常可从两张表分别看到以下信息。

| 逻辑表 | 与示例相关的条目 | 用途 |
| --- | --- | --- |
| `local`（255） | 类型为 `local` 的 `192.0.2.2/32` | 识别本机地址。该表还可包含广播路由 |
| `main`（254） | `192.0.2.0/24 dev wan0 scope link` | 表示该前缀可通过此链路直接到达 |
| `default`（253） | 初始通常为空 | 在默认规则顺序中排在 `main` 之后 |

查 `192.0.2.2` 时，先查的 `local` 表已经确定本地交付。查 `192.0.2.9` 时，`local` 没有匹配项，随后 `main` 的直连前缀给出 `wan0`。这两次查找都无需配置默认网关。配址时使用 `noprefixroute` 可以阻止自动创建相应的前缀路由。

注意 `default` 的两种用法。`table default` 指编号 253 的表。路由的目的前缀写成 `default` 则代表 IPv4 的 `0.0.0.0/0`，完全可以放在 `main` 表中。

上表描述的是逻辑上的查询顺序。在 Linux 6.1.194 中，没有自定义 IPv4 规则时，`local` 与 `main` 可以共用底层前缀树。因此一次查询的逻辑步骤与实际访问的树的数量可能不同。

## 4. Linux 实现概览

### 4.1 读懂路由的各个字段

以下为配置示意，省略的字段不表示实测值。

```text
203.0.113.0/25 via 198.51.100.1 dev wan1 proto static src 198.51.100.2 metric 100
```

| 字段 | 如何解释 |
| --- | --- |
| `203.0.113.0/25` | 路由覆盖的目的地址范围 |
| `via`、`dev` | 下一跳网关及出接口。直连单播路由通常只需指定出接口 |
| `proto static` | 路由来源标识。与 IP 首部中的 TCP、UDP 等协议号分开理解 |
| `src` | 本机发包时的首选源地址。它不匹配来包源地址，也不会改写转发包的源地址 |
| `metric` | 路由度量值，在同前缀且其他条件相当时参与选择 |

路由还带有类型。普通单播 `unicast` 可以给出下一跳，`local` 指示本地交付。`blackhole` 静默丢弃，`unreachable` 表示不可达，`prohibit` 表示管理策略禁止。后三种都是明确的失败决定。允许继续查其他表的 `throw` 见[第 31 章](31-policy-routing-and-fwmark.md)。

### 4.2 列出配置与复现查找

在目标网络命名空间内使用 iproute2。只查看 `ip -4 route show` 通常只会看到 `main` 表。

| 查询 | 适合核对的内容 |
| --- | --- |
| `ip -4 rule show` | 规则顺序及其引用的表 |
| `ip -4 route show table all` | 各表中的现有路由。输出行序不代表规则执行顺序 |
| `ip -4 route get 192.0.2.9` | 给定目的地址的解析结果，例如出接口和选择的源地址 |
| `ip -4 route get fibmatch 192.0.2.9` | 产生该结果的 FIB 条目，例如 `192.0.2.0/24` |

一次 `get` 只向内核请求查找，不会向目标发送探测包。对本机地址，表项里的设备可指明地址配置在哪个接口上，本机发送查询则可能显示回环设备 `lo`。判断时先看路由类型。排查 IPv6 时应分别用 `ip -6 rule show` 和 `ip -6 route show table all` 核对该地址族的实际配置。

## 5. 内核源码索引

Linux 稳定树 `v6.1.194` 的阅读范围如下。控制接口和表内算法可分别衔接[第 58 章](../part05-kernel-networking/58-netlink-and-rtnetlink-internals.md)与[第 68 章](../part05-kernel-networking/68-fib-and-ip-forwarding-internals.md)。

| 源码 | 阅读重点 |
| --- | --- |
| [`include/uapi/linux/rtnetlink.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/rtnetlink.h?h=v6.1.194) | 表号 `RT_TABLE_LOCAL`、`RT_TABLE_MAIN`、`RT_TABLE_DEFAULT` 和路由类型 `RTN_LOCAL`、`RTN_UNICAST` |
| [`net/ipv4/fib_frontend.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_frontend.c?h=v6.1.194) | `fib_add_ifaddr()` 对本机地址路由和直连前缀路由的不同处理 |
| [`include/net/ip_fib.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/ip_fib.h?h=v6.1.194) 与 [`net/ipv4/fib_trie.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_trie.c?h=v6.1.194) | 对照 `fib_lookup()` 的自定义规则分支与 `fib_trie_table()` 的共享存储，结合 `fib_new_table()` 阅读 |
| [`net/ipv4/route.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/route.c?h=v6.1.194) | `inet_rtm_getroute()` 处理单次查询，区分解析结果与 `RTM_F_FIB_MATCH` 请求 |

用户空间对应 iproute2 `v6.1.0` 的 [`ip/iproute.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iproute.c?h=v6.1.0)。`iproute_get()` 构造 `RTM_GETROUTE` 请求，`fibmatch` 改变请求的标志。

## 6. 基础实验

运行[IPv4 路由查找实验](../labs/routing-lookup/README.md)，重点观察步骤 A。先从两张表中分别找出 `192.0.2.2` 和 `192.0.2.0/24`，再比较本机与同网段其他地址的查询。

**预期结果**为 `.2` 本地交付，`.9` 命中直连前缀。即使没有任何设备回应 `.9`，仍能得到路由结果。环境、完整操作与清理方式见实验页。验证状态为**未验证**。

再用[双栈转发与故障定位实验](../labs/dual-stack-routing/README.md)步骤 A、B 检查真实入站方向。在 R 上，两次 IPv4 查询的源地址都是 `192.0.2.1`，入接口都是 `r0`。目的为 `192.0.2.254` 时预期由 R 本地处理，改为 `198.51.100.2` 时预期选 `r1`。将结果与右侧抓包对照，就能区分查找决定与实际发包。该实验也未验证。

## 7. 本章小结

先确定在哪个命名空间、哪个地址族查找，再看规则和表项。`show` 用于列出已有配置，`get` 用于复现一次决定，`fibmatch` 帮助把这次决定对应到具体前缀。

## 8. TODO

- [ ] 在基线环境记录步骤 A 中本机路由和解析结果的设备字段。
- [ ] 在隔离环境对比使用 `noprefixroute` 前后的两张表。

## 9. 参考资料

- [RFC 8349 第 5.2 节](https://www.rfc-editor.org/rfc/rfc8349.html#section-5.2) 与 [RFC 1812 第 5.2.4.3 节](https://www.rfc-editor.org/rfc/rfc1812.html#section-5.2.4.3) 分别说明 RIB 模型与 IPv4 下一跳选择。
- iproute2 `v6.1.0` 的 [ip-route(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0) 和 [ip-address(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-address.8.in?h=v6.1.0) 说明查询模式与配址选项。
- [network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html) 说明路由表的隔离范围。

查阅日期为 2026-12-14。核对范围见[内核资料](../references/kernel.md)和[项目资料](../references/projects.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](28-fragmentation-pmtu-and-mss.md) · [下一章](30-longest-prefix-match-and-nexthops.md)
