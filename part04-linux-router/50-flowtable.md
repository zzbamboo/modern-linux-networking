# 第 50 章 Flowtable 与软件转发卸载

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：nftables `v1.0.6`，conntrack 1.4.7，iperf3 3.22.1 在线手册。
> 实验状态：未验证。

## 1. 概述

开启转发卸载后，客户端和服务器仍在交换大量数据，`forward` 链的计数却增长很慢。怎样区分丢包、计数位置改变和真正的卸载命中？

Netfilter 流表（Flowtable）把普通路径已经为一条连接确定的正反方向转发信息保存下来。后续包若在合适入口命中，可直接利用这些信息转发；首次决策和例外包仍需普通路径。软件实现仍在 CPU 上处理，硬件卸载则需驱动和设备真正接受相应规则。两者会改变不同的计数位置。

## 2. 建立与命中是两个时点

下图描述本篇双接口实验的逻辑。实线中的快速路径只处理命中且能继续转发的包。

```mermaid
flowchart LR
    I["设备入口 ingress"] --> Q{"流表命中且可转发？"}
    Q -->|否| P["prerouting 与路由"]
    P --> F["forward 策略"]
    F -->|允许| A["符合条件时尝试 flow add"]
    A --> T["postrouting"] --> O["出口"]
    Q -->|是| X["按缓存路径处理改写与跳数"] --> O
```

首次请求经过普通查路和过滤。符合策略的后续包可在 `forward` 通过 `flow add @fast` 尝试加入流表。命中发生在**以后的包**到达所挂设备的 `ingress` 时。查找条件包括入接口、地址族、源和目的地址、传输协议与端口，还可能涉及 VLAN、PPPoE 封装。

成功命中时，软件路径利用缓存的转发信息，按需要应用已有 NAT 映射，并递减 TTL 或 Hop Limit。包可绕过后续的 `prerouting`、`forward` 和 `postrouting`。未命中、需要普通分片处理、超出可转发 MTU 或遇到 TCP FIN、RST 等情况时，要考虑普通路径。

### 2.1 跟踪步骤 E 中一个 TCP 连接

| 报文 | 经过的处理及预期证据 |
| --- | --- |
| A 的 SYN | 从 `r0` 进入。普通转发链按地址、端口和新建状态放行，连接跟踪记录在普通路径确认 |
| B 的 SYN-ACK | 从 `r1` 进入。命中既有连接的应答方向，普通链允许。它不是实验建流规则选中的方向 |
| A 完成握手的 ACK 或之后的正向包 | 若 TCP 跟踪已满足建流条件，普通链放行后尝试建立双向流表项。触发建流的包本身仍走普通路径 |
| 后续双向数据 | 命中时从 ingress 直接进入软件转发路径。B 的数据进入 `r1` 后也可能命中，即使只对 A 发出的包配置了建流规则 |
| 出现 FIN、RST 或包长超限 | 相应报文回到普通路径，继续按正常 TCP 或 MTU 规则处理 |

流表的正向条目可取当前路由，建流时还要准备反向路由。多出口有包标记、源策略或非对称回程时，应验证反向条目对应的实际出口是否符合预期。步骤 E 选择的是静态双向路由，无选表标记和地址转换。

## 3. 哪些流适合加入

- 先明确最终放行条件，再决定是否尝试建流。本篇把建流放在过滤链之后、优先级更大的另一条 `forward` 基础链，仅选择 A 到 B 的指定 TCP 服务。
- 依赖逐包标记、计费、日志或动态策略的业务，要先确认这些处理点在快速路径上仍然可见。需要逐包检查的流应保留普通路径。
- 出口切换、邻居变化或收紧策略后，要检查已有条目与新流分别怎样转发。只更改普通过滤规则，无法保证已命中的下一包再经过该规则。

想停止某类流量时，要同时考虑准入、现有流表和普通路径的状态规则。先停止为该业务建流，使普通路径上的拒绝规则位于已有连接的通用放行之前，再移除相应流表的生效配置。这样后续回到普通路径的报文就会命中拒绝规则。分别用新旧连接检查切换结果。

## 4. Linux 6.1.194 的建流条件

| 固定版本源码 | 核对重点 |
| --- | --- |
| [`nft_flow_offload.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nft_flow_offload.c?h=v6.1.194) | `nft_flow_offload_eval()` 检查连接是否已确认、协议条件、辅助模块及状态等，再尝试准备路径和插入条目 |
| [`nf_conntrack_l4proto.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/netfilter/nf_conntrack_l4proto.h?h=v6.1.194) | `nf_conntrack_tcp_established()` 要求 TCP 跟踪状态为 `TCP_CONNTRACK_ESTABLISHED` 且已置 `IPS_ASSURED_BIT` |
| [`nf_flow_table_inet.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_flow_table_inet.c?h=v6.1.194)、[`nf_flow_table_ip.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_flow_table_ip.c?h=v6.1.194) | `inet` 入口分派，IPv4 与 IPv6 查找、长度及连接检查、地址改写和跳数处理 |

这解释了一个版本细节。`v6.1.194` 的概述文档以 SYN-ACK 描述 TCP 建流时机，但该版本实际代码还检查上述 TCP 状态和保证位。[第 41 章](41-conntrack-and-flow-marks.md)的 `ct state established` 在首个应答就可能匹配，不能据此断定该包一定成功建流。

需要复核普通握手可在 [`nf_conntrack_proto_tcp.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_conntrack_proto_tcp.c?h=v6.1.194) 查看由 `TCP_CONNTRACK_SYN_RECV` 转入 `TCP_CONNTRACK_ESTABLISHED` 时设置保证位的分支。缓存路由有效性检查、MTU 和结束报文处理位于命中路径。建流条件与每次命中条件要分别核对。

### 要撤销一条放行策略，哪些流项仍可能有效

设 A 的业务昨天已获授权并建成流项，今天收回权限。本例假设变更仅修改普通 `forward` 策略，已有流项仍有效。A 换用新的源端口建立连接时，入口查不到旧元组，包回到普通路径，在新规则处被拒。旧连接中的一个普通数据包却仍可能命中入口快路径，跳过这条新规则。因此，同一时刻“新连接全部失败”与“旧连接仍有数据”可以同时成立。

要承诺撤权生效时限，应规定如何停止新流进入快路径，以及已有转发项何时失效或被撤销。若产品不能满足这个时限，应让此类业务经过能逐包执行所需策略的路径。核验时分别追一条变更前建立且持续传输的连接和一条变更后新建的连接，检查对端收到的字节与规则计数，不能只复查新连接。[Linux 流表数据路径](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/nf_flowtable.rst?h=v6.1.194)

## 5. 基础实验

按[软件路由器实验](../labs/linux-router/README.md)步骤 E，先在未建流时传输，再开启软件流表并发起一轮新连接。两轮保持地址、传输时间和目标速率一致。在传输期间取两次计数快照，观察连接状态。

| 证据 | 怎样解读 |
| --- | --- |
| 建流规则前置 `counter` 增加 | 报文达到尝试条件，后面的操作仍可能失败 |
| 连接出现 `[OFFLOAD]` | 支持该标志显示的工具报告流表卸载状态，硬件路径另看 `[HW_OFFLOAD]` |
| 端点仍收发，普通链字节增量显著变小 | 与大部分包命中快速路径相符。还要排除采样中断、流量变化和观察错接口 |
| 关闭连接后又看到个别普通路径报文 | 可检查 FIN、RST 与回退条件 |

**预期结果**为符合条件且成功建流的传输出现上述计数差异。实验不请求硬件卸载，不以单次速率证明性能提升。停止流量，删除专用流表所在的表，再按实验页清理。

## 6. 本章小结

分别验证策略是否授权、流是否成功加入、后续包从哪里经过。规则存在、建流尝试和实际传输是三项不同的证据。

## 7. TODO

- [ ] 在同一内核记录建流前后双向连接状态、普通链增量和结束报文，再单独验证策略收紧时已有连接的处理。

## 8. 参考资料

- Linux `v6.1.194` [Flowtable 概述与限制](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/nf_flowtable.rst?h=v6.1.194)及 [Netfilter 配置项](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/Kconfig?h=v6.1.194)。
- nftables `v1.0.6` 的[流表对象](https://git.netfilter.org/nftables/tree/doc/nft.txt?h=v1.0.6)与[建流语句](https://git.netfilter.org/nftables/tree/doc/statements.txt?h=v1.0.6)，另见 [conntrack(8)](https://www.netfilter.org/projects/conntrack-tools/conntrack-manpage.html) 和 [iperf3 调用说明](https://software.es.net/iperf/invoking.html)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](49-ipv6-router-and-transition.md) · [下一章](51-linux-router-integration-lab.md)
