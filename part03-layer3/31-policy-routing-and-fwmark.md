# 第 31 章 策略路由、多路由表与 fwmark

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已核对规则匹配、查表回退、标记传递和 IPv4 输出重新选路。
> 软件与文档版本：iproute2 `v6.1.0`，nftables `v1.0.6`。
> 实验状态：未验证。

## 1. 概述

[第 30 章](30-longest-prefix-match-and-nexthops.md)中，`203.0.113.70` 在 `main` 表命中 `203.0.113.64/26`，经 `wan0` 发送。现在希望一部分流量改走 `wan1`，同时保留这条 `/26` 路由。

一种做法是给这部分流量加标记，让它先查另一张表。只要先查的表给出可采用的默认路由，查找就会结束。`main` 表中的 `/26` 依然存在，这次却没有机会参与比较。

## 2. 基本概念

策略路由（Policy Routing）把查找分为两层。路由策略数据库（RPDB）先根据源、目的、标记或接口等条件选择一个动作；动作若为查表，该表才按目的前缀选候选。于是较早规则的一条默认路由可能先于主表的具体路由给出结果。下面把共用实验中的一条 IPv4 规则拆成条件和动作。

```text
priority 1000  fwmark 0x1/0xff  lookup 100
```

| 部分 | 含义 |
| --- | --- |
| `priority 1000` | 规则优先级，数值越小越早检查。为自定义规则分配明确且唯一的优先级 |
| `fwmark 0x1/0xff` | 选择器，检查本次查询标记的低 8 位是否等于 1 |
| `lookup 100` | 动作，到编号 100 的表里查路由。表号本身不表示优先级 |

还可以用 `from` 匹配源前缀、`to` 匹配目的前缀、`iif` 匹配输入接口。例如 `from 192.0.2.0/24` 只有在查找时源地址已经落入该前缀才匹配。本机应用未绑定源地址时，初次查找可能还没有选定源地址，不能根据最终看到的 `src` 反推当时命中了哪条规则。

## 3. 工作原理

### 3.1 规则顺序与表内匹配

在启用 IPv4 多路由表并保留初始规则的环境里，加入上述规则后，可按下表推演查找。下表表达逻辑顺序，实际配置以 `ip -4 rule show` 为准。

| 优先级 | 条件 | 动作 | 本例中的职责 |
| ---: | --- | --- | --- |
| 0 | 全部 | `lookup local` | 先处理本机地址和广播等路由 |
| 1000 | `fwmark 0x1/0xff` | `lookup 100` | 让符合条件的查询优先使用另一出口 |
| 32766 | 全部 | `lookup main` | 使用[上一章](30-longest-prefix-match-and-nexthops.md)的直连、网段和默认路由 |
| 32767 | 全部 | `lookup default` | 前面都没有给出结果时再尝试，初始通常为空 |

对于这里的普通 `lookup` 规则，可以把一次查询拆成两个问题。**规则条件符合吗？指定的表能给出决定吗？** 条件不符就跳过。条件符合才进入该表做最长前缀匹配。

| 表内结果 | 后续处理 |
| --- | --- |
| 找到可采用的单播路由或本地路由 | 使用该结果，结束本次查找 |
| 没有匹配路由 | 继续下一条规则 |
| 选中 `throw` 路由 | 结束当前表的查找，继续下一条规则 |
| 选中 `blackhole`、`unreachable` 或 `prohibit` | 以丢弃或错误结束。不会再去其他表寻找出口 |

因此，较早查询的表中若有默认路由，就要逐一检查哪些目标也会被它覆盖。例如，某个内部网段只有 `main` 中有直连路由，带标记的包就可能被提前送往网关。可按需要在策略表补直连路由、设置更早的目的规则，或为例外前缀配置 `throw`。

### 3.2 固定目标，改变一个条件

保持 `main` 不变。表 100 先放入 `198.51.100.0/24 dev wan1 scope link`，再逐步增加路由。以下为目的地址 `203.0.113.70`、标记 `0x1` 的推演。

1. **表 100 只有直连前缀。** 条件符合，但这个前缀不覆盖目标。继续查 `main`，命中 `/26`，走 `wan0`。
2. **表 100 增加经 `198.51.100.1` 的默认路由。** 在该表命中 `/0`，走 `wan1`，查找结束。
3. **表 100 再增加主机例外。** `throw 203.0.113.70/32` 比本表的 `/0` 更具体，选中 `throw` 后直接离开这张表。随后 `main` 的 `/26` 让 `.70` 回到 `wan0`。相邻的 `.71` 仍走 `wan1`。

这里最容易误判的是第三步。选中 `throw` 后不会在表 100 里退回它自己的默认路由。若后续规则也没找到可用路由，查找仍可能失败。

### 3.3 保留主表具体路由，跳过主表默认路由

若策略改成优先使用 `main` 的已知网段、只把剩余的带标记流量交给表 100，可在优先级 1000 前增加一条规则，例如 `ip -4 rule add priority 900 lookup main suppress_prefixlength 0`。这条规则接受 `main` 的具体前缀，拒绝长度小于或等于 0 的查表结果。仍按上节配置推演，`.70` 先命中主表 `/26`。若目标是仅由默认路由覆盖的 `.200`，优先级 900 的查表结果会被抑制，随后由标记决定是否查询表 100。未标记流量还能在初始优先级 32766 的规则里再次查 `main`，使用它的默认路由。

`suppress_prefixlength` 约束这一次规则动作的结果。通过不同规则再查同一张表时，可以采用另一套条件。共用实验保留第 3.2 节的规则顺序，以便独立观察 `throw`。

### 3.4 把应答的标记恢复在哪次查表之前

设进入 wan1 的新 TCP 连接要求经 wan1 返回。分类器可在首包上把“线路 1”保存在该连接的标记位中。服务端的应答是新生成或反向进入的一份包，它自己的包标记不会因为属于同一连接就自动取到这个值。策略规则读的是本次查找的包标记，因而在决定出口的查找之前必须有一次从连接标记到包标记的恢复。

若只有转发应答正确而本机服务应答走了默认出口，先区分反向包从 LAN 进入和由本机 Socket 生成这两条路径。两者可使用同一线路编码，恢复的位置和触发重新选路的条件却不同。用相同源、目的分别代入有标记和无标记的选路查询，可以检验表设计；随后还需在实际路径核实标记在查找时已经存在。见[第 41 章](../part04-linux-router/41-conntrack-and-flow-marks.md)。

## 4. Linux 实现概览

### 4.1 标记与掩码

防火墙标记（Firewall Mark，`fwmark`）是 Linux 本机使用的 32 位元数据，不随普通 IP 首部传到下一台路由器。`ip rule` 读取查找条件中的标记，写入标记由其他机制完成。

`fwmark 值/掩码` 的匹配条件可以写为 `(查询标记 & 掩码) == (规则值 & 掩码)`。本例只看低 8 位。

| 查询标记 | 与 `0xff` 按位与 | 是否查表 100 | 表 100 已有默认路由、尚未加 `throw` 时的出口 |
| --- | --- | --- | --- |
| `0x0` | `0x00` | 否 | `wan0` |
| `0x1` | `0x01` | 是 | `wan1` |
| `0x101` | `0x01` | 是 | `wan1` |
| `0x2` | `0x02` | 否 | `wan0` |

掩码只限定本规则比较哪些位，不会替写入方保护其他位。若多个功能共用标记，应约定各自使用的位，并在写入时保留其他位。

### 4.2 谁写标记，什么时候生效

| 对象或入口 | 用途与时机 |
| --- | --- |
| Socket 选项 `SO_MARK` | 有相应权限的本机应用可在发送前为套接字设置标记，让本机选路使用它 |
| nftables 的 `meta mark` | 读写当前包的标记。普通 IPv4 入站流量若要影响转发查找，可在 `prerouting` 设置或恢复标记 |
| nftables 的 `ct mark` | 连接跟踪（Conntrack）条目上的标记。若要用于当前包的路由选择，需在相关查找前将需要的位恢复到包标记 |
| `ip route get … mark …` | 直接给这一次查找提供标记，便于单独验证策略。它不会给后续业务包打标 |

例如 `ct mark set meta mark` 把包标记保存到连接，`meta mark set ct mark` 则把连接标记恢复到包。两种写法都会覆盖目标的整个标记，使用时需考虑连接跟踪状态、方向和位分配。

本机生成的包到达 `output` 时通常已有初始路由。Linux 6.1.194 的 IPv4 nftables `route` 类型输出链在接受包时，若发现包标记等选路条件发生变化，会请求重新选路。不能假设在任意输出链里改标记都能改变已有出口。相关机制见[第 39 章](../part04-linux-router/39-netfilter-packet-path.md)和[第 41 章](../part04-linux-router/41-conntrack-and-flow-marks.md)。

### 4.3 查询与实际流量不一致时

先在正确的网络命名空间和地址族内核对规则、表 100 与 `main`，然后按真实流量补足查询条件。不带 `iif` 的 `ip route get` 模拟本机输出。需要模拟入站查找时，提供实际的源地址、入接口和当时的标记。仅读取最终出口无法判断真实报文是否在正确时间获得了标记。

如果请求从 LAN 进入，回包从 WAN 进入，`iif` 和源地址往往都变了。回程包会独立查找路由。出站查询符合预期也不能证明反向流量有相同标记、走相同路径或能通过源地址检查。多出口的路径问题见[第 32 章](32-ecmp-and-path-symmetry.md)和[第 46 章](../part04-linux-router/46-multi-wan-and-failover.md)。

还要核对同一命名空间内的其他规则。本例的 `1000` 适用于全新实验空间。[第 33 章](33-vrf.md)的 VRF 设备默认也会安装优先级为 1000 的 `l3mdev` 规则。若要组合两种机制，先确定带标记的流量应优先进入哪张表，再为自定义规则选用未占用的优先级。

## 5. 内核源码索引

以下入口固定到 Linux 稳定树 `v6.1.194`。

| 源码 | 阅读重点 |
| --- | --- |
| [`net/core/fib_rules.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/fib_rules.c?h=v6.1.194) | `fib_rule_match()` 按掩码比较标记。`fib_rules_lookup()` 在动作返回 `-EAGAIN` 时继续遍历 |
| [`net/ipv4/fib_rules.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_rules.c?h=v6.1.194) | `fib_default_rules_init()` 设置初始规则，`fib4_rule_action()` 执行 IPv4 查表动作，`fib4_rule_suppress()` 按前缀长度或接口组抑制结果 |
| [`net/ipv4/fib_semantics.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_semantics.c?h=v6.1.194) | `fib_props` 将 `RTN_THROW` 对应到 `-EAGAIN`，与终止查找的错误类型区分 |
| [`net/ipv4/ip_input.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_input.c?h=v6.1.194) 与 [`net/ipv4/route.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/route.c?h=v6.1.194) | 普通入站路径中 `NF_INET_PRE_ROUTING` 与路由查找的先后、查询标记的来源 |
| [`nft_meta.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nft_meta.c?h=v6.1.194)、[`nft_ct.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nft_ct.c?h=v6.1.194)、[`nft_chain_route.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nft_chain_route.c?h=v6.1.194) | 分别核对 `skb->mark`、`ct->mark` 和 `nf_route_table_hook4()` 的重新选路条件 |

用户空间可对照 iproute2 `v6.1.0` 的 [`ip/iprule.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iprule.c?h=v6.1.0)。规则用 `FRA_FWMARK`、`FRA_FWMASK` 表达匹配条件，单次路由查询用 `RTA_MARK` 提供待匹配的值。

## 6. 基础实验

按顺序运行[IPv4 路由查找实验](../labs/routing-lookup/README.md)，重点观察步骤 C。先比较表 100 增加默认路由前后的结果，再对比四个标记，最后检查 `throw` 对两个相邻地址的影响。

**预期结果**与第 3、4 节的推演一致。另查本机地址 `192.0.2.2` 时，即使带 `0x1`，优先级 0 的规则也应先给出本地交付决定。实验页含清理步骤。验证状态为**未验证**，本实验不安装 nftables 规则。

## 7. 本章小结

规则优先级决定先查哪张表，最长前缀匹配决定在这张表里选哪一项。排查时要同时确认查找当时的标记、实际命中的表，以及该表给出的是终止决定还是继续查找的信号。

## 8. TODO

- [ ] 在基线环境记录表 100 未命中、命中默认路由及命中 `throw` 时的结果。
- [ ] 在后续连接跟踪实验中分别验证首包打标、后续包恢复标记与反向流量的查找条件。

## 9. 参考资料

- iproute2 `v6.1.0` 的 [ip-rule(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-rule.8?h=v6.1.0) 和 [ip-route(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0) 说明规则、路由类型及查找参数。
- [socket(7)](https://man7.org/linux/man-pages/man7/socket.7.html) 说明 `SO_MARK` 及权限要求。
- nftables `v1.0.6` 的[包元数据表达式](https://git.netfilter.org/nftables/tree/doc/primary-expression.txt?h=v1.0.6)、[连接跟踪表达式](https://git.netfilter.org/nftables/tree/doc/payload-expression.txt?h=v1.0.6)和[赋值语句](https://git.netfilter.org/nftables/tree/doc/statements.txt?h=v1.0.6)说明两类标记及其赋值方向。

2026-12-14 初查，2026-12-21 复核。统一索引见[内核资料](../references/kernel.md)和[项目资料](../references/projects.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](30-longest-prefix-match-and-nexthops.md) · [下一章](32-ecmp-and-path-symmetry.md)
