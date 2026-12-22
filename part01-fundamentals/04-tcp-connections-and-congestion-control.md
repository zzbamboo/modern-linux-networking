# 第 4 章 TCP 连接管理、可靠传输与拥塞控制

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已核对 TCP 状态、确认、RACK/TLP 和拥塞控制入口。
> 软件与文档版本：RFC、Linux 6.1 系列文档、iproute2 `v6.1.0`；实验安装版本待记录。
> 实验状态：未验证；没有实测抓包、状态变化或性能数据。

## 1. 概述

[第 3 章](03-ethernet-ip-tcp-udp-overview.md)介绍了 TCP 的字节流服务。一次传输中，客户端已经连上，接收端却迟迟拿不到完整请求。发送端可能在等丢失数据的确认，也可能受接收窗口限制。本章用握手、序号缺口和窗口三个例子说明两端如何建立连接、修复缺口并限制发送量。

以下先解释通用协议机制，再介绍 Linux 的观察入口。完整 Socket 编程和 Linux TCP 实现分别在[第 11 章](11-socket-programming-and-event-driven-io.md)与[第 69 章](../part05-kernel-networking/69-tcp-stack-and-congestion-control-internals.md)展开。

## 2. 基本概念

| 概念 | 含义 |
| --- | --- |
| 连接 | 两个 TCP 端点维护的双向通信状态；常用本地/远端 IP 与端口组成的四元组描述，需结合网络命名空间等上下文 |
| 序号（Sequence Number，SEQ） | 标识一个方向中字节流的位置，使用 32 位循环序号空间 |
| 确认号（Acknowledgment Number，ACK） | 累计确认时，表示接收端下一步期望的连续字节序号 |
| 最大报文段大小（Maximum Segment Size，MSS） | TCP 载荷大小的限制，不包含 TCP/IP 首部，不等同于接口 MTU |
| 往返时间（Round-Trip Time，RTT） | 从发送到获得相应确认的时间，用于时延估计等 |
| 重传超时（Retransmission Timeout，RTO） | 重传定时器使用的超时间隔，由 RTT 等信息估计 |
| 接收窗口（Receive Window，rwnd） | 接收端通告的窗口，约束对端向本端发送的数据范围 |
| 拥塞窗口（Congestion Window，cwnd） | 发送端根据网络反馈维护的发送限制，不是 TCP 首部字段 |
| 慢启动阈值（Slow Start Threshold，ssthresh） | 在经典模型中帮助选择慢启动或拥塞避免的阈值，不是带宽测量结果 |

两个方向分别维护序号、确认和窗口。TCP 确认表示传输层接收进度，不表示应用已经读取数据或完成业务处理。基础语义见 [RFC 9293](https://www.rfc-editor.org/rfc/rfc9293.html)。

## 3. 工作原理

### 3.1 三次握手与连接状态

下面是普通主动打开与被动打开的概念时序；省略选项、重传、同时打开及 TCP Fast Open 等情况。

```mermaid
sequenceDiagram
    participant C as 客户端：主动打开
    participant S as 服务端：监听
    C->>S: SYN，SEQ=x
    Note over C: SYN-SENT
    S->>C: SYN+ACK，SEQ=y，ACK=x+1
    Note over S: SYN-RECEIVED
    Note over C: 验证 SYN+ACK 后进入 ESTABLISHED
    C->>S: ACK，SEQ=x+1，ACK=y+1
    Note over S: 收到最后的 ACK 后进入 ESTABLISHED
```

握手让双方同步初始序号并交换 MSS、窗口扩大、选择确认能力等选项。SYN 占用一个序号，纯 ACK 不占用序号。抓包中的相对序号是工具的展示方式，不能据此认为线上初始序号固定为 0。

前两个包让客户端知道服务端收到了自己的 SYN，也让客户端获得服务端的初始序号。第三个包把这一事实传回服务端。若最后的纯 ACK 丢失，客户端可以已经进入 `ESTABLISHED`，服务端仍在 `SYN-RECEIVED`。服务端再次发送 SYN+ACK 时，客户端可以再确认一次。抓包时要按方向比对序号，两端的状态快照可能暂时不同。

监听 Socket 与 `accept` 返回的已连接 Socket 职责不同：监听者可以继续等待新连接。`connect` 成功不意味着服务端应用已经执行到 `accept`，更不代表后续业务请求成功。协议状态见 [RFC 9293 第 3.3、3.5 节](https://www.rfc-editor.org/rfc/rfc9293.html#section-3.3)，应用接口见 [tcp(7)](https://man7.org/linux/man-pages/man7/tcp.7.html)。

### 3.2 关闭、半关闭与复位

TCP 的两个方向可以分别结束。`shutdown(SHUT_WR)` 表示本端不再发送，仍可读取对端数据；对端读完此前的数据后，普通流式接收返回空字节串表示 EOF（End of File，流结束）。FIN 也占用一个序号。

| 场景 | 典型状态变化或含义 |
| --- | --- |
| 主动正常关闭 | `ESTABLISHED → FIN-WAIT-1 → FIN-WAIT-2 → TIME-WAIT → CLOSED` |
| 被动正常关闭 | `ESTABLISHED → CLOSE-WAIT → LAST-ACK → CLOSED` |
| `CLOSE-WAIT` 持续积累 | 对端已经结束发送，本地应用仍未完成相应关闭，需要检查应用读取和资源释放 |
| `TIME-WAIT` | 正常关闭中的保护状态，允许再次确认重传的 FIN，并减少旧连接报文干扰新连接 |
| RST（Reset，复位） | 异常终止或拒绝等场景使用，不能按正常 FIN 关闭解释 |

上述状态链是典型的顺序关闭。ACK 和 FIN 可以合并发送，也存在同时关闭；“四次挥手”不表示线上必然恰好四个包。通常主动正常关闭的一端进入 `TIME-WAIT`，并非固定由客户端承担。协议以两倍最大报文生存时间（Maximum Segment Lifetime，MSL）描述等待期，本章不据此推定 Linux 的具体时长或调参方法。见 [RFC 9293 第 3.6 节](https://www.rfc-editor.org/rfc/rfc9293.html#section-3.6)。

### 3.3 可靠传输：确认、排序与重传

TCP 通过校验和检测报文损坏，通过序号识别字节范围，再由确认、重传与接收端排序恢复连续字节流。校验和不提供加密或身份认证。

假设有三段各 1000 字节，第二段最初没有到达，接收端保留了乱序数据。以下为序号推演。

| 接收端收到的数据 | 累计 ACK | 此刻可以交给应用的新增字节 |
| --- | --- | --- |
| 第一段 `[1001, 2001)` | `2001` | 第一段 |
| 第三段 `[3001, 4001)` | `2001`，启用 SACK 时可另报告 `[3001, 4001)` | 连续范围未推进 |
| 第二段 `[2001, 3001)` 补齐缺口 | `4001` | 第二段及已缓存的第三段 |

| 机制 | 解决的问题 | 阅读抓包时的边界 |
| --- | --- | --- |
| 累计 ACK | 确认连续收到的字节范围 | 一个 ACK 可以覆盖多个报文段，不保证每段一个 ACK |
| 选择确认（Selective Acknowledgment，SACK） | 额外报告已收到的不连续字节块，帮助发送端定位缺口 | 使用前需在 SYN 中通告 SACK 能力；不取代累计 ACK |
| 超时重传 | 没有足够反馈时继续尝试交付 | RTO 不是固定 RTT；连续超时会退避 |
| 快速重传 | 在 RTO 到期前根据反馈判断可能丢失 | RFC 5681 的经典规则使用三个重复 ACK；乱序也可能产生重复 ACK |

如果丢失的是最后一段，后面没有数据到达，接收端便缺少产生新反馈的机会。尾部丢失探测（Tail Loss Probe，TLP）尝试在普通重传超时前发送新段或重传尾段，以促使对端返回确认。近期确认（Recent ACKnowledgment，RACK）利用确认反馈和发送时间，在给乱序预留一定时间后标记较早发送、仍未确认的数据。经典快速重传、基于时间的检测和重传定时器可产生相似的抓包现象。协议依据见 [RFC 5681](https://www.rfc-editor.org/rfc/rfc5681.html)、[RFC 6298](https://www.rfc-editor.org/rfc/rfc6298.html)、[RFC 2018](https://www.rfc-editor.org/rfc/rfc2018.html) 和 [RFC 8985](https://www.rfc-editor.org/rfc/rfc8985.html)。

TCP 在连接存续且能够恢复传输时向应用提供可靠有序字节流；网络长期不可达或端点退出仍可能使连接失败。一次成功的 `send` 主要说明本地接受了数据，业务交付需要应用自己的确认。

### 3.4 流量控制与拥塞控制

流量控制保护接收端，拥塞控制约束向网络注入的数据量。为解释窗口关系，统一使用字节单位并忽略恢复期等特殊处理，可写成：

```text
普通发送的未确认数据量上限 ≈ min(rwnd, cwnd)
可继续发送的数据量 ≈ max(0, min(rwnd, cwnd) - 已在途数据量)
```

实际发送还受应用供数、发送缓冲、节奏控制和队列等约束。窗口不是速率；只有在稳定、持续供数等条件下，窗口与 RTT 的比值才能帮助估计吞吐量限制。[RFC 5681](https://www.rfc-editor.org/rfc/rfc5681.html)给出了窗口与在途数据的基本关系。

例如发送端的 `cwnd` 折合 12 KiB、对端通告的 `rwnd` 为 8 KiB，已有 6 KiB 在途，此时还可继续发送约 2 KiB。若接收端及时读取并把窗口更新为 16 KiB，在其他条件相同时，还可发送约 6 KiB，限制转移到发送端的 `cwnd`。因此看到应用阻塞时，要分别检查接收窗口、在途数据以及发送端的拥塞控制状态。

| 控制过程 | 核心目的 |
| --- | --- |
| 慢启动（Slow Start） | 经典模型中 `cwnd < ssthresh` 时使用；持续供数等条件下窗口可随 ACK 反馈在每 RTT 内近似倍增，具体受 ACK 行为影响 |
| 拥塞避免（Congestion Avoidance） | 经典模型中窗口超过阈值后转入更平缓的增长；Reno 大致每 RTT 增加一个 MSS，其他算法可采用不同规则 |
| 快速恢复（Fast Recovery） | 经典模型在快速重传后以减小的窗口继续利用 ACK 反馈；与等待 RTO 后重新开始发送的过程不同 |

当窗口恰好等于 `ssthresh` 时，经典规范允许采用慢启动或拥塞避免。发生拥塞反馈后需要调整发送压力，但不能把特定算法的减窗比例当成所有 TCP 的统一常数。

Reno 的经典模型适合入门，但实际连接可能使用 CUBIC 等其他算法，不应把所有窗口变化写成 Reno 公式。CUBIC 的协议说明见 [RFC 9438](https://www.rfc-editor.org/rfc/rfc9438.html)；它取代 RFC 8312，并更新 RFC 5681。RFC 的描述不等于 Linux 6.1.194 已逐项实现该文档。

接收端通告零窗口表示暂时没有接收空间，不能直接归因于网络拥塞。TCP 窗口扩大选项可以扩大接收窗口的表达范围，但不会扩大发送端的拥塞窗口，见 [RFC 7323](https://www.rfc-editor.org/rfc/rfc7323.html)。

### 3.5 确认到了哪一层，重试就从哪一层开始

设 A 发来 800 字节请求，B 的 TCP 已发回覆盖这 800 字节的累计 ACK，服务进程随后才从 Socket 读取。A 能据此推进已确认的序号并释放相应的重传责任。即使 B 的进程此时退出，已经发出的 ACK 也不会撤回。若应用需要知道一次写操作是否生效，确认点必须设在对端处理该操作之后。

还有一种更难区分的情况。B 已完成操作并写出响应，但 A 在收到完整响应前断线。重新建立 TCP 会得到新的连接序号空间，旧连接里的 ACK 无法说明是否应再执行请求。只读查询可以重新发起；要求一次生效的业务可给请求分配稳定标识，在服务端保存处理结果并识别重试。重传同一序号范围由 TCP 处理，跨连接重试的语义由应用协议定义。[RFC 9293](https://www.rfc-editor.org/rfc/rfc9293.html#section-3.4)

## 4. Linux 实现概览

| 观察入口 | 用途与限制 |
| --- | --- |
| `ss -lnt` | 查看 TCP 监听端点；不能据此证明远端可达 |
| `ss -tin` | 查看 TCP 状态及可用的 RTT、MSS、cwnd 等信息；按实际版本和字段单位解释 |
| `tcpdump` | 观察握手、序号、ACK、选项与 FIN/RST；观察位置和卸载会影响展示 |
| `net.ipv4.tcp_congestion_control` | 查询新连接的默认拥塞控制选择；应用或监听 Socket 可作不同选择 |
| `net.ipv4.tcp_available_congestion_control` | 查询当前已注册的算法，未加载的模块不一定列出 |

这些入口依据 [ss(8)](https://man7.org/linux/man-pages/man8/ss.8.html)、[tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html)与 [Linux 6.1 IP Sysctl 文档](https://docs.kernel.org/6.1/networking/ip-sysctl.html)。默认算法由内核配置和运行设置共同决定，实验应记录实际值；本章不设置系统级 TCP 调优参数。

`ss` 中的 `cwnd` 展示通常以报文段为单位，不应直接与首部中的原始 16 位窗口值比较；接收窗口还需结合协商的扩大因子。拥塞控制选择、丢失检测与重传恢复属于不同职责，切换算法不代表替换整个 TCP 协议栈。

Linux 6.1.194 初始化网络命名空间时，将 `tcp_recovery` 的 RACK 检测位 `0x1` 置位，`tcp_early_retrans` 初始为 3。在启用相应检测位且使用 SACK 的路径上，确认处理可进入 RACK。TLP 调度检查 `tcp_early_retrans` 是否为 3 或 4、是否存在未确认报文、连接是否支持 SACK，以及拥塞状态是否为 `Open` 或 `CWR`。服务端的 Fast Open 握手尚未完成时也会跳过探测。随树文档说明 TLP 依赖 RACK 正常工作。抓包时应以运行值和实际连接选项为准。见 Linux `v6.1.194` [IP Sysctl](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/ip-sysctl.rst?h=v6.1.194)。

## 5. 内核源码索引

按 Linux `v6.1.194` 发布包核对以下入口。2026-12-18 补核尾部探测、RACK 选择和默认参数。

| 入口 | 已核对的处理位置 |
| --- | --- |
| [`net/ipv4/tcp_input.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_input.c?h=v6.1.194#n3885) | `tcp_ack()` 处理收到的确认。接收状态与恢复判断分别查看 `tcp_rcv_state_process()` 和 `tcp_fastretrans_alert()` |
| [`net/ipv4/tcp_output.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_output.c?h=v6.1.194#n2630) | `tcp_write_xmit()` 处理发送，`tcp_fragment()` 拆分待处理报文，`tcp_schedule_loss_probe()` 检查探测条件，`tcp_send_loss_probe()` 尝试发送探测 |
| [`net/ipv4/tcp_timer.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_timer.c?h=v6.1.194#n633)、[`net/ipv4/tcp_recovery.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_recovery.c?h=v6.1.194) | 写定时器区分探测、乱序等待和普通重传超时，`tcp_rack_mark_lost()` 根据确认进度处理丢失标记 |
| [`net/ipv4/tcp_ipv4.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_ipv4.c?h=v6.1.194#n3339) | 网络命名空间的 `tcp_early_retrans` 与 `tcp_recovery` 初始值 |
| [`net/ipv4/tcp_cong.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_cong.c?h=v6.1.194#n82) | `tcp_register_congestion_control()` 注册算法。命名空间默认选择和单个连接的设置分别查看 `tcp_set_default_congestion_control()` 和 `tcp_set_congestion_control()` |

## 6. 基础实验

使用[基础网络隔离实验](../labs/network-basics/README.md)的“TCP 连接观察”：在两个网络命名空间间建立一次 TCP 通信，观察监听、已建立连接、半关闭与 FIN。

先按[第 5 章](05-network-lab-environment.md)记录环境，再按实验说明建立拓扑。判断重点是 SYN/ACK 的确认关系、应用收到 EOF 的时机、`ss` 中的连接状态与抓包能否互相解释，不要求抓到每一个短暂状态。

验证状态：**未验证**。该最小实验没有注入丢包或建立持续拥塞负载，不能用来证明重传策略、拥塞窗口增长曲线或算法性能。清理统一按实验说明执行。

## 7. 本章小结

握手让两端确认各自的初始序号。发送方保留尚未累计确认的数据，接收方即使先收到了缺口之后的字节，也要等缺口补齐才能按序交付。判断传输为何停顿，可先看在途数据与接收窗口、拥塞窗口的关系，再看应用有没有及时读取。TCP 已确认的请求若需要跨连接重试，仍应由应用判断它是否已经执行。

## 8. TODO

- [ ] 在 Linux 6.1.194 环境执行最小实验，记录工具版本、连接状态与抓包差异。
- [x] 核对 Linux `v6.1.194` 的 TCP 收发、定时器和拥塞控制入口。
- [ ] 在基线环境对照抓包与发送端状态，区分乱序、尾部探测和普通重传超时。
- [ ] 结合[第 69 章](../part05-kernel-networking/69-tcp-stack-and-congestion-control-internals.md)，对照实际连接的算法选择、ACK 反馈和超时恢复过程。
- [ ] 在[故障注入实验](../labs/traffic-control/README.md)的丢包和持续负载对照基础上增加乱序场景，区分重传检测和拥塞控制。

## 9. 参考资料

- [RFC 9293](https://www.rfc-editor.org/rfc/rfc9293.html)：TCP 基础规范、序号与连接状态。
- [RFC 5681](https://www.rfc-editor.org/rfc/rfc5681.html)、[RFC 6298](https://www.rfc-editor.org/rfc/rfc6298.html)：经典拥塞控制与重传定时器。
- [RFC 2018](https://www.rfc-editor.org/rfc/rfc2018.html)、[RFC 7323](https://www.rfc-editor.org/rfc/rfc7323.html)：SACK 与窗口扩大等扩展。
- [RFC 8985](https://www.rfc-editor.org/rfc/rfc8985.html)、[RFC 9438](https://www.rfc-editor.org/rfc/rfc9438.html)：RACK-TLP 与 CUBIC；不代替指定版本源码核对。
- [Linux 6.1 IP Sysctl](https://docs.kernel.org/6.1/networking/ip-sysctl.html)、[tcp(7)](https://man7.org/linux/man-pages/man7/tcp.7.html)、[ss(8)](https://man7.org/linux/man-pages/man8/ss.8.html)：配置与观察接口。

协议和接口资料于 2026-12-11 查阅，TCP 源码入口于 2026-12-15 核对。统一索引见[协议资料](../references/rfcs.md)与[内核和系统接口资料](../references/kernel.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](03-ethernet-ip-tcp-udp-overview.md) · [下一章](05-network-lab-environment.md)
