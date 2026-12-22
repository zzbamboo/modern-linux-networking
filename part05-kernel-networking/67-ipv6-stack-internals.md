# 第 67 章 IPv6 协议栈实现

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`、iputils `20250605` 资料，实际版本待记录。
> 实验状态：Linux 实验未验证。

## 1. 概述

把 IPv6 基本首部的 `Next Header` 当成传输层协议号，会在带扩展首部时找错位置。[第 25 章](../part03-layer3/25-ipv6-addressing-and-extension-headers.md)给出报文格式，本章看内核如何保存下一个解析位置，以及本地交付与转发在哪一步分开。

## 2. 先处理基本首部，再分派

`ipv6_rcv()` 调用 `ip6_rcv_core()`，检查基本首部、版本、地址与长度等。若基本首部直接指向逐跳选项，入口会调用 `ipv6_parse_hopopts()`。载荷长度为零且带逐跳选项时要考虑巨型载荷选项，不能一律按空载荷截断。

普通单包经过 `PRE_ROUTING`，在 `ip6_rcv_finish_core()` 中按需调用 `ip6_route_input()`。结合 `dst_input()` 继续追踪，普通本地单播可到 `ip6_input()`，跨接口单播可到 `ip6_forward()`。

| 本地交付时的对象 | 如何推进 |
| --- | --- |
| `IP6CB(skb)->nhoff` | 保存指示下一首部类型的那个字节相对网络首部的偏移。初始值指向基本首部的 `nexthdr` |
| `skb->transport_header` | 标示当前待处理首部的位置。遇到扩展首部时还要继续推进 |
| `inet6_protos` | `ip6_protocol_deliver_rcu()` 以类型号查处理程序，扩展首部处理成功后可重新分派 |

以“基本首部 → 目的选项 → UDP”为例。`ipv6_destopt_rcv()` 校验长度、解析选项，成功后推进当前首部位置并更新 `nhoff`。重新分派时读取的是目的选项里的下一首部字段。分片首部另由 `ipv6_frag_rcv()` 处理，不能把每片都当作完整 UDP 数据报。

## 3. 转发与本机发送

普通 IPv6 路由器为非本机目的转发时，无须像终点那样沿整条首部链找到最终的 TCP 或 UDP 接收者。`ip6_forward()` 在常规软件路径检查转发条件、Hop Limit 和可用 MTU。跳数不足可能触发 Time Exceeded，超出适用 MTU 可触发 Packet Too Big。成功分支取得可写首部、减小 Hop Limit，再到 `FORWARD`；本地交付则另按 Next Header 分派。

本机发送可从 `ip6_local_out()` 追踪 `LOCAL_OUT` 和 `dst_output()`。普通 `ip6_output()` 处理后路由挂接点。路由器不会替源主机对普通转发 IPv6 包执行分片。

### 用偏移核对一条本地首部链

以网络首部起点为 0。假设目的选项首部只占 8 字节，包含的选项及长度均有效。这个例子没有逐跳选项、路由首部或分片首部。

| 阶段 | `nhoff` 指向的字节 | 当前待处理首部相对网络首部的位置 |
| --- | --- | --- |
| 初始化基本首部之后 | 6，其值为 60，指示目的选项 | 40 |
| 目的选项处理成功之后 | 40，其值为 17，指示 UDP | 48 |
| UDP 分派 | 仍可用 40 定位指示 UDP 的字节 | UDP 端口从 48 开始 |

选项首部的 `Hdr Ext Len` 以 8 字节为单位且不计第一个 8 字节，所以值为 0 时推进 8，值为 1 时应推进 16。若包只容纳 8 字节，却声明 16 字节，`ipv6_destopt_rcv()` 在尝试拉取完整首部时失败，UDP 查找不会发生。若配置对目的选项长度设了更小限制，还要通过该限制。

把目的改为 R 右侧的另一台主机后，R 的普通转发路径通常不执行上面的本地 UDP 分派。MTU 和 Hop Limit 的检查仍会影响报文能否从右侧出去。这也是[双栈实验](../labs/dual-stack-routing/README.md)用两侧抓包验证的边界。

### 相同的 Hop Limit 为何得到两种结果

设 R 在同一 IPv6 接口收到两份基本首部有效、Hop Limit 都为 1 的单播包。一份目的为本机普通地址，路由将其交给本地输入，之后才需要按 Next Header 找到本地上层处理者。另一份目的在后方链路，进入转发处理后，跳数检查阻止它再经过一跳，在符合条件时生成 ICMPv6 Time Exceeded。因此收到 Hop Limit 为 1 的包本身并非格式错误。

用两侧抓包分析后一种情况时，返回差错是新生成的包，具有自己的 IPv6 基本首部，引用部分才包含原包的目标。即使出口没出现原请求，仍可能从来向接口看到返回的错误。先按路由类型区分本地与转发，再解释首部字段，避免把只在转发时生效的检查套到本地服务上。[Linux `v6.1.194` 的 IPv6 转发](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ip6_output.c?h=v6.1.194#n562)

## 4. 内核源码索引与参考资料

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [IPv6 分派循环](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ip6_input.c?h=v6.1.194#n363)、[`ipv6_destopt_rcv()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/exthdrs.c?h=v6.1.194#n301) | 类型字段偏移、首部长度检查与重复分派 |
| [`net/ipv6/ip6_input.c` 第 149 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ip6_input.c?h=v6.1.194#n149)、[`net/ipv6/route.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/route.c?h=v6.1.194#n2581) | 长度、逐跳选项、入站路由与目的对象 |
| [`net/ipv6/ip6_input.c` 第 363 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ip6_input.c?h=v6.1.194#n363)、[`net/ipv6/exthdrs.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/exthdrs.c?h=v6.1.194#n301)、[`net/ipv6/reassembly.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/reassembly.c?h=v6.1.194#n327) | 下一首部字段位置、目的选项推进和分片处理 |
| [`net/ipv6/ip6_output.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ip6_output.c?h=v6.1.194#n509)、[`net/ipv6/output_core.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/output_core.c?h=v6.1.194#n130) | 转发与本机输出的不同入口 |

## 5. 基础验证

按[双栈转发实验](../labs/dual-stack-routing/README.md)步骤 B、C、E 对照正常、跳数耗尽和超出出口 MTU 的请求。无扩展首部时，40 字节 IPv6 基本首部加 8 字节 Echo 首部，再加 1352 或 1353 字节载荷，分别得到 1400 或 1401 字节。

**预期结果**为 Hop Limit 为 1 的跨网段请求不会从 R 右侧转发。出口 MTU 降为 1400 后，若首个超限请求到达 R，预期收到过大差错。随后源主机可能按已学到的 MTU 提前拒发。恢复 MTU 并按实验页清理。此实验未构造扩展首部。

## 6. 本章小结

跟踪扩展首部时分别记录类型字段的位置和当前待处理的位置。转发故障则先定位入站路由、跳数和包长。

## 7. TODO

- [ ] 用包含目的选项的合法测试报文核对偏移推进，记录与普通 UDP 报文的差异。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](66-ipv4-stack-internals.md) · [下一章](68-fib-and-ip-forwarding-internals.md)
