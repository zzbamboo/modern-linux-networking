# 第 65 章 Neighbor 子系统与邻居状态机实现

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`、iputils `20250605` 资料，实际版本待记录。
> 实验状态：Linux 实验未验证。

## 1. 概述

[第 26 章](../part03-layer3/26-arp-ndp-and-neighbors.md)中，第一次访问下一跳可能先看到地址解析，隔了一段时间再访问，邻居显示 `STALE` 却仍能发包。区别在于“有没有可用链路层地址”和“最近是否确认了可达性”是两个判断。

## 2. 通用对象与协议方法

`struct neighbour` 把协议地址、设备、链路层地址 `ha` 和邻居不可达检测（NUD）状态 `nud_state` 联系起来。`confirmed` 表示可达性确认时间，`used` 记录使用情况。转发到远端时，应按路由选择的下一跳查找该对象。

IPv4 地址解析协议（ARP）的 `arp_tbl` 与 IPv6 邻居发现（ND）的 `nd_tbl` 复用通用框架。探测分别由 `arp_solicit()` 与 `ndisc_solicit()` 等方法实现。应答处理还要经过各自的协议检查，不能把收到任意 ARP 或邻居通告都解释为确认可达。例如 `arp_process()` 更新已有映射时，ARP 请求或广播应答按 `NUD_STALE` 提交更新。

## 3. 谁推动状态变化

| 当前情况 | 触发条件与后果 |
| --- | --- |
| 没有可用映射 | `__neigh_event_send()` 在允许探测时进入 `INCOMPLETE`。待发 skb 可排入 `arp_queue`，首次解析失败可能影响多包 |
| 映射变为有效 | `__neigh_update()` 处理状态和地址更新，原先无效的条目变为有效时可取出等待包继续输出 |
| `REACHABLE` 的确认过期 | `neigh_timer_handler()` 根据最近使用时间转入 `STALE`，或直接进入 `DELAY` |
| 使用 `STALE` 映射 | 可用原地址发包并转入 `DELAY`。若获得新确认可恢复，否则进入 `PROBE` 主动探测 |
| 探测达到上限 | `INCOMPLETE` 或 `PROBE` 可进入 `FAILED`，执行失败处理。以后新流量仍可触发解析 |

`arp_queue` 虽沿用了 ARP 的名字，却属于通用邻居对象。不同最终目的只要共享出口和下一跳，就可能共用这一条未解析队列；同一下一跳地址放在另一个设备上则属于另一邻接。出口只有探测包时，应先用路由结果定位实际等待的邻居，再按下文的字节记账解释哪些包能够留下。

### 解析失败和旧映射探测失败

在 R 到 B 的路由保持不变的情况下，分别考虑两个起点。

- 从无映射开始，队列内已有两个 `truesize` 各为 2048 字节的 skb，假设上限为 4096 字节且还未收到应答。第三个同样大小的 skb 到达时，旧包从队头淘汰，新包排到末尾。4096 字节在这里是内存记账值。若队列已空而新包单独就超过限制，本版本的代码仍可接纳这个新包。
- 从已有 `STALE` 映射开始，第一次发送可以使用缓存的 MAC，并进入 `DELAY`。如果此后没有获得充分确认，定时器再转入 `PROBE`。因此旧地址已经变化时，出口可以先看到发往旧 MAC 的数据，随后才出现邻居探测。

`NUD_VALID` 包含 `STALE`、`DELAY` 和 `PROBE`。`NUD_CONNECTED` 的范围更窄，可供满足条件的缓存头部快路径选择。用 `ip neigh` 记录状态时，同时保存下一跳、设备和探测时间，才能解释同一时刻为何既有数据又有探测。

### 队列限额会先影响谁

两个远端前缀都经同一以太网网关。当网关 MAC 未知时，发往不同最终 IP 的 skb 可以共同等待同一个邻居条目。Linux 在这条未解析队列上按 skb 的 `truesize` 记账。新包到来、现有占用加新包超出阈值时，会尝试从队首腾出空间再入队。应用载荷都是 100 字节，并不意味着每个等待项只占 100 字节。[Linux `v6.1.194` 的未解析队列](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/neighbour.c?h=v6.1.194#n1228)

若一次 ARP 最终成功，队列中仍保留的包才有机会继续输出，先前被腾掉的包不会因网关恢复而重新出现。由此可推导出一种容易误诊的现象：去两个不同服务器的首批请求一起超时，而随后两个服务同时恢复。可先验证它们是否共享出口和下一跳，再分别调查上层重试。

## 4. 内核源码索引与参考资料

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`NUD_VALID` 与 `NUD_CONNECTED`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/neighbour.h?h=v6.1.194#n38)、[限制未解析队列](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/neighbour.c?h=v6.1.194#n1226) | 可用映射、快速发送条件及按字节淘汰 |
| [`include/net/neighbour.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/neighbour.h?h=v6.1.194#n137)、[`net/core/neighbour.c` 第 1087 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/neighbour.c?h=v6.1.194#n1087) | 设备、状态、时间戳和定时器 |
| [`net/core/neighbour.c` 第 1176 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/neighbour.c?h=v6.1.194#n1176)、[`net/core/neighbour.c` 第 1302 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/neighbour.c?h=v6.1.194#n1302) | 发送触发、排队、有效映射更新与等待包释放 |
| [`net/ipv4/arp.c` 第 333 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/arp.c?h=v6.1.194#n333)、[`net/ipv4/arp.c` 第 930 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/arp.c?h=v6.1.194#n930)、[`net/ipv6/ndisc.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ndisc.c?h=v6.1.194#n739) | 两个协议族的探测和应答处理 |

## 5. 基础验证

按[双栈转发实验](../labs/dual-stack-routing/README.md)步骤 A、B，只清除指定邻居，先访问 R，再访问 B。分别在 A 的 `a0` 和 R 的 `r1` 记录邻居项，并重复一次访问。

**预期结果**为 A 解析 R 的地址，R 在右侧解析 B。已有可用映射时后续请求不必逐包等待 ARP 或邻居请求。状态快照可能错过短暂的 `INCOMPLETE`，可结合报文时序判断。按原步骤停止抓包并清理。

## 6. 本章小结

解析决定有没有可用地址，确认和探测决定何时需要重新验证。等待包和定时器把控制报文的结果传回数据路径。

## 7. TODO

- [ ] 在可控的无应答链路记录探测次数、等待包释放及下一次访问的状态变化。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](64-bridge-and-vlan-internals.md) · [下一章](66-ipv4-stack-internals.md)
