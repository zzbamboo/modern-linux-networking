# 第 72 章 Conntrack 与 NAT 内核实现

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：nftables `v1.0.6`、conntrack 1.4.7 手册，DNS 工具沿用第四篇。
> 实验状态：Linux 实验未验证。

## 1. 概述

开启源地址转换后，B 只看见 R 的地址，R 收到答复时却能还原 A 的地址和端口。关键在于连接跟踪（Conntrack）保存两方向的查找键，网络地址转换（NAT）利用它们建立映射并改写各个报文。

## 2. 查找、创建与确认

普通 IPv4 流量在启用跟踪时可从 `PRE_ROUTING` 或 `LOCAL_OUT` 进入 `nf_conntrack_in()`。以下不讨论显式跳过跟踪、关联差错及辅助模块创建的预期连接。

1. `resolve_normal_ct()` 提取元组，在相应命名空间和跟踪区域中查找。`struct nf_conn` 的 `tuplehash` 数组保存原始和应答两个方向，任一方向都能定位同一条连接。
2. 未命中时，`init_conntrack()` 可为这个包分配未确认对象，准备原始方向和应答方向的键，并把当前 skb 与相应跟踪信息关联。两个方向属于同一个连接对象。协议跟踪在这份对象上维护状态，首包是否能最终通过确认还取决于后续路径。
3. 普通本机交付和发往出口的包分别可在 `LOCAL_IN` 和 `POST_ROUTING` 的确认处理处进入确认流程。`__nf_conntrack_confirm()` 对新项检查冲突并把两个方向加入哈希表。提前被过滤掉的首包不保证留下已确认条目。

## 3. 映射怎样影响两个方向

以 [第 42 章](../part04-linux-router/42-nat-and-hairpin.md)的 IPv4 伪装为例。假设 A 用 UDP 53002 查询 B 的 53 端口，用 P 表示 R 选定的外侧源端口。

| 位置或查询键 | 源 → 目的 |
| --- | --- |
| 原始方向键，也是 R 左侧收到的请求 | `192.0.2.1:53002 → 198.51.100.2:53` |
| R 右侧发出的请求 | `198.51.100.254:P → 198.51.100.2:53` |
| 应答方向键，也是 R 右侧收到的答复 | `198.51.100.2:53 → 198.51.100.254:P` |
| R 左侧发出的答复 | `198.51.100.2:53 → 192.0.2.1:53002` |

`nf_nat_inet_fn()` 在相应转换尚未初始化时查找绑定。`masquerade` 根据出口选择地址，`nf_nat_setup_info()` 选择元组，必要时用 `nf_conntrack_alter_reply()` 调整应答键并设置状态。没有选中转换时也可建立空绑定，表示这一方向的选择已经完成。

已有绑定的后续报文可直接使用 `nf_nat_packet()`。`nf_nat_manip_pkt()` 通过反转另一方向元组得到目标，原方向改源，对应回包改目的。因此 NAT 规则的计数不能代表所有被改写的数据包，修改规则后也要区分新旧连接。

### 固定元组与新元组为什么得到不同结果

假设伪装已为 `53002` 建立绑定，收到答复后用同一个源端口和目标继续发送。连接跟踪可命中同一原始方向键，NAT 使用已有绑定改写，端口 P 保持这条连接的值。新的 UDP 源端口会形成不同的元组，需要另做跟踪与转换选择。

| 状态 | 可以推导的结果 |
| --- | --- |
| 已确认且已初始化相应转换 | 继续经过 NAT 挂接点时使用原映射。只删除匹配规则不会立刻清除这条连接的绑定 |
| 确认前已被过滤掉 | 有可能创建过未确认对象，普通已确认表中不一定能看到。下一次请求需重新判断 |
| 查找命中应答方向 | 根据方向选择逆向转换。在本例中改写目标，再查询发往 A 的路由 |
| 跟踪条目已过期 | 后续报文失去原绑定。首个能建立新跟踪的包按当时规则处理 |

`nf_nat_setup_info()` 分别记录绑定已初始化和实际发生地址转换的状态。一个已初始化的空绑定同样可以避免对后续报文重复查 NAT 规则。回包仍应经过持有相同连接与绑定的处理路径，否则目标可能保持 R 的外侧地址。相关回程问题见[第 42 章](../part04-linux-router/42-nat-and-hairpin.md)。

### 首包被拒绝后，为什么重试仍可能重新选映射

在普通入站转发路径，连接跟踪可能先为新元组分配尚未确认的对象，DNAT 也可以先为本包准备目标变换。若包随后在 forward 过滤中被丢弃而从未到达确认点，不能把这次暂存状态当作已发布、可供后继包共同查找的长期映射。下一次相同元组重试可能重新经历新流判断。

与之对照，若首包已正常通过确认且跟踪项仍存活，单改 NAT 规则并不等于重写这条已有映射。两种情况下都可能见到首包的变换前后字段，差异在于跟踪对象是否被确认。核对时将建项、设映射、过滤和确认分开，再用全新元组与已确认元组做对照。应用是否收到回复还取决于后续回程。

## 4. 内核源码索引与参考资料

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`nf_nat_setup_info()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_nat_core.c?h=v6.1.194#n580)、[`nf_nat_inet_fn()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_nat_core.c?h=v6.1.194#n714)、[`nf_nat_manip_pkt()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_nat_proto.c?h=v6.1.194#n419) | 按方向初始化绑定、重用映射及改写目标 |
| [`include/net/netfilter/nf_conntrack.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/netfilter/nf_conntrack.h?h=v6.1.194#n75)、[`net/netfilter/nf_conntrack_proto.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_conntrack_proto.c?h=v6.1.194#n228)、[`net/netfilter/nf_conntrack_core.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_conntrack_core.c?h=v6.1.194#n1888) | 两方向索引、处理时机与确认 |
| [`net/netfilter/nft_masq.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nft_masq.c?h=v6.1.194#n98)、[`net/netfilter/nf_nat_masquerade.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_nat_masquerade.c?h=v6.1.194#n28) | IPv4 伪装表达式和出口地址选择 |
| [`net/netfilter/nf_nat_core.c` 第 580 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_nat_core.c?h=v6.1.194#n580)、[`net/netfilter/nf_nat_core.c` 第 714 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_nat_core.c?h=v6.1.194#n714)、[`net/netfilter/nf_nat_proto.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_nat_proto.c?h=v6.1.194#n419) | 绑定、应答键调整和逐包改写 |

## 5. 基础验证

按[软件路由器实验](../labs/linux-router/README.md)步骤 C、D 操作。在 B 缺少返回 A 的路由时先用 53004 做对照，增加受限伪装后换 53002 建立新流。趁记录仍存在，查看两个方向的连接元组并填写上表的 P。

**预期结果**为未转换组收不到答复，转换组中 B 直接回复 R 的右侧地址，A 仍在原端口接收。P 可能与 53002 相同，端口保持不变也可能发生地址转换。按原步骤恢复路由、删除实验专用表并清理空间。

## 6. 本章小结

未确认对象允许首包处理形成映射，两个方向的键使回包可被找到。建立绑定、确认条目和逐包改写要分别观察。

## 7. TODO

- [ ] 在固定五元组的连续 UDP 流中比较 NAT 规则计数与普通转发计数，再换源端口建立新流。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](71-netfilter-and-nf-tables-internals.md) · [下一章](73-qdisc-internals.md)
