# 第 89 章 TUN 代理、tun2socks 与用户空间协议栈

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：tun2socks `v2.5.2`，sing-box `v1.10.7`。
> 实验状态：未验证。

## 1. 概述

路由把一个 TCP SYN 发到 TUN 之后，用户进程拿到的是带 IP 头的包，而 SOCKS 上游却期望一条代理请求和随后的应用字节流。把这两种接口接起来，需要有人承担客户端一侧的传输协议状态。本章看这个「协议栈适配层」由谁承担、如何把一次内侧连接映射成上游会话。

## 2. 为什么需要用户空间协议栈

[第 86 章](86-transparent-proxy-redirect.md)的 REDIRECT 和[第 87 章](87-transparent-proxy-tproxy.md)的 TPROXY 都工作在套接字层，内核已经完成了 TCP 处理。TUN 则只提供一个三层边界：内核把路由命中的 IP 包交给虚拟设备，由用户进程接手。要让这些包走代理，进程必须自己完成 TCP 握手、确认、重组和窗口管理——这正是用户空间协议栈的职责。它的好处是接管粒度是「路由级」，无需逐连接配置。

## 3. 从一个 SYN 到两条连接

```text
应用 → 系统路由 → TUN → 协议栈适配 → 目标与字节流 → SOCKS 出站
应用 ← 系统接收 ← TUN ← 内层应答包 ← 字节流与状态 ← 上游连接
```

进程从 TUN 读包，处理 TCP 握手、确认、重组和窗口，再按恢复的目标建立代理会话；回程需要为内侧重新生成合法的 TCP/IP 包并写回 TUN。两边建连的先后由实现决定。UDP 则要保留报文边界、目标和关联期限，ICMP 处理能力另查。

| 入口 | 交给程序的数据 | 主要状态 |
| --- | --- | --- |
| REDIRECT | 经转换的套接字 | 连接跟踪及目标恢复 |
| TPROXY | 透明套接字上的连接或数据报 | 套接字匹配、策略路由与回包 |
| TUN | 三层包 | 路由、协议栈适配、缓冲和会话映射 |

tun2socks 所查版本使用 gVisor 用户空间网络栈。sing-box 该版本文档区分 `system`、`gvisor` 和 `mixed`，其中混合方式由系统处理 TCP、gVisor 处理 UDP；具体可选项依赖构建。Linux 的 `tun_net_xmit()` 面向设备发送，`tun_get_user()` 接收用户写入的数据，方向可与[第 10 章](../part01-fundamentals/10-tun-tap.md)对读。

## 4. 从 TUN 的收发计数看到两侧传输

应用发送 SYN，内核把 IP 包交给虚拟设备的发送路径，因此在 `ip -s link` 上通常先看到 TUN 的 TX 增量。使用用户空间栈时，栈为内侧维持窗口与重传状态，并通过另一条代理连接到达上游；它把内侧应答写回 TUN 文件描述符，内核经设备接收路径重新处理，形成 TUN RX。上游会话被拒绝时，应用眼中的失败时刻取决于实现何时接受内侧握手、如何关闭内侧连接。

## 5. 局限

- **性能开销**：用户空间栈带来读写批量、复制、栈内存和 CPU 时间，需与系统栈方案对比。
- **尺寸与 MTU**：若封装后的数据报超出上游可承载尺寸，内侧小包测试仍可能通过；代理需处理差错与报文长度。
- **UDP 会话回收**：需自行设置关联期限，否则状态泄漏。
- **失败语义不定**：上游拒绝时，内侧何时感知取决于实现如何接受握手与关闭连接。

## 6. 基础验证

在已启用 TUN 的隔离客户端，用 `ip route get` 分别查询测试服务和代理上游地址，查询时带上进程真实的路由标记；以 `ip -s link show dev tun0` 比较一次小请求前后的计数（接口名按实际替换）。**预期结果**为业务请求进入 TUN，代理上游连接可独立到达物理出口。若持续读到发往上游自身的包，先查路由递归。本实验未运行。

## 7. 本章小结

TUN 只提供三层边界。代理需要在该边界恢复传输语义，并为上游保留独立路径。

## 8. TODO

- [ ] 在相同 MTU、并发及上游下比较两种栈的 CPU 时间和 UDP 空闲状态回收。

## 9. 参考资料

- 项目与工具 · [tun2socks v2.5.2](https://github.com/xjasonlyu/tun2socks/blob/v2.5.2/README.md)、[sing-box v1.10.7 的 TUN 入站](https://github.com/SagerNet/sing-box/blob/v1.10.7/docs/configuration/inbound/tun.md)。
- Linux `v6.1.194` · [`drivers/net/tun.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/tun.c?h=v6.1.194#n1079)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](88-local-forwarded-and-dual-stack-proxy-paths.md) · [下一章](90-proxy-dns-and-fake-ip.md)
