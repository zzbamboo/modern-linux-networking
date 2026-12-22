# 第 39 章 Netfilter 数据包路径与防火墙模型

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：nftables `v1.0.6`，iproute2 `v6.1.0`。
> 实验状态：未验证。

## 1. 概述

A 分别向 `192.0.2.254` 和 `198.51.100.2` 发送 DNS 查询。两个包都从 `r0` 进入 R，目的端口都是 53。第一个查询交给 R 上的服务，第二个经 R 转到 B。只在输入链上统计目的端口 53，会漏掉第二类访问。

## 2. 挂接点和路径

Netfilter 是内核中让处理程序在指定位置参与报文处理的框架。挂接点（Hook）描述**何时处理**。nftables 的基础链用挂接点和优先级选择处理位置，链中的规则决定对哪些包采取什么动作。

下图是普通单播 IP 的概念路径，省略桥转发、特殊路由、重路由和[第 50 章](50-flowtable.md)的快速路径。

```mermaid
flowchart LR
    I["入接口"] --> P["prerouting"] --> R{"路由判定"}
    R -->|本机| L["input"] --> S["本机协议栈"]
    R -->|转发| F["forward"] --> T["postrouting"] --> E["出接口"]
    S --> O["本机发送与初始查路"] --> U["output"] --> T
```

- 发往 R 任一本机地址的普通请求通常走 `input`。判断来自哪一侧还需看入接口。
- 穿过 R 的请求和答复各走一次 `forward`。答复从 WAN 进入，不代表连接由 WAN 发起。
- R 收到 DNS 查询后另向上游发起的查询走 `output`。这个包有独立的套接字和源端口。某些本机输出规则改变路由条件后，还可能触发重新查路。

## 3. 在同一位置，先后顺序也会改变结果

以下列出常见 IPv4 优先级。仅在**同一挂接点**内按数值从小到大比较。相同优先级的链不要依靠声明顺序表达依赖。

| 常见位置 | 优先级 | 对后续处理的影响 |
| --- | ---: | --- |
| `prerouting` 的跟踪重组 | -400 | 已启用相应地址族的重组钩子时，可能先收齐分片，后面的规则才见到重组后的包 |
| `prerouting` 的 `raw` | -300 | 可在普通连接跟踪前选择不跟踪的包 |
| 连接跟踪 | -200 | 为后面的规则提供连接状态与方向 |
| `prerouting` 的 `mangle` | -150 | 可恢复连接标记供入站路由查找使用 |
| `prerouting` 的 `dstnat` | -100 | 改写目的后再决定本地交付还是转发 |
| `input` 或 `forward` 的 `filter` | 0 | 针对实际交付位置实施访问控制 |
| `postrouting` 的 `srcnat` | 100 | 出口已选定，可按出口改写源 |

例如把 R 上的一个对外端口映射到 LAN 服务器，目的地址转换后，路由结果变为转发。此时只在 `input` 禁止该端口，无法替代对服务器的 `forward` 授权。字段变化见[第 42 章](42-nat-and-hairpin.md)。

### 3.1 在哪个位置读取哪个字段

| 观察点 | 以 WAN 客户端访问端口映射为例 |
| --- | --- |
| WAN 入站抓包 | 看见对外地址和对外端口，用源地址、源端口和时刻确定是哪条连接 |
| `prerouting` 在目的转换前 | 当前包仍指向对外地址。已过连接跟踪时可以读取其原始方向元组 |
| `forward` | 当前目的已是 LAN 服务器。用实际出接口、转换后的端口和所需的原始连接字段一起授权 |
| LAN 出站抓包 | 看见实际服务器地址。如果还做了源地址转换，源也可能已改变 |

位置比规则名称更重要。例如 `ingress` 上的观测早于普通 IP 入站路径，尚未重组的非首片通常没有传输层端口可读。在 `prerouting` 用常见的 `raw` 优先级设置 `notrack`，可以早于普通跟踪，但此时可能已经重组。桥内流量的路径另见[第 16 章](../part02-layer2/16-linux-bridge.md)。

### 3.2 在一个挂接点看到的地址，下一步还能用吗

客户端请求 R 的公开服务地址，入站经过 DNAT 后转给 LAN 内的 B。入接口抓包里目的仍是公开地址，路由判断和后续 forward 过滤看到的当前目的已经是 B。若管理员在 forward 链里按公开地址匹配普通 IP 目的字段，规则可能始终为零，而连接实际上已经抵达该链。需要匹配变换前的服务身份时，可在有相应跟踪状态的条件下参照原始方向元组。

返回方向再走一遍判断。B 生成给客户端的应答，转换状态使 R 在正确位置恢复对外地址。观察 R 的 LAN 口和 WAN 口，分别记录方向、所在挂接点、当前元组及原始元组，就能解释为什么一个连接有不同的包头表示。见[第 42 章](42-nat-and-hairpin.md)的双侧对照。

## 4. 如何解释一次放行

`accept` 使本次基础链求值返回允许，在同一挂接点上优先级靠后的处理程序仍可返回丢弃；通过这个挂接点以后，后续挂接点又会独立裁决。`drop` 会终止当前包的正常处理。看到两条基础链分别记录允许和丢弃时，先按挂接点和优先级还原执行顺序，最后的业务结果由整条路径决定。

检查时用 `nft -a list ruleset` 找到所有相关基础链。表名和链名可自定，一个名叫 `input` 的普通链只有被调用才运行。若要跟踪单个包，可在隔离环境限定匹配条件后设置 `meta nftrace set 1`，由 `nft monitor trace` 观察。单独启动监视器不会让所有包自动产生跟踪事件。

## 5. 内核源码索引

- Linux `v6.1.194` 的 [`netfilter_ipv4.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/netfilter_ipv4.h?h=v6.1.194) 列出优先级，[`core.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/core.c?h=v6.1.194) 的 `nf_hook_slow()` 处理接受、丢弃等返回值。
- IPv4 的[输入](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_input.c?h=v6.1.194)、[转发](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_forward.c?h=v6.1.194)和[输出](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_output.c?h=v6.1.194)分别可查对应的 `NF_INET_*` 常量。IPv6 对照[输入](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ip6_input.c?h=v6.1.194)和[输出与转发](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ip6_output.c?h=v6.1.194)。

## 6. 基础实验

在[软件路由器实验](../labs/linux-router/README.md)步骤 B、C 中先记下输入链和转发链的计数，再逐个发出本章开头的查询。**预期结果**为查询 R 时输入链计数增加，若 R 需要询问 B，右侧可见源为 R 的查询。直接询问 B 时，转发链计数增加，未启用地址转换时源仍为 A。保存两次增量后按实验页清理。

## 7. 本章小结

入接口相同，只说明两包从同一侧到达。判断过滤位置要结合路由判定、地址改写时点和包由谁发起。

## 8. TODO

- [ ] 对同一目的端口记录本机查询和转发查询各一次的限定范围跟踪事件，与双侧抓包配对。

## 9. 参考资料

- nftables `v1.0.6` [链、挂接点和优先级](https://git.netfilter.org/nftables/tree/doc/nft.txt?h=v1.0.6)、[裁决和跟踪设置](https://git.netfilter.org/nftables/tree/doc/statements.txt?h=v1.0.6)。
- Linux `v6.1.194` [普通路径与 Flowtable 对照](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/nf_flowtable.rst?h=v6.1.194)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](38-ip-forwarding-and-return-paths.md) · [下一章](40-nftables.md)
