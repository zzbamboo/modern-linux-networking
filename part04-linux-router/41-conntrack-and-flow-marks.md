# 第 41 章 Conntrack、连接状态与流量标记

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：nftables `v1.0.6`，conntrack 1.4.7 手册。
> 实验状态：未验证。

## 1. 概述

R 允许 A 查询 B，却拒绝 B 主动访问 A。B 的 DNS 答复也从 WAN 进入，如何识别它？只看源端口 53，无法知道 A 此前是否发过查询。连接跟踪（Connection Tracking，Conntrack）为两方向的报文维护共同记录。

## 2. 一条记录包含两个方向

在同一网络命名空间、同一跟踪区域内，以没有地址转换的 UDP 为例。用地址、端口和传输协议表示一组五元组。

| 方向 | 源 | 目的 |
| --- | --- | --- |
| 原始方向 `original` | `192.0.2.1:53001` | `198.51.100.2:53` |
| 应答方向 `reply` | `198.51.100.2:53` | `192.0.2.1:53001` |

方向由建立记录时看到的流量决定。启用[第 42 章](42-nat-and-hairpin.md)的转换后，应答方向要能匹配外侧实际返回的包。ICMP Echo 等协议有自己的关联字段，不能机械地套用端口。

## 3. 状态、方向与协议进度

| `ct state` | 如何理解 |
| --- | --- |
| `new` | 对于普通受跟踪流，已记录原方向而还没有见到有效应答。重复的 TCP SYN、同元组接连发出的 UDP 请求都可能继续匹配，不能按命中次数统计新建连接数 |
| `established` | 能归入已有双向通信，包括识别出的首个应答。UDP 也可出现 |
| `related` | 与现有记录相关的其他流量，例如可用所引原包关联的 ICMP 差错 |
| `invalid` | 当前无法取得有效的跟踪状态，应检查报文、时序和跟踪资源 |
| `untracked` | 显式跳过跟踪等情形，不能依赖通常的有状态回包匹配 |

`ct direction reply` 表示方向，`ct state established` 可以匹配两个方向。TCP 端点是否完成握手还要看协议进度，不能用此处的 `established` 代替套接字状态。UDP 即使更换 DNS 事务 ID，若五元组复用且跟踪项仍有效，也可能继续使用旧记录。

### 3.1 跟踪一次 UDP 查询的生命周期

| 时点 | R 在普通路径所见 | 记录变化 |
| --- | --- | --- |
| 首个查询到达 `prerouting` | 没有匹配元组，报文状态为 `new` | 分配未确认的记录，后续规则可对它写入标记 |
| 查询获准并通过 `postrouting` 的确认点 | 该包已经走过转发策略和常规源转换位置 | 确认记录，供后续报文查找。如果首包先被丢弃，本次关联的未确认记录不会以正常已确认流的形式出现在列表中 |
| 首个有效应答到达 | 命中应答元组，`ct direction reply`，状态为 `established` | 跟踪代码记下已见应答。此后的同元组正向包也可匹配 `established` |
| 空闲超时后再发同元组查询 | 原条目已失效，重新归为新流 | 创建新记录，重新分类。若配置了 NAT，也重新选择绑定 |

记录超时按协议与实际配置维护。Linux `v6.1.194` 的 UDP 跟踪对持续双向活动另有较长的超时处理。看到首个应答和出现 `ASSURED` 状态位是不同的时点。抓到请求而列表里没有条目时，先检查是否经过确认、查询的是哪个命名空间，以及记录是否已过期。

## 4. 让分类结果跨包保留

| 表达式 | 保存位置与用途 |
| --- | --- |
| `meta mark` | 当前包的内核元数据，可供 `ip rule fwmark` 查表，普通 IP 头中没有这个字段 |
| `ct mark` | 连接条目内的标记，两方向共享，随条目失效而消失 |
| `ct mark set meta mark` | 把包标记保存到连接 |
| `meta mark set ct mark` | 把连接标记恢复到当前包 |

转发选路常在 `prerouting` 的连接跟踪之后、路由判定之前恢复分类。新连接尚未选择出口时，先分类再保存。后续包按需恢复。若不同子系统共用标记，写入时只更改分配给自己的位，读出时使用相同掩码。上表的整值复制只适合独占标记的示例。

反向包虽然共享 `ct mark`，却可能应当走 LAN。无条件恢复并查一个只有 WAN 默认路由的表，会把应答又送往上游。[第 46 章](46-multi-wan-and-failover.md)将这一问题与出口切换放在一起讨论。

### 为什么同一连接上的两个决定要用不同的标记位

假设多 WAN 选择使用低四位，限速分类使用高四位。首包已得到连接标记 `0x32`，其中线路是 2，类别是 3。若调度器为了改成类别 5 而把整字写成 `0x50`，线路位也被清零。后续包即使正确恢复连接标记，策略路由读到的线路仍发生了变化。正确的字段更新应保留未归自己管理的位，本例组合结果为 `0x52`。

反向应答是否应该继承类别还需由策略明说，线路对称与上下行服务等级是两个独立需求。核对时对同一连接分别记下原始方向、应答方向的连接标记和送入查路的包标记。若记录本身有误，调查首次分类与覆盖写入；若记录正确而包值错误，调查恢复时机和掩码。见[第 31 章](../part03-layer3/31-policy-routing-and-fwmark.md)。

## 5. 内核源码索引

Linux `v6.1.194` 的 [`nf_conntrack_core.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_conntrack_core.c?h=v6.1.194) 中，`resolve_normal_ct()` 结合方向与 `IPS_SEEN_REPLY` 等状态确定普通报文的跟踪信息。[`nft_ct.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nft_ct.c?h=v6.1.194) 可查 `NFT_CT_STATE`、`NFT_CT_MARK`，[`nft_meta.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nft_meta.c?h=v6.1.194) 可查 `NFT_META_MARK`。枚举定义见[连接跟踪公共头文件](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/netfilter/nf_conntrack_common.h?h=v6.1.194)。

确认的位置可在 Linux `v6.1.194` 的 [`nf_conntrack_proto.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_conntrack_proto.c?h=v6.1.194) 中查看，UDP 超时刷新和保证位见 [`nf_conntrack_proto_udp.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_conntrack_proto_udp.c?h=v6.1.194)。

## 6. 基础实验

在[软件路由器实验](../labs/linux-router/README.md)步骤 C 中从 A 直接询问 B。趁 UDP 记录仍在，按指定源端口找出两个方向，核对 `mark` 和规则计数。

```sh
sudo ip netns exec mln-router conntrack -L -f ipv4 -p udp
sudo ip netns exec mln-router nft list chain inet mln classify
```

**预期结果**为指定查询的连接标记是 1，恢复规则在原始方向计数。R 自己发出的上游查询不经过这条入站分类规则。实验没有添加选表规则，不能据此宣称标记改变了出口。对照[第 31 章](../part03-layer3/31-policy-routing-and-fwmark.md)的查表实验后按各自步骤清理。

## 7. 本章小结

连接提供方向、状态和可复用的分类结果。把结果用于路由，仍要决定在哪个方向、什么时点复制到当前包。

## 8. TODO

- [ ] 记录固定 UDP 源端口在首次请求、收到应答、超时后重发三个时点的状态与标记。

## 9. 参考资料

- nftables `v1.0.6` 的[连接表达式](https://git.netfilter.org/nftables/tree/doc/payload-expression.txt?h=v1.0.6)、[标记赋值](https://git.netfilter.org/nftables/tree/doc/statements.txt?h=v1.0.6)与 [conntrack(8)](https://manpages.debian.org/bookworm/conntrack/conntrack.8.en.html)。
- Linux `v6.1.194` [Netfilter 配置选项](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/Kconfig?h=v6.1.194) 中的 `NF_CONNTRACK_MARK` 与 `NFT_CT`。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](40-nftables.md) · [下一章](42-nat-and-hairpin.md)
