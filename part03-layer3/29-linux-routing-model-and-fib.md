# 第 29 章 Linux 路由模型、路由表与 FIB

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已核对 IPv4 配址、路由查找与查询应答，并对照 IPv6 初始规则，范围见第 5 节。
> 软件与文档版本：iproute2 `v6.1.0`，Linux man-pages 6.20，RFC 1812、RFC 8349。
> 实验状态：未验证。以下表项与查询结果均为示意或预期结果。

## 1. 概述

给 `wan0` 配上 `192.0.2.2/24`，用 `ip -4 route show` 查看路由，可以找到一条经 `wan0` 直达 `192.0.2.0/24` 的路由。按[第 24 章](24-ipv4-addressing-and-packet-processing.md)的算法，`192.0.2.2` 和 `192.0.2.9` 都在这个前缀里。为什么本机给 `.2` 发包会走回环设备 `lo`，给 `.9` 发包才选 `wan0`？

`ip -4 route show` 默认只列主表。普通配址还会在另一张表里生成一条**只匹配本机地址的路由**。要解释一次发送，还得知道内核先查哪张表、选中什么类型的路由，以及怎样把它用于这个包。

本章以普通 IPv4 单播为例，沿用[第 7 章](../part01-fundamentals/07-iproute2-and-network-configuration.md)的配置工具和[第 14 章](../part01-fundamentals/14-packet-path-overview.md)的收发方向。[第 30 章](30-longest-prefix-match-and-nexthops.md)再比较一张表里的多条候选，[第 31 章](31-policy-routing-and-fwmark.md)讨论自定义策略如何改变查表顺序。

## 2. 从候选路由到转发决定

路由守护进程可能从两个邻居学到同一前缀，在自己的候选集合里保留两条路径，而只把优选结果安装到内核。首选撤销后，即使备用仍在，数据平面也要等相应的安装更新才能改用它。检查控制面时问“还有哪些候选”；解释正在转发的包时则问“此刻这组查找条件能从内核得到什么结果”。数据包不需要逐一向协议邻居询问路径。

| 对象 | 谁维护什么 | 能回答的问题 |
| --- | --- | --- |
| 路由信息库（Routing Information Base，RIB） | 控制平面维护候选路由、来源和选路所需的属性 | 路由软件知道哪些路径，准备采用哪条？ |
| 转发信息库（Forwarding Information Base，FIB） | Linux 内核维护可供查找的前缀、路由类型和下一跳等信息 | 在当前条件下，数据包应在本机交付、从某接口发出，还是被拒绝？ |
| 路由表（Routing Table） | 内核用表号区分多组路由。地址变化、管理员或路由软件都能改变表项 | 在指定的这张表里，哪些前缀覆盖目的地址？ |
| 路由策略数据库（Routing Policy Database，RPDB） | 内核建立初始规则，管理员或软件可配置选择条件、优先级和动作 | 对这次查找，按什么顺序尝试哪些表？ |
| 邻居表（Neighbor Table） | 邻居子系统维护接口上下一跳的链路层地址及可达状态 | 选好下一跳后，在以太网上应把帧交给谁？ |

RIB 和 FIB 描述的是职责。Linux 用多张路由表组织 FIB，`local` 和 `main` 都能参与查找。`ip route show` 能列出内核表项，无法还原路由软件保留的全部候选。即使没有运行[动态路由软件](../part04-linux-router/47-dynamic-routing-and-frr.md)，配址也能产生路由，管理员还可用 `ip route add` 直接添加路由。

## 3. 一次配址怎样影响查找

### 3.1 本机地址和直连前缀分别记录

沿用[路由查找实验](../labs/routing-lookup/README.md)步骤 A1 的条件。在全新的网络命名空间内启用 `lo`、`wan0` 和 `wan1`，内核支持 IPv4 多路由表，保留初始规则。两个出口均未绑定[虚拟路由与转发（VRF）设备](33-vrf.md)。`wan0` 只配 `192.0.2.2/24`，`wan1` 只配 `198.51.100.2/24`，此时没有默认路由。

`ip address add` 通过[路由 Netlink](../part01-fundamentals/12-netlink-fundamentals.md)请求内核添加地址。内核保存地址并通知 IPv4 路由子系统。以 `wan0` 为例，内核用完整地址 `192.0.2.2` 标识本机，用掩码 `255.255.255.0` 算出网络前缀。两者用途不同，因此生成的路由类型和作用域也不同。

| 所在表 | 目的前缀 | 路由类型及作用域 | 本例中的含义 |
| --- | --- | --- | --- |
| `local`（255） | `192.0.2.2/32` | `local`，`scope host` | 该地址属于本机，表项关联配置地址的 `wan0` |
| `main`（254） | `192.0.2.0/24` | `unicast`，`scope link` | 该前缀可经 `wan0` 直接尝试交付，无需网关 |
| `local`（255） | `192.0.2.255/32` | `broadcast`，`scope link` | 本例的子网广播地址，不参与下文的单播比较 |

表名、类型、前缀长度要分开读。`table local` 指一组表项，其中还能放广播路由。类型 `local` 指示本地交付。`/32` 只限定匹配一个地址，后面会用另一条 `/32` 把包发往链路上的其他主机。

这些表项带有内核自动配置的来源标识 `proto kernel`。在本例中删除 `wan0` 的唯一地址，内核也会撤销由它生成的本机路由和直连前缀路由。若同一接口上有多个地址共享一个前缀，就要检查剩余地址和主、次地址的关系，不能按地址数推算直连路由数。

### 3.2 按初始规则推演三次本机发送

下面是普通查表规则的**逻辑模型**。一条规则包含条件和动作。例如 `0: from all lookup local` 表示优先级为 0，匹配所有来源，动作是查询 `local` 表。优先级数值越小越早检查，表号仅用于标识路由表。初始三条规则的条件都能匹配本例的查询。前一张表没有给出决定时，才需要考虑下一条规则。

```mermaid
flowchart TD
    Q["本机输出查找"] --> L["0 · lookup local"]
    L -->|"命中 192.0.2.2/32"| H["本地交付"]
    L -->|"未命中"| M["32766 · lookup main"]
    M -->|"命中 192.0.2.0/24"| W["经 wan0 直连"]
    M -->|"未命中"| D["32767 · lookup default"]
    D -->|"表中无路由"| E["网络不可达"]
```

图中只画出下面三个目的地址用到的分支。查询都没有指定源地址、出接口或标记。

1. **发给 `192.0.2.2`。** `local` 中的 `192.0.2.2/32` 给出本地交付决定。虽然 `main` 中的 `/24` 也覆盖 `.2`，这里已经有了结果，无需把两张表里的前缀放在一起比较。
2. **发给 `192.0.2.9`。** `local` 没有对应条目。`main` 中的 `192.0.2.0/24` 是直连单播路由，出接口为 `wan0`，下一跳就是 `.9`。本例中内核选用该路由的首选源地址 `192.0.2.2`。
3. **发给 `203.0.113.200`。** 前两张表都没有覆盖这个地址的路由，最后的 `default` 表（253）也没有可用条目。规则用尽，查找以网络不可达结束。

在实验步骤 B 重查 `203.0.113.200`。此时 `main` 已有 `default via 192.0.2.1 dev wan0`，且没有更具体的路由覆盖 `.200`。查询会在 `main` 得到网关，`default` 表仍可为空。这里**目的前缀 `default` 表示 `0.0.0.0/0`，`table default` 指编号 253 的表**。

### 3.3 保留掩码，改变路由

既然接口上写着 `/24`，内核能否仅凭掩码判断 `.9` 可直达？新增地址时带上 `noprefixroute` 就能检验这个推断。该标志让内核跳过自动直连前缀路由，保留本机地址路由。本例的 `.255` 广播路由也由独立条件生成。

以下各行均在步骤 B 之前，没有其他路由覆盖 `.9` 和 `.10`。三次配置完成后，接口地址和掩码相同。

| 配置 | 查 `192.0.2.2` | 查 `192.0.2.9` | 查 `192.0.2.10` |
| --- | --- | --- | --- |
| A1 普通配址 | 本地交付 | 经 `wan0`，命中 `/24` | 经 `wan0`，命中 `/24` |
| A2 删除地址后带 `noprefixroute` 重加 | 本地交付 | 无路由 | 无路由 |
| A3 在 A2 上手工添加 `192.0.2.9/32 dev wan0 scope link` | 本地交付 | 经 `wan0`，命中单播 `/32` | 无路由 |

A1 和 A3 查 `.9` 都选 `wan0`，但 A3 新增的路由只覆盖一个地址。查 `.10` 就能区分这两种配置。若另有一条可用的默认路由，A2 中的 `.9` 也可能改走网关。判断一个地址能否直达，要核对当时实际命中的路由。

为什么 A2 要删除后重加？Linux 6.1.194 的 IPv4 [`inet_rtm_newaddr()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/devinet.c?h=v6.1.194#n956) 在匹配到已有地址的替换分支中处理度量和寿命，没有把新请求中的 `IFA_F_NOPREFIXROUTE` 复制给已有地址。因此不能靠对同一地址执行 `ip address replace` 切换这个标志。实验只在临时命名空间中修改地址。

### 3.4 区分未命中与明确拒绝

在上述普通查表规则下，表内没有可用匹配时还能继续。若一张表选中了特殊路由，能否继续取决于路由类型。

| 当前表的结果 | 对本次查找的影响 |
| --- | --- |
| 未命中，或选中 `throw` | 离开当前表，尝试后续规则。`throw` 也不会退回本表的较短前缀 |
| `local` 或可用的 `unicast` | 确定本地交付或单播路径 |
| `blackhole`、`unreachable`、`prohibit` | 分别表示静默丢弃、目的不可达、管理策略禁止。查找终止 |

例如，在 `main` 之前加一条规则查询表 100。若表 100 中没有覆盖 `.9` 的路由，下一条规则仍可让它走 `main` 的直连前缀。若表 100 选中 `blackhole 192.0.2.9/32`，即使 `main` 有直连路由也不会再试。带标记的选表与 `throw` 对照见[第 31 章](31-policy-routing-and-fwmark.md)。

### 3.5 撤掉主机路由，为什么数据会走向另一个邻居

考虑表中同时有 `203.0.113.9/32 via 192.0.2.1` 和 `203.0.113.0/24 via 192.0.2.2`，两个网关均在同一以太网出口，前序规则都继续到此表。给 `.9` 发包时，最具体的条目要求解析 `192.0.2.1`。此时两个候选共用出口设备，却给报文规定了不同的链路目的地。

只撤掉 /32，下一次独立查找仍然成功，目的 IP 和出口设备都可保持原值，改为解析 `192.0.2.2`。若第二个邻居正好未解析，撤路后的首个包可能等待 ARP。反过来，只让 `.1` 的邻居解析失败而保留可选的 /32，在这个单下一跳算例中并不等于撤销该前缀。区分 FIB 更新和链路交付失败，应同时比较命中前缀、下一跳和邻居状态。

## 4. Linux 实现概览

### 4.1 为什么同一个地址能查出两个设备

先进入目标网络命名空间，或用 `ip -n` 指定它。`ip -4 rule show` 列出 IPv4 规则，`ip -4 route show table all` 列出各表的路由。列出表项的行序不能用来推断查找顺序。IPv6 有自己的规则和路由，需另查 `ip -6 rule show` 和 `ip -6 route show table all`。

回到 A1。下表只列出预期的关键字段。`get` 后不带入接口时，内核按本机发送来选路。`fibmatch` 改变的是返回的内容，查找条件保持相同。

| 要核对什么 | 查询 | 预期读到的信息 |
| --- | --- | --- |
| 哪个接口配置了本机地址 | `ip -4 address show dev wan0` | `192.0.2.2/24` |
| 本机路由关联哪个设备 | `ip -4 route show table local` | `local 192.0.2.2`，`dev wan0`，`scope host` |
| 本机发给自己会怎么走 | `ip -4 route get 192.0.2.2` | `local`，`dev lo` |
| 这次查找依据哪条路由 | `ip -4 route get fibmatch 192.0.2.2` | `local 192.0.2.2`，`dev wan0` |
| 本机发给 `.9` 会怎么走 | `ip -4 route get 192.0.2.9` | 目的 `192.0.2.9`，`dev wan0`，`src 192.0.2.2` |
| 还有哪些目的地址受这条路由覆盖 | `ip -4 route get fibmatch 192.0.2.9` | `192.0.2.0/24`，`dev wan0`，`scope link` |

**查 `.2` 时，差别在设备。** FIB 条目记录地址所在的 `wan0`。内核拿到 `local` 类型的结果后，为这次本机发送选择当前命名空间的回环设备 `lo`。因此普通 `get` 给出 `lo`，加上 `fibmatch` 则能看到表项里的 `wan0`。真实发送时无需在 `wan0` 上解析自己的链路层地址。

**查 `.9` 时，差别在前缀。** 普通 `get` 返回针对单个目的地址的解析结果。只看到 `192.0.2.9`，无法断定有人安装了 `/32` 路由。比较 A1 和 A3 的 `fibmatch` 才能分别看到覆盖网段的路由和只覆盖 `.9` 的路由。iproute2 通常省略主机前缀的 `/32` 和普通单播的 `unicast`。

Linux 6.1.194 还有一处优化。在没有自定义 IPv4 规则时，`local` 与 `main` 可共用一棵前缀树。内核能从主表入口查到其中的本机路由，按表列举时仍根据条目所属表号分别输出。因此不能按规则条数推算访问了几棵树，也不能仅凭 `get` 没有打印 `table local` 就排除本地交付。核对归属时按表查看，判断处理方式时看路由类型。

双栈排查时要重新读取 IPv6 的规则和表。Linux 6.1.194 启用 IPv6 多路由表时，初始规则查询 `local` 和 `main`，优先级分别为 0 和 32766。IPv4 示例里的优先级 32767 规则属于 IPv4 初始配置。IPv6 的默认路由 `::/0` 可以装在 `main`，例如由[路由器通告](34-ipv6-ra-slaac-and-address-selection.md)学习或手工配置。只读取其中一个地址族的路由，无法解释另一地址族的发送结果。

### 4.2 从直连路由读到网关路由

下面给实验步骤 B 的 `/25` 补上显式的来源和首选源地址，作为字段示意。实验命令没有指定这两个属性。

```text
203.0.113.0/25 via 198.51.100.1 dev wan1 proto static src 198.51.100.2 metric 100
```

| 字段 | 在本例中的作用 |
| --- | --- |
| `203.0.113.0/25` | 覆盖目的地址 `203.0.113.0` 至 `203.0.113.127` |
| `via 198.51.100.1 dev wan1` | 在 `wan1` 上把包交给网关 `198.51.100.1`。前面的直连单播路由没有 `via` |
| `proto static` | 标明静态路由来源。IP 首部中的 TCP、UDP 等协议号不由它决定 |
| `src 198.51.100.2` | 本机发送且未指定源地址时优先使用它。匹配源地址的规则写作 `from`，转发包的源地址也不会因 `src` 而改写 |
| `metric 100` | 同一张表中，前缀相同且其他条件相当时，度量值较小者优先。它和规则优先级分别参与表内选择和查表排序 |

例如发给 `203.0.113.42`，若选中这条路由，IP 目的地址仍是 `203.0.113.42`。在普通以太网上，缺少可用邻居映射时，需要用地址解析协议（ARP）查的是 `198.51.100.1`。`ip route get` 不向目标发送探测包，查到网关也无法证明它在线。邻居解析见[第 26 章](26-arp-ndp-and-neighbors.md)。

### 4.3 查到出口后，包能否转发

换到[单跳转发实验](../labs/ipv4-forwarding/README.md)的路由器 R。A 的地址为 `192.0.2.1`，从 R 的 `r0` 一侧发来请求。R 的 `r0` 配有 `192.0.2.254/24`，`r1` 配有 `198.51.100.254/24`。B 的地址为 `198.51.100.2`。

| 在 R 上查询 | 查找的含义 | 正常条件下的预期结果 |
| --- | --- | --- |
| `ip -4 route get 198.51.100.2` | R 自己发给 B | 从 `r1` 发出，选源 `198.51.100.254` |
| `ip -4 route get 192.0.2.254 from 192.0.2.1 iif r0` | A 发给 R 的左侧地址 | 命中本机路由，进入本地接收路径 |
| `ip -4 route get 198.51.100.2 from 192.0.2.1 iif r0` | A 经 R 发给 B | 允许转发且源地址检查通过时选 `r1`，原包源地址仍为 A |

`iif`（输入接口）让内核按入站包进行路由处理。假设 R 的路由表不变，只关闭 `r0` 的 IPv4 转发。第一行本机输出仍能选到 `r1`，第二行本地接收仍可成立，第三行却会在入站路径的转发检查处失败。即使给第三行加上 `fibmatch`，也不能绕过这项检查。

转发开启时，第三行查询成功也只说明入站选路给出了出口。转发真实请求时，R 还要检查生存时间（TTL）和[出口最大传输单元（MTU）](28-fragmentation-pmtu-and-mss.md)，执行过滤策略，并在发送前取得下一跳的链路层地址。要确认同一个请求确实离开了 R，需在 `r0` 和 `r1` 两侧匹配报文。应答还得单独查回程，见[第 38 章](../part04-linux-router/38-ip-forwarding-and-return-paths.md)。

## 5. 内核源码索引

以下按 Linux 稳定树 `v6.1.194` 核对。[`struct flowi4`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/flow.h?h=v6.1.194#n64) 表达本次查找条件，[`struct fib_result`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/ip_fib.h?h=v6.1.194#n169) 记录选中的前缀、类型和下一跳等信息，[`struct rtable`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/route.h?h=v6.1.194#n60) 保存用于收发的 IPv4 路由结果。第 4 节中 `wan0` 和 `lo` 的差别就出现在从匹配结果生成输出路由的过程中。

| 要核对的问题 | 源码入口与阅读重点 |
| --- | --- |
| 表号、类型和作用域在哪里定义 | [`include/uapi/linux/rtnetlink.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/rtnetlink.h?h=v6.1.194#n254) 中的 `RT_TABLE_*`、`RTN_*`、`RT_SCOPE_*` 和 `RTM_F_FIB_MATCH` |
| 配址后哪些路由随之增删 | [`devinet.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/devinet.c?h=v6.1.194#n564) 发出地址通知。[`fib_frontend.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_frontend.c?h=v6.1.194#n1083) 中的 `fib_magic()` 选择表与作用域，`fib_add_ifaddr()`、`fib_del_ifaddr()` 分别处理增加和删除 |
| 初始规则和继续条件是什么 | [`net/ipv4/fib_rules.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_rules.c?h=v6.1.194#n396) 的 `fib_default_rules_init()` 设置优先级。对照[特殊类型的返回值](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_semantics.c?h=v6.1.194#n124)与[规则遍历](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/fib_rules.c?h=v6.1.194#n329)中的 `-EAGAIN` |
| IPv6 初始规则有哪些 | [`net/ipv6/fib6_rules.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/fib6_rules.c?h=v6.1.194#n489) 注册 IPv6 的 `local` 和 `main` 规则 |
| 逻辑表为什么可以共用前缀树 | 对照 [`fib_new_table()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_frontend.c?h=v6.1.194#n76)、[`fib_trie_table()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_trie.c?h=v6.1.194#n2401) 和 [`fib_lookup()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/ip_fib.h?h=v6.1.194#n369)。比较[查找结果](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_trie.c?h=v6.1.194#n1609)与[列举时的表号过滤](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_trie.c?h=v6.1.194#n2285) |
| `local` 在收发两个方向如何处理 | `net/ipv4/route.c` 的[输出分支](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/route.c?h=v6.1.194#n2863)选择回环设备。[入站分支](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/route.c?h=v6.1.194#n2375)区分本地交付与需要[入接口转发许可](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/inetdevice.h?h=v6.1.194#n98)的单播 |
| 两种 `get` 的差异在哪里 | [`inet_rtm_getroute()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/route.c?h=v6.1.194#n3374) 先按 `iif` 区分方向，再按请求标志选择 [`rt_fill_info()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/route.c?h=v6.1.194#n2967) 或 [`fib_dump_info()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_semantics.c?h=v6.1.194#n1814) 生成应答 |

用户空间对应 iproute2 `v6.1.0` 的 [`ip/ipaddress.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/ipaddress.c?h=v6.1.0#n1422) 和 [`ip/iproute.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iproute.c?h=v6.1.0#n1993)。前者识别 `noprefixroute`，后者的 `iproute_get()` 构造 `RTM_GETROUTE` 请求，`fibmatch` 使其带上 `RTM_F_FIB_MATCH`。接口实现和查找算法分别见[第 58 章](../part05-kernel-networking/58-netlink-and-rtnetlink-internals.md)和[第 68 章](../part05-kernel-networking/68-fib-and-ip-forwarding-internals.md)。

## 6. 基础实验

两组实验均**未验证**。只在自有或授权的隔离 Linux 环境运行，搭建、操作和清理见各实验页。

1. [IPv4 路由查找实验](../labs/routing-lookup/README.md)使用两个 Dummy 虚拟接口。整块执行脚本，先对照 A1 中 `.2` 的两个设备字段，再记录 `.9` 在 A1、A2、A3 和恢复后的匹配前缀或错误。**预期结果**依次为 `/24`、网络不可达、单播 `/32`、`/24`。这些变化都不需要 `.9` 上有设备应答。
2. [双栈转发与故障定位实验](../labs/dual-stack-routing/README.md)步骤 A 复用单跳实验中的两次 IPv4 入站查询，步骤 B 在 R 两侧抓包。按源、目的、回显标识符和序号配对 ICMP 回显请求。**预期结果**为发给 R 的请求只在 `r0` 收到，发给 B 的同一请求在 `r0` 和 `r1` 都能看到，TTL 从 8 减到 7。

## 7. 本章小结

`wan0` 的地址产生了两个不同的单播查找结果。`.2` 命中本机路由，发给自己时走 `lo`。`.9` 依靠直连前缀走 `wan0`，抑制这条前缀路由后，接口掩码本身不能提供出口。查问题时用 `show` 核对已安装的路由，用 `get fibmatch` 找到匹配前缀，用普通 `get` 看该方向的解析结果，最后在实际链路上确认报文。

## 8. TODO

- [ ] 在基线环境记录 A1 中 `.2` 的设备、路由类型和表名显示方式，核对 A2、A3 与恢复后的表项和查询结果。
- [ ] 在单跳拓扑对照第 4.3 节三次查询与双侧抓包，单独验证关闭入接口转发时的差异。

## 9. 参考资料

- [RFC 8349 第 5.2 节](https://www.rfc-editor.org/rfc/rfc8349.html#section-5.2) 定义路由管理模型中的 RIB。[RFC 1812 第 5.2.3 节](https://www.rfc-editor.org/rfc/rfc1812.html#section-5.2.3)和[第 5.2.4.3 节](https://www.rfc-editor.org/rfc/rfc1812.html#section-5.2.4.3)分别说明 IPv4 路由器的本地交付判断与下一跳选择。
- iproute2 `v6.1.0` 的 [ip-address(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-address.8.in?h=v6.1.0#n265)、[ip-rule(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-rule.8?h=v6.1.0#n110) 和 [ip-route(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0#n1224) 涵盖配址标志、初始规则和单次查询。
- Linux man-pages 6.20 的 [network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html) 说明路由表的隔离范围。

2026-12-15 复核。范围见[内核资料](../references/kernel.md)、[协议资料](../references/rfcs.md)和[项目资料](../references/projects.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](28-fragmentation-pmtu-and-mss.md) · [下一章](30-longest-prefix-match-and-nexthops.md)
