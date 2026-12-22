# 第 40 章 nftables 规则体系、集合与双栈防火墙

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：nftables `v1.0.6`。
> 实验状态：未验证。

## 1. 概述

把“内网能用 DNS，外网不能用”写成策略前，要先确定 DNS 服务在哪里。限制 R 的监听服务要管 `input`。限制客户端能直接询问哪些上游要管 `forward`。以下按[第 39 章](39-netfilter-packet-path.md)的两个位置分别建规则。

## 2. 规则集的组成

| 对象 | 作用 | 本篇示例 |
| --- | --- | --- |
| 地址族与表 | 表属于一个地址族，并为链、集合等对象提供命名范围；基础链挂到路径上以后，规则才会处理报文 | `inet` 可共用双栈控制逻辑，`ip` 仅处理 IPv4；在 `inet` 中匹配 IPv4 地址字段仍只会命中 IPv4 包 |
| 基础链 | 用类型、挂接点、优先级和默认策略接入路径 | `type filter hook forward priority filter; policy drop;` |
| 普通链 | 复用一组规则，无独立挂接点 | `jump` 调用后可返回下一条，`goto` 不保留本层返回点 |
| 规则 | 从左向右匹配并执行语句 | 前置条件匹配才执行后面的 `counter` 和裁决 |
| 集合（Set） | 判断某个有类型的键是否属于允许范围 | 将可使用 DNS 的客户端地址与规则分开维护 |
| 映射（Map） | 对键查值，可用裁决映射选择动作 | 多个入口分别跳到不同处理链 |

规则中的匿名集合如 `{ tcp, udp }` 随规则维护。命名集合通过 `@` 引用，允许独立增删元素。IPv4 与 IPv6 地址键类型不同，不能因为表是 `inet` 就放进同一个单地址类型的集合。

## 3. 读一条双栈策略

[软件路由器实验](../labs/linux-router/README.md)步骤 B 中，两个集合 `clients4`、`clients6` 分别存放 A 的地址。按下列顺序阅读输入策略。

1. 识别回环和必要的 IPv6 邻居请求、通告。邻居发现可能使用链路本地地址，重复地址检测还可能从未指定地址发出，不能要求这些报文先命中业务地址集合。
2. 对无效状态单独计数并丢弃，允许已建立流量和相关差错。新业务再检查入接口、地址集合、传输协议与端口。
3. 未获授权的包记入拒绝计数。基础链末尾保留默认丢弃策略，即使删掉末条显式丢弃规则也不自动放行。

`ip saddr` 只选择 IPv4，`ip6 saddr` 只选择 IPv6。`meta l4proto { tcp, udp } th dport 53` 先限制传输协议，再读目的端口。单独读取传输首部偏移可能误解其他协议字段。`ip6 nexthdr` 只检查 IPv6 基本首部的下一个首部，存在扩展首部时尤其要注意。

### 3.1 修改一个客户端元素后，哪一条规则会先生效

设 A 已与 R 建立 TCP DNS 连接。管理员从 `clients4` 删除 A，随后 A 用另一个源端口发起新连接。新 SYN 没有已建立状态，也无法再命中 IPv4 集合，预期落到输入链末尾。原连接的后续 TCP 包在到达集合规则前，就可能命中 `ct state established`。IPv6 集合独立维护，同一终端的 IPv6 查询还可照常通过。

如果策略要求立即撤销现有访问，应在状态放行之前增加符合撤销范围的裁决，并考虑已有卸载条目。决定规则顺序前，要说明授权以每包还是以连接建立时为准。连接状态和快速路径分别见[第 41 章](41-conntrack-and-flow-marks.md)与[第 50 章](50-flowtable.md)。

命名集合还能表示前缀范围，使用 `flags interval` 的集合可存区间元素。若要按“来源地址和目的端口”同时授权，应让两字段组成同一个键，或把不同服务分别匹配。将地址和端口各放入独立允许集合时，通过条件是两集合的组合，可能多放行未约定的地址与端口配对。目标是返回可复用的标签或裁决时，再使用映射。见 nftables `v1.0.6` 的规则集手册。

### 3.2 普通链里的 return 会把裁决交给谁

设一个基础链按顺序执行三步：先对指定 LAN 接口 `jump` 到普通链检查客户端集合，再接受允许的 DNS，最后走默认丢弃策略。普通链若对未命中的元素执行 `return`，求值会返回调用它的基础链，从跳转之后继续。于是漏列的客户端仍可能命中后面的 DNS 接受规则。若在普通链直接作出 `drop` 裁决，该包不会返回调用点继续求值。

`goto` 也能把执行转到另一条链，但不为当前位置保留像 `jump` 那样的返回点。审查一组规则时可以沿实际分支在纸上标出调用和返回，写清哪个条件只是“不适用本规则”、哪个条件已经作出裁决。再结合基础链优先级分析其他链能否继续处理，才能从规则文本推导访问结果。[nftables `v1.0.6` 裁决语句](https://git.netfilter.org/nftables/tree/doc/statements.txt?h=v1.0.6)

## 4. 从小型实验到实际网关

实验中 R 的输出未限制，转发只允许示例业务。实际网关还要按接口和角色审查以下控制流量。

- IPv6 需要邻居发现。提供或接收路由器通告时，分别处理路由器请求和通告，限制接收方向。路径 MTU 发现依赖可达的 Packet Too Big 等差错，见[第 27 章](../part03-layer3/27-icmp-and-icmpv6.md)。
- 动态地址分配的初始请求可能没有普通单播源地址。按[第 43 章](43-dhcp-and-prefix-delegation.md)区分客户端、服务器和中继，不能套用已分配地址集合。
- 如果默认拒绝 `output`，连 R 主动发起的上游 DNS、探测和必要控制报文也要明确授权。管理访问应另列来源和端口。

`nft -c -f` 可在目标环境检查批次，`nft -f` 提交规则。同一批次可一起更新规则和它引用的集合，避免分多次操作时暴露中间策略。检查与提交是两次调用，期间规则集仍可能被其他管理程序更新。提交后应回读实际规则、默认策略和正反向流量。完整实验只创建自己的表。

## 5. 内核源码索引

Linux `v6.1.194` 在 [`nf_tables_core.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_tables_core.c?h=v6.1.194) 的 `nft_do_chain()` 中处理规则遍历、跳转、返回和基础链策略。[`nft_lookup.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nft_lookup.c?h=v6.1.194) 的 `nft_lookup_eval()` 对照集合查询。命令解析属于用户空间的 `nft`。

## 6. 基础实验

按[软件路由器实验](../labs/linux-router/README.md)步骤 B、C 验证允许与拒绝方向。另在 R 查看两个集合及规则句柄。

```sh
sudo ip netns exec mln-router nft list set inet mln clients4
sudo ip netns exec mln-router nft list set inet mln clients6
sudo ip netns exec mln-router nft -a list table inet mln
```

**预期结果**为 A 可分别通过两个地址族询问 R，B 从 WAN 访问同一个 LAN 监听地址时落入输入拒绝规则。比较拒绝计数前后的差值，排除服务未启动导致的超时。结束后按实验页清理。

## 7. 本章小结

先用挂接点区分服务和转发，再用集合描述允许的对象。双栈可以共用控制逻辑，但每个地址族都需要独立验证控制报文和业务流量。

## 8. TODO

- [ ] 对比移除集合元素前后的新查询和已建立连接，记录状态放行规则对策略生效时间的影响。

## 9. 参考资料

- nftables `v1.0.6` [规则、集合和映射](https://git.netfilter.org/nftables/tree/doc/nft.txt?h=v1.0.6)、[元数据表达式](https://git.netfilter.org/nftables/tree/doc/primary-expression.txt?h=v1.0.6)、[传输首部表达式](https://git.netfilter.org/nftables/tree/doc/payload-expression.txt?h=v1.0.6)与[规则语句](https://git.netfilter.org/nftables/tree/doc/statements.txt?h=v1.0.6)。
- [RFC 4890](https://www.rfc-editor.org/rfc/rfc4890.html) 第 4 节区分本机与转发的 ICMPv6 过滤，[RFC 6092](https://www.rfc-editor.org/rfc/rfc6092.html) 讨论 IPv6 边缘设备的安全策略。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](39-netfilter-packet-path.md) · [下一章](41-conntrack-and-flow-marks.md)
