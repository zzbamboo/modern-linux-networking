# 第 32 章 ECMP、多路径路由与转发对称性

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已核对 IPv4 散列、权重、邻居状态与反向查找，并对照 IPv6 默认散列字段。
> 软件与文档版本：iproute2 `v6.1.0`，Linux `v6.1.194` 的 IP 参数文档，RFC 2992。
> 实验状态：未验证。

## 1. 概述

两个出口权重相同，下载一个大文件却只看到其中一条链路忙。要解释这个现象，先确认内核在分配什么。按流散列可以让同一条 TCP 连接的报文尽量走同一路径，即使这条连接占去了大部分字节。

## 2. 基本概念

等价多路径（Equal-Cost Multi-Path，ECMP）为同一目的提供多个等价下一跳。Linux 还允许给多路径成员设置不同权重。下面只讨论普通 IPv4 单播和路由内直接列出的 `nexthop`。

| 选择问题 | 本例中的决定因素 |
| --- | --- |
| 先查哪张表 | [策略规则](31-policy-routing-and-fwmark.md)的匹配条件与优先级 |
| 表内哪条路由胜出 | [最长前缀及度量](30-longest-prefix-match-and-nexthops.md)等条件 |
| 选中多路径路由后用哪个成员 | 可用下一跳、散列输入和相对权重 |
| 回包走哪里 | 对端及沿途路由器各自的反向查找 |

同前缀但度量不同的两条路由表达优先顺序。普通 ECMP 则在同一次路由选择中有多个合格下一跳，按散列与成员权重选择其一。先用 `ip -4 route show` 看多个下一跳是否属于同一条路由，再变动散列的输入做对照；只数机器上有几个默认网关，并不能判断这一包会不会参加分流。

## 3. 工作原理

### 3.1 固定地址对，更换源端口

设 `203.0.113.192/27` 有两个等权下一跳，分别为 `wan0` 上的 `192.0.2.1` 和 `wan1` 上的 `198.51.100.1`。下面两个查询都命中这条路由。

| 流 | 源 | 目的 | 协议 |
| --- | --- | --- | --- |
| 甲 | `192.0.2.2:41000` | `203.0.113.200:443` | TCP |
| 乙 | `192.0.2.2:41001` | `203.0.113.200:443` | TCP |

`net.ipv4.fib_multipath_hash_policy` 控制散列字段。对本例的普通、未分片 TCP 查询，默认值 0 使用三层地址，两条流的输入相同。值 1 考虑地址、协议和端口，甲乙有机会分到不同路径。不同输入仍可能落到同一成员。值 2 可考虑内层三层信息，值 3 按 `fib_multipath_hash_fields` 指定字段。

IPv6 有自己的 `net.ipv6.fib_multipath_hash_policy`。在基线的普通 IPv6 路径中，策略 0 的键还会考虑流标签和协议，端口仍不在该策略的键里。验证 IPv6 时，不能把只固定源、目的地址的 IPv4 对照直接当成同样的输入条件。

### 3.2 权重只决定散列空间的份额

假设把散列结果归一化到 0 至 1 之间。两条可用路径权重为 1 和 3 时，可以用前 1/4 与后 3/4 两段来理解选择。即使大量不同流的散列分布均匀，四条流也未必恰好按 1 与 3 分开，更无法从流数推出字节占比。

例如四个散列值为 `0.10、0.20、0.30、0.80`。等权时前三条走第一条路径，改为权重 1 和 3 后，只有前两条留在第一条路径。网关撤销、权重调整和流量增长会在出口计数器上造成不同现象。应先看路由成员是否发生变化，再统计有代表性的多条流和字节数。

在输入、成员和散列条件不变时，同一流通常稳定地命中一个成员。撤销下一跳或改变权重会移动分界，已有流也可能改道。邻居状态参与选择的开关 `fib_multipath_use_neigh` 只利用已有邻居信息，不能检测网关之后的链路是否畅通。对本章这种路由内直接列出的下一跳，缺少邻居缓存时仍可选中该成员，随后再触发解析。已有 `STALE` 条目也仍属于可用映射。

### 3.3 正向稳定与双向对称是两个问题

假设请求从 R 的 `wan0` 发出，回包却从 `wan1` 进入。对端可能有不同的路由策略、下一跳集合和故障状态。即使两端都按流选择，也无法保证原路返回。

不对称路径本身可以工作。若两个方向经过不同的状态防火墙，或者入站源地址校验不接受回包入口，就可能出现单向故障。应在两侧分别记录原始地址对、入口、出口、标记和连接状态。

### 3.4 换一条成员链路时，哪些流会受影响

设两个下一跳分担流量，且每条路径只认识自己网关上的 NAT 状态。一次 TCP 连接因散列选中左侧，左侧网关为此分配外部端口。右侧故障而移除，已在左侧的这条连接有机会继续工作；反过来若左侧故障，即便重算后能从右侧把 IP 包发出，新的网关也未必拥有原来的映射，远端自然无法把它视作原连接的后续数据。

由此可分开测量两件事。故障后新连接选出可用成员，说明下一跳集合收敛；故障前建立的连接仍能双向传输，才说明后续路径还保有必要的状态。仅把权重从 1 改成 2 也会改变部分流的选择机会，不能用修改后的总字节比例倒推出某条旧流一定迁移。选路粒度见[第 46 章](../part04-linux-router/46-multi-wan-and-failover.md)的连接绑定。

## 4. Linux 实现概览

- 查看 `ip -4 rule show` 和命中表，再用普通 `ip -4 route get` 提供 `from`、`ipproto`、`sport`、`dport`。只给目的地址可能无法复现业务流。
- 反向路径过滤（`rp_filter`）按源地址查反向路径。0 关闭这项校验，1 为严格模式，2 为宽松模式。严格模式要考虑反向路由是否包含来包设备，多路径时不能仅凭另一次 `get` 选出了不同成员就判定必然丢包。
- 核对 `net.ipv4.conf.all.rp_filter` 和入接口的同名参数，实际取较大值。`src_valid_mark` 决定反查是否带入包标记，也要合并查看 `all` 与接口值。先查清双向选路意图，再判断参数是否相符。

## 5. 内核源码索引

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`net/ipv4/route.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/route.c?h=v6.1.194) | `inet_rtm_getroute_build_skb()` 构造查询所需的模拟首部，`fib_multipath_hash()` 按策略选择字段 |
| [`net/ipv6/route.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/route.c?h=v6.1.194#n2480) | `rt6_multipath_hash()` 的 IPv6 地址、流标签、协议和端口选择 |
| [`net/ipv4/fib_semantics.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_semantics.c?h=v6.1.194) | `fib_rebalance()` 根据累计权重设置边界，`fib_select_multipath()` 选择成员。独立下一跳对象另有分支 |
| [`net/ipv4/fib_frontend.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_frontend.c?h=v6.1.194) | `__fib_validate_source()` 读取反查标记条件并通过 `fib_info_nh_uses_dev()` 检查设备匹配 |

## 6. 基础实验

执行[IPv4 路由查找实验](../labs/routing-lookup/README.md)，重点看步骤 D。该步骤只在新建的命名空间内调整散列策略，结束时由实验统一清理。比较重复源端口与不同源端口，记录每次的 `via` 和 `dev`。

**预期结果**为策略 0 下改端口不改变本例的出口。策略 1 下可能出现两个出口，同一策略内重复相同输入应得到相同结果。Dummy 接口无法验证真实链路负载或回程。验证状态为**未验证**。

## 7. 本章小结

用同一条路由的成员列表确认多路径配置，用一组受控查询检验散列字段，再用双向抓包判断是否真的对称。

## 8. TODO

- [ ] 在有两个真实下一跳的隔离拓扑中记录成员撤销前后的流向及回程入口。

## 9. 参考资料

- [RFC 2992](https://www.rfc-editor.org/rfc/rfc2992.html) 分析按散列区间选择成员及成员变化的影响。
- Linux `v6.1.194` 的[IP 参数说明](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/ip-sysctl.rst?h=v6.1.194)和 iproute2 `v6.1.0` 的 [ip-route(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0)、[`ip/iproute.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iproute.c?h=v6.1.0) 分别说明多路径参数、权重及查找字段。

2026-12-14 初查，2026-12-21 复核。核对范围见[内核资料](../references/kernel.md)、[协议资料](../references/rfcs.md)和[项目资料](../references/projects.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](31-policy-routing-and-fwmark.md) · [下一章](33-vrf.md)
