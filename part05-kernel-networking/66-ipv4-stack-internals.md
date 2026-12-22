# 第 66 章 IPv4 协议栈实现

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：同版 IPv4 源码，查询与探测沿用单跳实验。
> 实验状态：Linux 实验未验证。

## 1. 概述

R 收到两个请求，一个目标是它的 `192.0.2.254`，另一个目标是 B 的 `198.51.100.2`。两者从同一接口进入，都通过 IPv4 基本检查。决定是否交给本地协议的关键是附在 skb 上的目的对象及其输入方法。

## 2. 接收检查与输入分派

以普通 IPv4 单播、无隧道和快速转发为范围。下图是单包主路径的简化，省略错误、异步排队和重注入分支。

```mermaid
flowchart TD
    A["ip_rcv 与 ip_rcv_core"] --> B["PRE_ROUTING"]
    B --> C["ip_rcv_finish_core 确保路由有效"]
    C --> D{"dst_input 调用哪个方法"}
    D -->|本地| E["ip_local_deliver"]
    E --> F["必要时重组，再经 LOCAL_IN"]
    F --> G["按 Protocol 分派"]
    D -->|转发| H["ip_forward"]
    H --> I["检查 TTL 与 MTU，经过 FORWARD"]
    I --> J["dst_output"]
```

`ip_rcv_core()` 先保证首部可访问，再检查版本、首部长度（IHL）、首部校验和和总长度。总长度小于首部长度会失败，超出 IP 总长度的链路填充可裁掉。无效包可能在进入 `PRE_ROUTING` 前就被丢弃。

`ip_rcv_finish_core()` 可尝试早期分用，若没有有效目的信息才调用 `ip_route_input_noref()`。`dst_input()` 调用目的对象的输入回调。批量接收也会执行共同检查，但可利用前一个包提供的路由提示。

## 3. 本地交付与本地输出

本地交付遇到仍为分片的报文时，`ip_local_deliver()` 先尝试重组。若其他功能已提前重组，这里无需重复。经过 `LOCAL_IN` 后，`ip_protocol_deliver_rcu()` 按协议号寻找接收者。TCP、UDP 在此之后还要按各自规则查套接字。

本机生成的应答是新的报文。普通 `__ip_local_out()` 设置总长度、计算 IPv4 首部校验和并经过 `LOCAL_OUT`。允许继续时由 `dst_output()` 分派。普通单播的 `ip_output()` 在通常条件下经过 `POST_ROUTING`，然后检查分段、分片及邻居输出。转发包可汇入输出路径，但不因发出接口就变成本地生成。

### 同一入口，在哪一步改变结论

设 R 左口收到发给 `192.0.2.254` 的 Echo 请求。未配置地址转换或特殊路由时，入站路由得到本地目标，输入回调走 `ip_local_deliver()`。ICMP 处理程序若生成应答，应答另查输出路径。若请求目的改为 `198.51.100.2`，路由指向 R 右口，转发检查允许后原请求的 TTL 减 1。抓包可用 ICMP 标识符及序号对齐这个请求。

| 改变的条件 | 影响发生在哪一步 |
| --- | --- |
| 声明的总长度大于 skb 内已有的 IPv4 数据 | `ip_rcv_core()` 检查首部后发现数据不足，不能把半份声明长度的包交给上层。反方向若有链路填充则可裁剪，见下文的 29 字节算例 |
| 入站目的转换把原目的改为 B | 普通入站查路发生在 `PRE_ROUTING` 之后，结果可能变成转发。见[第 72 章](72-conntrack-and-nat-internals.md) |
| 首部校验通过，但 UDP 校验随后失败 | IPv4 可以到达本地协议分派，失败发生在 UDP 接收环节 |
| 分片已由启用的 IPv4 Netfilter 重组在入口合并 | `ip_local_deliver()` 可处理已经重组的 skb。只走本地交付时，则在 `LOCAL_IN` 前处理尚存的分片 |

这几个例子需要不同的证据。入口抓包只能确认数据到达。路由查询用于解释走哪条分支，转发计数和两侧抓包用于确认实际提交。重组条件和注册次序见[挂接点](71-netfilter-and-nf-tables-internals.md)。

### 首部校验通过，为什么仍要按总长度裁剪

设网卡交来一份有效 IPv4 包，IHL 为 5，总长度为 29，链路为满足最小以太网帧长附加了填充。接收代码先确认能读到首部并验证校验和，再比较声明长度与可用数据。多出来的链路字节可以裁去，传输层起点在网络首部之后 20 字节。这样 UDP 看到的范围只包含自己的首部和有效载荷。

若反过来总长度宣称 60 字节，skb 却只包含 40 字节 IP 数据，就无法靠裁剪修复，包应在普通本地交付或转发之前被拒绝。两个包都可能被靠前的捕获点看见，后续计数却不同。读路径时把“有足够字节容纳所声明的包”和“删除包末尾额外字节”区分开来。[Linux `v6.1.194` 的 IPv4 入站校验](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_input.c?h=v6.1.194#n502)

## 4. 内核源码索引与参考资料

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`ip_rcv_core()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_input.c?h=v6.1.194#n462)、[批量入站完成处理](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_input.c?h=v6.1.194#n600)、[IPv4 Netfilter 重组挂接点](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/netfilter/nf_defrag_ipv4.c?h=v6.1.194#n92) | 首部和长度检查、路由提示、可选的提前重组 |
| [`net/ipv4/ip_input.c` 第 462 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_input.c?h=v6.1.194#n462)、[`net/ipv4/ip_input.c` 第 323 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_input.c?h=v6.1.194#n323) | 基本校验、早期分用、路由和批量接收 |
| [`include/net/dst.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/dst.h?h=v6.1.194#n455)、[`net/ipv4/route.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/route.c?h=v6.1.194#n1938)、[`net/ipv4/ip_input.c` 第 248 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_input.c?h=v6.1.194#n248) | 输入与输出回调、本地重组和协议分派 |
| [`net/ipv4/ip_forward.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_forward.c?h=v6.1.194#n86)、[`net/ipv4/ip_output.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_output.c?h=v6.1.194#n99) | 转发入口、本机输出及发送前处理 |

## 5. 基础验证

复用[IPv4 单跳实验](../labs/ipv4-forwarding/README.md)，在 R 上先做两次带 `iif r0` 的路由查询，再用相同初始 TTL 发出两组请求。[第 74 章](74-kernel-network-debugging-and-regression.md)补充跟踪事件。

**预期结果**为请求 R 时只在左侧看到请求和本地应答。请求 B 时两侧可用 ICMP 标识符、序号及地址对齐同一请求，TTL 从 8 变到 7。应答的 TTL 单独记录。按实验页清理，不把路由查询当成实际发包。

## 6. 本章小结

入口检查决定报文能否继续，目的对象决定本地或转发分支。分析应答时需重新从输出路径开始。

## 7. TODO

- [ ] 用可控分片对比仅本地重组和启用连接跟踪后的较早重组位置。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](65-neighbor-state-machine.md) · [下一章](67-ipv6-stack-internals.md)
