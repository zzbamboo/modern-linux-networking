# 第 85 章 HTTP/2、HTTP/3、QUIC 与 MASQUE 代理传输

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：HTTP/2、HTTP/3 与 QUIC 按 RFC 9113、9114、9000，MASQUE 参考 RFC 9298、9484。
> 实验状态：未验证。

## 1. 概述

一条多路复用的代理连接能同时承载多个目标。抓包只看外层五元组时，这些会话可能共用同一组地址和端口。区分连接、请求流和代理载荷，才能解释为什么一个传输受阻会影响其他请求。本章看 HTTP/2、HTTP/3 与 MASQUE 如何在这三层之间建立映射。

## 2. 为什么需要多路复用与 MASQUE

HTTP/1.1 一条连接只能承载一个请求（CONNECT 隧道尤其如此），连接数随目标数增长。多路复用把多个请求流叠到一条连接上，减少握手与连接开销。而 QUIC 用 UDP 承载、自带加密与拥塞控制，能进一步避免 TCP 队头阻塞。MASQUE 则把「代理 UDP 和 IP」纳入 HTTP 语义，让同一条连接既能代理 TCP 也能代理 UDP/IP。

## 3. 从字节流到多路复用

| 外层 | 一次代理会话的占用单位 | 丢包时的影响 |
| --- | --- | --- |
| HTTP/1.1 CONNECT | 成功后占用这条连接 | 隧道内字节按序交付 |
| HTTP/2 | CONNECT 占用一条逻辑流 | 多流共享 TCP，缺失字节可能阻塞所有后续数据交付 |
| HTTP/3 | 请求运行在 QUIC 流上 | 单流缺口通常只挡住该流的有序交付，连接拥塞窗口、流控和头部依赖仍可相互影响 |

QUIC 使用 UDP 承载，但提供加密、可靠流与拥塞控制——外层用 UDP 并不说明应用获得无序数据报服务。QUIC DATAGRAM 扩展可发送不由传输层重传的数据报，仍受拥塞控制和尺寸限制。

## 4. MASQUE 如何代理 UDP 与 IP

MASQUE 是一组基于 HTTP 的代理机制，对 HTTP/2 或 HTTP/3 使用扩展 CONNECT：

- CONNECT-UDP 将一项请求与指定 UDP 目标关联，目标可由 URI 模板表示，随后用 HTTP Datagram 传递负载。
- CONNECT-IP 承载 IP 包，涉及地址和路由范围的协商与授权，接近[第 78 章](78-overlay-underlay-and-tunnel-forwarding.md)的三层隧道。
- HTTP Datagram 可经 QUIC DATAGRAM 传送，也可按协商通过可靠流中的 Capsule 传送。后一条路径仍会受到有序交付影响。

### 两条代理请求复用一个 HTTP/3 连接

假设请求流 0 指向 UDP 回显服务 A，请求流 4 指向 B。使用 QUIC DATAGRAM 时，HTTP Datagram 的 Quarter Stream ID 为请求流 ID 除以 4，分别是 0 与 1；CONNECT-UDP 的普通 UDP 负载使用 Context ID 0。代理先找到 HTTP 请求，再解释其上下文和负载。外部五元组在这个例子中只有一组。

| 改变的条件 | 对请求 A 的影响 | 对请求 B 的影响 |
| --- | --- | --- |
| 只携带 A 的 QUIC 数据报丢失 | 该数据报不会由 QUIC 重发 | B 可继续交付已收到的数据，连接发送速率可能下降 |
| 承载 A 的 DATAGRAM Capsule 字节丢失 | A 的可靠流等待填补字节缺口 | B 流可继续，同时仍共享连接级流控与拥塞预算 |
| A 的代理请求结束 | A 的目标状态释放 | B 的已建立请求继续 |

## 5. 局限

- **多流共享连接级资源**：拥塞窗口、流控和头部依赖在流间耦合，单流问题仍可波及整体。
- **DATAGRAM 不可靠**：QUIC DATAGRAM 不重传，应用须自行处理丢失；走 Capsule 则又回到有序交付的约束。
- **能力需逐层协商**：QUIC 层与 HTTP/3 层都要支持 DATAGRAM，缺一层则退化。

## 6. 基础验证

在已支持两种承载方式的隔离测试端，向同一 UDP 回显服务发送带序号的小报文。记录协商的 HTTP 版本、请求流标识、数据报承载方式及应用收到的序号。**预期结果**为两种方式都可传递业务数据报，可靠流模式下外层重传可能表现为应用等待；单看丢包率无法确定使用哪一种。本实验未运行。

## 7. 本章小结

外层协议、代理请求和内层负载需要分开描述。判断丢包影响时，关键是缺失数据在哪一层被重传和排序。

## 8. TODO

- [ ] 给两个并发请求加入可控的单向延迟，分别记录流完成时间与连接级拥塞变化。

## 9. 参考资料

- 协议规范 · [RFC 9000](https://www.rfc-editor.org/rfc/rfc9000.html)、[RFC 9113](https://www.rfc-editor.org/rfc/rfc9113.html)、[RFC 9114](https://www.rfc-editor.org/rfc/rfc9114.html)、[RFC 9221](https://www.rfc-editor.org/rfc/rfc9221.html)、[RFC 9297](https://www.rfc-editor.org/rfc/rfc9297.html)、[RFC 9298](https://www.rfc-editor.org/rfc/rfc9298.html)、[RFC 9484](https://www.rfc-editor.org/rfc/rfc9484.html)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](84-encrypted-proxy-protocols.md) · [下一章](86-transparent-proxy-redirect.md)
