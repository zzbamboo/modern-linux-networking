# 第 69 章 TCP 协议栈与拥塞控制框架实现

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`、Python 3，TCP 示例沿用基础实验。
> 实验状态：Linux 实验未验证。

## 1. 概述

应用写入 9 字节并关闭发送方向，对端什么时候能读到这 9 字节？发送端又在什么时候可以丢弃重传副本？沿 [第 4 章](../part01-fundamentals/04-tcp-connections-and-congestion-control.md)的 TCP 半关闭例子，分别看接收分派、发送记账和确认反馈。

## 2. 从连接对象到收发队列

`struct tcp_sock` 在通用套接字基础上保存 TCP 状态。`snd_una` 是最早未确认序号，`snd_nxt` 指向下一发送序号，`rcv_nxt` 表示下一个期望接收的序号。这些序号按字节空间推进，SYN、FIN 也各占用一个序号。

| 阶段 | 核心代码 | 需要区分的状态 |
| --- | --- | --- |
| 被动建连 | `tcp_v4_conn_request()`、`tcp_check_req()`、`tcp_v4_syn_recv_sock()` | 普通握手涉及监听套接字、请求对象和已建立子套接字，监听对象仍可接受其他连接 |
| 收包 | `tcp_v4_rcv()` 查找端点，`tcp_v4_do_rcv()` 按状态分派 | 已建立连接进入 `tcp_rcv_established()`。用户线程占用套接字时，包可能先进入该套接字的 backlog |
| 提交发送 | `tcp_sendmsg_locked()` 整理待发数据，`tcp_write_xmit()` 尝试发送 | 要检查发送节奏、拥塞窗口、对端通告窗口等。系统调用成功只说明相应数据已被接受 |
| 等待确认 | `tcp_event_new_data_sent()` 将已发送数据记入重传队列，`tcp_ack()` 处理确认 | 累计确认前移可经 `tcp_clean_rtx_queue()` 清理已确认数据。超时路径可从 `tcp_retransmit_timer()` 追踪 |

例如应用写入的第一个字节序号为 S。若没有其他数据，收到 9 字节后的下一个期望序号是 S+9，按序收到随后的 FIN 则是 S+10。一个累计确认可覆盖两者。对端 TCP 确认与对端应用完成读取仍是两件事。

## 3. 拥塞控制如何接入 ACK 处理

`struct inet_connection_sock` 用 `icsk_ca_ops` 指向 `struct tcp_congestion_ops`。注册算法时，`tcp_register_congestion_control()` 检查 `ssthresh`、`undo_cwnd`，还要求 `cong_avoid` 与 `cong_control` 至少提供一个。

- 若有 `cong_control`，`tcp_cong_control()` 将速率样本交给它并返回。
- 否则框架根据恢复状态处理窗口削减，或在允许增长时调用 `cong_avoid`。例如 Reno 的回调区分慢启动与拥塞避免。
- `snd_cwnd` 按段计，`snd_wnd` 表示对端通告的字节窗口，不能直接取两者数值中的较小者。作简化推算，若一个满段载荷是 1000 字节，拥塞窗口为 10 段、接收窗口只有 6000 字节，且已有 4000 字节未确认，那么新增满段数据最多还可占约 2000 字节；实际发送还取决于恢复状态、分段与发送节奏。

### 对照收到、确认和读取的进度

仍用 9 个字节说明。设接收端当前期望 S，先收到 `[S+4, S+9)` 的 5 字节。按普通已建立连接路径，这段可进入乱序队列，累计 ACK 仍指向 S。若连接协商了选择性确认（SACK），可以另行报告已收到的区间。随后 `[S, S+4)` 到达，`tcp_ofo_queue()` 可把已连续的部分推进到接收队列，累计确认可到 S+9。应用何时读走这些字节由 `copied_seq` 等接收状态反映。

| 发送端现象 | 结合哪些量解释 |
| --- | --- |
| 已确认序号持续前移 | 核对 `snd_una`、确认区间及重传队列的清理 |
| 在途已接近拥塞窗口 | 将 `snd_cwnd` 与在途段数比较，再看丢失、恢复状态与发送节奏 |
| 对端通告窗口更紧 | 用字节计算接收窗口右边界，并对照当前序号和剩余可发数据 |
| 窗口尚有空间但没有新数据发出 | 检查应用是否还在供数，以及发送节奏等约束 |

Reno 的 `tcp_reno_cong_avoid()` 先判断窗口使用情况，再按慢启动或拥塞避免处理。相同版本的 BBR 则通过 `bbr_main` 接收速率样本。两者接入同一 ACK 处理框架，但单次看到的窗口值无法区分是算法选择、恢复状态还是应用短时停止写入。

### 没有丢包时，为什么提高拥塞窗口也不增加吞吐

假设连接当前允许的拥塞窗口大于 20 个段，对端通告的可用接收窗口却只剩 3 个段，且应用已有足够数据。发送端需要同时遵守网络拥塞和接收端缓冲的约束，余下的序号空间可能被接收窗口挡住。收到新的 ACK 可以确认旧数据，但若对端应用迟迟不读，通告窗口仍可能很小。只观察拥塞控制算法选出的上限就无法解释停顿。

反过来，如果接收窗口充足而发送应用暂时没有新数据，空闲也不说明网络变慢。可沿一次 ACK 处理分别问：累计确认推进了多少、对端更新了多少可用窗口、当前还有多少在途数据、发送队列里有没有可发内容。将这些条件与重传或恢复阶段一起看，才有依据把限制归到拥塞控制框架。

## 4. 内核源码索引与参考资料

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [乱序队列推进](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_input.c?h=v6.1.194#n4861)、[`tcp_reno_cong_avoid()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_cong.c?h=v6.1.194#n446)、[BBR 操作表](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_bbr.c?h=v6.1.194#n1142) | 连续交付与两种拥塞控制回调 |
| [`include/linux/tcp.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/tcp.h?h=v6.1.194#n175)、[`net/ipv4/tcp_ipv4.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_ipv4.c?h=v6.1.194#n1956)、[`net/ipv4/tcp_minisocks.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_minisocks.c?h=v6.1.194#n584) | 序号、窗口、请求与已建立连接的查找 |
| [`net/ipv4/tcp.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp.c?h=v6.1.194#n1224)、[`net/ipv4/tcp_output.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_output.c?h=v6.1.194#n2630)、[`net/ipv4/tcp_timer.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_timer.c?h=v6.1.194#n485) | 待发队列、发送约束及超时入口 |
| [`net/ipv4/tcp_input.c` 第 3885 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_input.c?h=v6.1.194#n3885)、[`net/ipv4/tcp_input.c` 第 3574 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_input.c?h=v6.1.194#n3574) | ACK 记账、速率样本和算法调用 |
| [`include/net/inet_connection_sock.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/inet_connection_sock.h?h=v6.1.194#n106)、[`include/net/tcp.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/tcp.h?h=v6.1.194#n1094)、[`net/ipv4/tcp_cong.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_cong.c?h=v6.1.194#n82) | 算法表、必选方法和 Reno 示例 |

状态与内部信息的显示选项见 [ss(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ss.8?h=v6.1.0)。

## 5. 基础验证

按[基础网络隔离实验](../labs/network-basics/README.md)的 TCP 观察步骤，在发送前与半关闭后分别保存 `ss -tina` 信息和抓包。用同一连接的相对序号核算 `hello-tcp` 与 FIN，再观察算法名、往返时延和 `cwnd`，以工具实际显示为准。

**预期结果**为对端按序接收这段数据及 FIN 后，累计确认相对首个数据字节推进 10。服务端读到文件结束（EOF）后仍能应答。短传输不足以比较拥塞算法性能。恢复服务端执行，停止抓包并按实验页清理。

## 6. 本章小结

写入、实际发送、确认和应用读取分别推进不同状态。拥塞控制从 ACK 处理获得反馈，并通过发送约束影响下一轮数据。

## 7. TODO

- [ ] 记录一条较长连接的在途段数和窗口变化，区分应用供数不足、接收窗口限制和拥塞限制。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](68-fib-and-ip-forwarding-internals.md) · [下一章](70-udp-and-multicast-internals.md)
