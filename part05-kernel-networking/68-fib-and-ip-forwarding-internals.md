# 第 68 章 FIB、路由查找与 IP 转发实现

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`，查找示例复用第三篇实验。
> 实验状态：Linux 实验未验证。

## 1. 概述

[第 31 章](../part03-layer3/31-policy-routing-and-fwmark.md)给一个查询加上标记后，表 100 的默认路由可能压过主表的更长前缀。为什么查找不会把所有表里的前缀放在一起比较？从转发信息库（Forwarding Information Base，FIB）的输入、返回值和回退条件看这个问题。

## 2. 把一次查找拆成三层

| 层次 | 普通 IPv4 入站路径 | 决策依据 |
| --- | --- | --- |
| 构造查询 | `ip_route_input_slow()` 填写 `struct flowi4` | 目的与源地址、输入接口、`skb->mark`、服务字段等。需要时还解析协议与端口 |
| 规则选择 | 有自定义规则时，`fib_lookup()` 可通过 `__fib_lookup()` 进入 `fib_rules_lookup()` | 规则逐条判断查表条件。`fib4_rule_action()` 得到表内结果后，规则还可能抑制该结果，使遍历继续到下一张表 |
| 表内查找 | `fib_table_lookup()` 在压缩前缀树中定位候选并回溯 | 检查前缀、服务字段、作用域、路由类型和下一跳可用性，将结果写入 `struct fib_result` 或返回错误 |

关键在于返回值。查不到合适路由或命中 `RTN_THROW` 时可返回 `-EAGAIN`，规则遍历得以继续。一个未被抑制的成功结果可以结束查找，后面表中的更长前缀就没有比较机会。拒绝路由的错误也可能直接终止查找。

在支持多表但没有自定义规则的情况下，`fib_lookup()` 有直接查表的优化。`fib_new_table()` 还允许 `local` 与 `main` 共用底层前缀树。用户可见的逻辑表和源码中实际调用查表函数的次数不必一一对应。

## 3. 查到结果之后

普通本地类型 `RTN_LOCAL` 可走本地输入，普通跨接口单播还要检查入接口转发开关、源地址有效性等。内核把结果落实为路由对象 `struct rtable`，它包含 `struct dst_entry`。转发输入方法可指向 `ip_forward()`。

`ip_forward()` 检查生存时间（TTL）和 MTU 等，必要时返回差错。成功路径先保证头部可写，再由 `ip_decrease_ttl()` 调整 TTL 和首部校验和，经过 `FORWARD` 才继续输出。即使查表成功，过滤或邻居解析也可能阻止到达。

IPv6 入口是 `ip6_route_input()`，查找使用 `flowi6` 和 `fib6_rule_lookup()` 等。不能将 IPv4 中 `local` 与 `main` 的存储优化套到 IPv6。

### 一次规则命中可以有三种后果

固定目的 `203.0.113.70` 和标记 `0x1`，假设表 100 的查询规则在主表之前。

| 表 100 与规则的组合 | 查找行为 |
| --- | --- |
| 表 100 只有一条可用默认路由，且无抑制条件 | 表内返回 `/0`，遍历结束。主表里的 `/26` 未参与本次比较 |
| 同一规则使用 `suppress_prefixlength 0` | `/0` 可在表内查到，但规则抑制该结果，后续规则仍可命中主表 `/26` |
| 表 100 对目的匹配 `throw /32`，或更换为 `unreachable /32` | `throw` 返回 `-EAGAIN` 并继续遍历。`unreachable` 返回相应错误，结束本次查找 |

因此一次 `fib:fib_table_lookup` 成功只能说明该次表查询找到候选。从事件中读到多次查找时，要区分规则回退与源校验的额外查询。目的选出以后，R 还要经过[IPv4 转发检查](66-ipv4-stack-internals.md)和[下一跳解析](65-neighbor-state-machine.md)。`ip route get` 能核对给定查找输入及返回结果，实际发送还需两侧报文证据。

### 前缀树怎样找到候选，表内回溯怎样结束

设同表中有 `198.51.100.0/24`、`198.51.100.128/25` 和 `198.51.100.160/27`，且这三项均为可用的普通单播。目标末字节 175 的二进制为 `10101111`，落在 /27 的 160—191 范围内；目标改为 200（`11001000`）后，仍属于上半个 /24，却只命中 /25。直接把整表从 /32 扫到 /0 能表达查找语义，但不是这一版 Linux 的 IPv4 实现。

`fib_table_lookup()` 从压缩前缀树向下走。内部节点可以一次取多个键位选子节点，压缩跳过的位仍须与键核对。在可能含较短匹配的位置保留回溯线索，分支为空或叶端条件不合时，可返回查找仍覆盖目的的候选。到达叶节点后还要核对前缀适配、DSCP、作用域、路由类型及下一跳条件。明确的拒绝类型可直接返回错误，不能把它当成“换一个较短前缀再试”。

**表内回溯**寻找同一次表查询的有效前缀；**规则遍历**则决定这次查表的结果能否结束整个查找。上节中 `suppress_prefixlength 0` 生效时，表已经成功找到了默认路由，是规则层抑制了这个结果。两个循环的输入和停止条件不同。[Linux `v6.1.194` 的 IPv4 前缀树查找](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_trie.c?h=v6.1.194#n1452)

## 4. 内核源码索引与参考资料

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [规则遍历](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/fib_rules.c?h=v6.1.194#n292)、[IPv4 结果抑制](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_rules.c?h=v6.1.194#n144)、[路由类型错误映射](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_semantics.c?h=v6.1.194#n136) | 命中后回退、抑制或返回错误 |
| [`net/ipv4/route.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/route.c?h=v6.1.194#n2354)、[`include/net/ip_fib.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/ip_fib.h?h=v6.1.194#n369)、[`net/ipv4/fib_frontend.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_frontend.c?h=v6.1.194#n76) | 查询键、快速查找条件和表的共享 |
| [`net/core/fib_rules.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/fib_rules.c?h=v6.1.194#n292)、[`net/ipv4/fib_rules.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_rules.c?h=v6.1.194#n108) | 规则的查表动作、抑制和继续条件 |
| [`net/ipv4/fib_trie.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_trie.c?h=v6.1.194#n1426)、[`net/ipv4/fib_semantics.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_semantics.c?h=v6.1.194#n136) | 前缀树回溯与特殊路由返回值 |
| [`net/ipv4/ip_forward.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_forward.c?h=v6.1.194#n121)、[`include/net/ip.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/ip.h?h=v6.1.194#n411)、[`net/ipv6/route.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/route.c?h=v6.1.194#n2302) | 交付前的检查、TTL 更新和 IPv6 查找入口 |

可选观察字段见 [`include/trace/events/fib.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/trace/events/fib.h?h=v6.1.194#n13)。

## 5. 基础验证

执行[IPv4 路由查找实验](../labs/routing-lookup/README.md)步骤 B、C 所在的完整脚本。固定目的 `203.0.113.70`、标记 `0x1`，只改变表 100。

| 表 100 的状态 | 预期结果 | 对应判断 |
| --- | --- | --- |
| 只有不匹配的直连项 | 主表 `/26`，走 `wan0` | 继续规则遍历 |
| 增加默认路由 | 表 100 的 `/0`，走 `wan1` | 该表已成功返回 |
| 再加目标的 `throw /32` | 又走主表 `wan0` | 终止本表查找并继续后面的规则 |

脚本退出时清理临时空间。Dummy 查询不产生真实转发流量，TTL 和出口证据另按[单跳实验](../labs/ipv4-forwarding/README.md)核对并清理。

## 6. 本章小结

先看哪些规则允许查哪张表，再看表内候选和返回值。只有把路由结果与转发检查、出口证据连接起来，才能解释实际路径。

## 7. TODO

- [ ] 用同一组查询对照 `fib:fib_table_lookup` 的表号和返回值，区分输入查询与额外源校验查询。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](67-ipv6-stack-internals.md) · [下一章](69-tcp-stack-and-congestion-control-internals.md)
