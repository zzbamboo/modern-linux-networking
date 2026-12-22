# 第 71 章 Netfilter Hook 与 nf_tables 实现

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：nftables `v1.0.6`，规则沿用第四篇实验。
> 实验状态：Linux 实验未验证。

## 1. 概述

同一报文在第一条基础链中命中 `accept`，随后却被另一条基础链丢弃。这个现象来自两层遍历。Netfilter 决定按什么顺序执行挂接点（Hook）上的处理程序，`nf_tables` 决定进入一条链后怎样执行规则。

## 2. 外层看挂接点与优先级

[第 66 章](66-ipv4-stack-internals.md)中 `ip_rcv()` 使用 `NF_HOOK()` 指定协议族、挂接点、报文和允许继续时的处理函数。`nf_hook()` 根据网络命名空间等条件找到相应的处理项。无需处理或遍历允许继续时，`NF_HOOK()` 才调用后续函数。

`nf_register_net_hook()` 注册处理程序，挂接点内按优先级数值从小到大排列。IPv4 定义中，连接跟踪为 -200，目的地址转换为 -100，普通过滤为 0，源地址转换为 100。这些值只在**同一挂接点**比较，具体功能还要实际注册。需要先后关系时应显式分配不同优先级。

在 `nf_hook_slow()` 中，`NF_ACCEPT` 让遍历继续。`NF_DROP` 触发丢弃处理，`NF_QUEUE` 进入排队处理，`NF_STOLEN` 表示当前代码不能再按普通路径使用这个包。

## 3. 内层看规则与表达式

**配置路径。** 用户空间 `nft` 把一批对象变更通过 Netfilter Netlink 交给内核。`nf_tables_newrule()` 等入口先准备候选规则；提交阶段准备供链遍历的数据并切换 `gencursor`，无需让在途包逐条经历用户修改命令的中间状态。基础链注册到挂接点，普通链通过链内控制流到达。同一挂接点若有多个处理者，仍由外层 Hook 次序决定先后。

**逐包路径。** `nft_do_chain()` 读取当前代，选择对应的规则数据，按表达式顺序更新寄存器与裁决。以 [第 40 章](../part04-linux-router/40-nftables.md)中的“匹配条件、计数、放行”为例，前面的条件不满足时，后面的计数操作也不会执行。

| 内部控制结果 | 下一步 |
| --- | --- |
| `NFT_BREAK` | 跳过本条剩余表达式，继续下一条规则 |
| `NFT_JUMP` 与 `NFT_GOTO` | 前者保存回到调用链下一条规则的位置，后者不新建这个返回点 |
| `NFT_RETURN` 或链尾 | 有返回点则恢复执行，否则应用基础链策略 |
| 明确的接受或丢弃 | 结束本次规则遍历，按外层约定处理 |

本版本有一个调试细节。规则裁决为丢弃时，`nft_do_chain()` 可用 `NF_DROP_REASON()` 先释放 skb，再返回带错误信息的 `NF_STOLEN`。只查外层的 `case NF_DROP` 会漏掉这种丢弃。

### 用两个基础链推导同一次裁决

设同一命名空间的 IPv4 转发包先进入优先级 10 的链，命中 `counter accept`。表达式运行到接受裁决后结束当前链。`nf_hook_slow()` 继续调用优先级 20 的链。如果后者匹配相同报文并丢弃，两条规则的计数都增加，报文在退出该挂接点前终止。

在优先级 10 的链里移动计数位置也会改变含义。计数写在条件后面时，只统计通过该条件的报文。若把它放到条件之前，后续表达式即使给出 `NFT_BREAK`，这次已发生的计数仍保留。排查时按“进入挂接点、经过链、命中规则、返回底层路径”检查证据。连接跟踪和地址转换还需核对它们注册的是哪个挂接点。见[第 72 章](72-conntrack-and-nat-internals.md)。

### 把 counter 放在匹配式前后，计数含义怎样改变

比较两条逻辑规则，第一条按“计数、匹配 UDP、接受”求值，第二条按“匹配 UDP、计数、接受”求值。令同样的一份 TCP 包分别进入它们。第一种排列会先累计一次，然后因协议不匹配离开本规则并继续下一条；第二种排列先遇到失败的匹配式，计数表达式没有机会执行。两者对 TCP 包都没有作出接受裁决，但累计值可能不同。

这来自 nftables 表达式的顺序求值。条件失败可结束当前规则，已经执行的有状态表达式不会因后面的比较失败而回滚。读计数前应明确自己想计的是“到达这一规则位置的包”还是“通过全部前置条件的包”，然后再结合外层 Hook 的处理顺序判断一个已计数的包能否真正交付。[Linux `v6.1.194` 的规则求值](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_tables_core.c?h=v6.1.194#n254)

## 4. 内核源码索引与参考资料

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`nf_hook_slow()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/core.c?h=v6.1.194#n621)、[`nft_do_chain()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_tables_core.c?h=v6.1.194#n228) | 链外的裁决传播、链内的寄存器与表达式次序 |
| [`net/ipv4/ip_input.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_input.c?h=v6.1.194#n566)、[`include/linux/netfilter.h` 第 25 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/netfilter.h?h=v6.1.194#n25)、[`include/linux/netfilter.h` 第 308 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/netfilter.h?h=v6.1.194#n308)、[`include/uapi/linux/netfilter_ipv4.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/netfilter_ipv4.h?h=v6.1.194#n34) | 释放约定、继续函数及优先级常量 |
| [`net/netfilter/core.c` 第 104 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/core.c?h=v6.1.194#n104)、[`net/netfilter/core.c` 第 621 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/core.c?h=v6.1.194#n621) | 注册排序与外层遍历 |
| [`net/netfilter/nf_tables_api.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_tables_api.c?h=v6.1.194#n9768)、[`net/netfilter/nft_chain_filter.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nft_chain_filter.c?h=v6.1.194#n14)、[`net/netfilter/nf_tables_core.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_tables_core.c?h=v6.1.194#n228) | 事务提交、过滤链入口与表达式求值 |

用户空间链与优先级的声明见 nftables `v1.0.6` 的 [nft 手册源文件](https://git.netfilter.org/nftables/tree/doc/nft.txt?h=v1.0.6)。

## 5. 基础验证

复用[软件路由器实验](../labs/linux-router/README.md)步骤 A、B。先确认两个方向都有路，再分别由 A、B 发起新的 Echo 请求，同时保存 R 两侧抓包和过滤规则计数。对照 `forward` 首条只统计 TCP 5201 的规则与末条丢弃规则。

**预期结果**为 A 发起的 Echo 可通过，B 新发起的请求在 `r1` 可见并使末条丢弃计数增加。Echo 不应命中 TCP 计数条件。

随后在同一管理终端用步骤 B 定义的 `mln_router_load` 加载以下只作用于本次实验流量的独立规则。此时应保留原过滤表，尚未启用实验的流表。`create table` 要求测试表名可用。加载失败时停止，并保留现有配置。

```sh
mln_router_load <<'NFT'
create table inet mln_hook_order {
    chain early {
        type filter hook forward priority 10; policy accept;
        iifname "r0" oifname "r1" ip saddr 192.0.2.1 ip daddr 198.51.100.2 icmp type echo-request counter accept
    }
    chain late {
        type filter hook forward priority 20; policy accept;
        iifname "r0" oifname "r1" ip saddr 192.0.2.1 ip daddr 198.51.100.2 icmp type echo-request counter drop
    }
}
NFT
```

逐条执行并保存结果。第二条命令预期返回非零。

```sh
sudo ip netns exec mln-router nft list table inet mln_hook_order
sudo ip netns exec mln-left ping -4 -n -e 52071 -c 2 -W 1 198.51.100.2
sudo ip netns exec mln-router nft list table inet mln_hook_order
```

**预期结果**为相同的 Echo 请求使两条测试规则的计数都增加，`r1` 无对应请求。只在本次加载成功后删除测试表，复测请求恢复后按原实验页清理。

```sh
sudo ip netns exec mln-router nft delete table inet mln_hook_order
sudo ip netns exec mln-left ping -4 -n -e 52171 -c 2 -W 1 198.51.100.2
```

## 6. 本章小结

先定位挂接点，再定位基础链，最后按表达式次序判断计数与裁决。一次接受只说明当前处理程序同意继续。

## 7. TODO

- [ ] 在目标 Linux 上记录两条基础链的计数与两侧抓包，另用释放事件核对后链丢弃的原因。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](70-udp-and-multicast-internals.md) · [下一章](72-conntrack-and-nat-internals.md)
