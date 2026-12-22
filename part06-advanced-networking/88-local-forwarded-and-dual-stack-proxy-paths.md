# 第 88 章 本机与转发流量代理：双栈路径与回环防护

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：nftables `v1.0.6`，iproute2 `v6.1.0`。
> 实验状态：未验证。

## 1. 概述

网关既服务局域网，也运行自己的更新程序、解析器和代理。若只写一条「代理所有外发请求」的策略，代理新建的上游连接也可能回到自己的监听器，形成回环。本章先给每类连接标出起点，再约定标记所有权防止自我接管。

## 2. 为什么需要区分四类连接

同一个网关上有四类流量，它们的起点、路径和应受的策略完全不同。混在一起写规则，必然出现「代理代理自己」的回环，或者把路由器自身的管理服务误接管。

| 流量 | 首先关心的路径 | 容易遗漏的约束 |
| --- | --- | --- |
| LAN 普通转发候选 | `prerouting` 后查路，可能走 `forward` | 限定入口和来源，排除路由器自身管理服务 |
| 已接管的 LAN 请求 | 查路后改走 `input` | TPROXY 输入仍要识别原始目的 |
| 网关本机应用 | 初次查路与 `output` | 不会自然命中 LAN 入接口条件 |
| 代理上游、控制连接和引导 DNS | 新的 `output` 流量 | 要有可独立到达的出口和解析路径 |

## 3. 防回环先约定标记所有权

回环防护的核心是「用标记区分已接管流量与代理自身出站流量」，并严格约定每位归属。例如低八位供[第 46 章](../part04-linux-router/46-multi-wan-and-failover.md)选 WAN，另用 `0x100` 表示待接管、`0x200` 表示代理自身出站。写入时仅更新所属位，规则按掩码查询，先识别不再接管的连接。

注意三类标记寿命不同：包标记随包走、`ct mark` 随连接、套接字标记随套接字，用完整的连接标记覆盖包标记可能覆盖新选择，见[第 41 章](../part04-linux-router/41-conntrack-and-flow-marks.md)。

### 给三类连接各画一条路

LAN 客户端的请求从 `r0` 进入，先按入口和来源匹配，再设置待接管位。成功投递后，代理发起全新的上游连接，按服务配置在套接字上设置出站标记。R 自身的普通应用若也接管，则在输出路由链标记，由本地路由送回预路由完成透明匹配。回送路径的入口条件与 LAN 的 `r0` 条件分开。

以 `0x305` 为例，其低八位是 WAN 策略 5，`0x100` 与 `0x200` 均已置位。约定代理出站位优先，清待接管位的掩码操作会得到 `0x205`，保留 WAN 决策；若反过来先按 `0x100/0x100` 捕获，带两个位的连接就仍可能自我接管。记录规则优先级、掩码、写入位置和清理时机，可复核这个结果。

## 4. 双栈与传输协议不能互证

双栈环境要分别核对 A、AAAA 结果、IPv4 与 IPv6 的规则、路由表和实际监听族。另列回环、链路本地、组播、管理前缀和代理服务器地址。**不能因一条 TCP 路径通过就把 UDP 也计入覆盖**——UDP 的接管、关联与回包是另一套状态。

## 5. 局限

- **标记语义易错**：三类标记寿命不同，覆盖顺序不当会自我接管或丢失 WAN 决策。
- **回环只在特定条件触发**：本机流量需 TPROXY 时，要用输出路由链标记、策略路由本地回送再在预路由匹配，仅把预路由规则复制到输出链不成立。
- **验证矩阵大**：地址族 × 传输协议 × 来源，都要分别验证。

## 6. 基础验证

在[双栈转发实验](../labs/dual-stack-routing/README.md)正常阶段，比较 R 的本机和模拟入站查询：

```sh
sudo ip -n mln-router -4 route get 198.51.100.2
sudo ip -n mln-router -4 route get 198.51.100.2 from 192.0.2.1 iif r0
sudo ip -n mln-router -6 route get 2001:db8:2::2 from 2001:db8:1::1 iif r0
```

**预期结果**为未接管时三者都可选 `r1`，本机查询另有源地址选择。清理后再用[第 87 章](87-transparent-proxy-tproxy.md)的单独实验比较带标记的入站流量。查询不会执行 nftables 规则，不能代替实际连接测试。本实验未运行。

## 7. 本章小结

把本机、转发候选、已接管与代理新建连接分成四行，再按地址族和传输协议补全测试矩阵。

## 8. TODO

- [ ] 验证代理重启及 DNS 切换期间，双栈各方向是否遵循约定的直达或拒绝策略。

## 9. 参考资料

- 项目与工具 · [`ip-rule.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-rule.8?h=v6.1.0)、[`ip-route.8.in`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0)、[nftables v1.0.6 语句手册](https://git.netfilter.org/nftables/tree/doc/statements.txt?h=v1.0.6)。
- Linux `v6.1.194` · [`net/netfilter/nft_chain_route.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nft_chain_route.c?h=v6.1.194#n24)、[`net/netfilter/nft_tproxy.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nft_tproxy.c?h=v6.1.194#n315)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](87-transparent-proxy-tproxy.md) · [下一章](89-tun-proxy-and-userspace-stacks.md)
