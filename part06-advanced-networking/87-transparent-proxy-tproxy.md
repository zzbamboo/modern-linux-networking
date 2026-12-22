# 第 87 章 TPROXY、透明 Socket 与策略路由

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：nftables `v1.0.6`，iproute2 `v6.1.0`。
> 实验状态：未验证。

## 1. 概述

目标仍写着 B，R 为什么能接受连接？因为透明代理（TPROXY）把「套接字选择」和「报文目的字段」分开：不修改目的地址，而是让透明套接字接受目的不是本机的包。只有同时解决监听资格、套接字查找与路由交付，程序才有机会读取数据。

## 2. 为什么需要 TPROXY

[第 86 章](86-transparent-proxy-redirect.md)的 REDIRECT 靠 DNAT 改目的，本地程序看到的本地端点已经变成网关地址，且 UDP 无法逐包恢复原始目的。TPROXY 不做 DNAT，而是保留报文原始目的，让透明套接字直接读取它——这对需要「按原始目的选择出口」的代理（尤其 UDP）必不可少。

## 3. 三项条件如何配合

1. 代理在绑定前为 IPv4 监听套接字启用 `IP_TRANSPARENT`，具备所需网络权限；IPv6 有对应的 `IPV6_TRANSPARENT`。普通监听器即使端口相同，也不满足透明检查。
2. `prerouting` 中的 `tproxy to :18080` 选择本机端口上的透明套接字。指定的端口用于查找，原始 TCP 或 UDP 目的端口保留。
3. 为匹配流量设置包标记，策略规则以 `fwmark` 选中含 `local` 类型路由的表，令该目的进入本地输入；输入策略仍须允许原始目的。

三项缺一不可：监听不透明则查不到，没有标记与本地路由则无法本地交付，输入被拒则应用无会话。

## 4. 一个容易漏掉的失败分支

`nft_tproxy_eval_v4()` 先按包中地址寻找已有连接，再按需处理 TCP 的 TIME_WAIT 或查找监听者；找到透明套接字才关联到包，失败时设置 `NFT_BREAK`，跳过当前规则剩余部分，后续规则仍可能执行。`nft_tproxy_validate()` 将该表达式限制在预路由挂点。

因此可把计数器分别放在尝试前与成功后。若代理停机时要求禁止直达，需要为目标集合设计后续拒绝路径，并单测停机情形——**`tproxy` 本身不保证失败时丢弃**。

## 5. TCP 与 UDP 怎样取目标

TCP 可在已接受的套接字上读本地端点。UDP 一个套接字可能服务多个目标，IPv4 可启用 `IP_RECVORIGDSTADDR`，用 `recvmsg()` 逐报文读取 `IP_ORIGDSTADDR` 辅助数据。它取自交付时的报文头，若前面已做 DNAT，不能把该值当作转换前的地址。

### 用相同报文单独改变三项条件

沿用客户端 A 请求 `198.51.100.2:8080`、R 的代理监听 18080。以下假定匹配规则把成功后的标记设为 `0x100`，后续规则按实验设计拒绝未接管的包。

| 条件 | 可在 R 看到的结果 | 定位依据 |
| --- | --- | --- |
| 透明监听工作且标记命中本地路由 | R 接受连接，TCP 本地端点是 B 的原目的 | 成功计数、带标记路由、输入链 |
| 透明监听停止或透明选项缺失 | 尝试计数增加，成功计数不增，走后续拒绝 | `NFT_BREAK` 与后续规则顺序 |
| 表里缺少对应本地路由 | 表达式可选中套接字，路由无法按预期本地交付 | 带实际 `iif`、源和标记执行路由查询 |
| 本地输入拒绝原目的 | 已选本地投递，应用仍无会话 | `input` 规则按原地址及原端口裁决 |

## 6. 局限

- **三条件强耦合**：监听资格、套接字查找、路由交付缺一即失败，且失败默认不丢弃。
- **回包源地址需自行处理**：UDP 若仅从固定代理端口回包，客户端可能无法关联原服务，须选择客户端期望的源地址和端口。
- **IPv6 需逐项核对**：地址族对应的透明选项、辅助数据和本地路由都要分别验证。

## 7. 基础验证

按[透明接入对照实验](../labs/proxy-ingress/README.md)验证相同入包在无标记和有标记时的路由类型，再发送测试请求。**预期结果**为命中透明监听后程序读到 B 原目的，R 不向 B 转发该请求。本实验未运行。

## 8. 本章小结

套接字选择决定交给谁，策略路由决定能否本地交付，防火墙决定准不准交付。逐项观察才能定位缺失条件。

## 9. TODO

- [ ] 用同一个 UDP 监听器接收发往两个目标的数据报，核验逐包目的和回包源地址。

## 10. 参考资料

- 项目与工具 · [nftables v1.0.6 语句手册](https://git.netfilter.org/nftables/tree/doc/statements.txt?h=v1.0.6)、[`ip-rule.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-rule.8?h=v6.1.0)、[`ip-route.8.in`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0)。
- Linux `v6.1.194` · [`net/netfilter/nft_tproxy.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nft_tproxy.c?h=v6.1.194#n21)、[`net/ipv4/ip_sockglue.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_sockglue.c?h=v6.1.194#n168)、[`net/ipv6/ipv6_sockglue.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ipv6_sockglue.c?h=v6.1.194#n540)、[`Documentation/networking/tproxy.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/tproxy.rst?h=v6.1.194)、[`include/uapi/linux/in.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/in.h?h=v6.1.194#n115)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](86-transparent-proxy-redirect.md) · [下一章](88-local-forwarded-and-dual-stack-proxy-paths.md)
