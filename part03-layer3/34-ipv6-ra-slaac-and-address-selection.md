# 第 34 章 IPv6 RA、SLAAC 与地址选择

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已核对 RA 接收条件、前缀寿命、SLAAC 和源地址选择。
> 软件与文档版本：iproute2 `v6.1.0`，RFC 4861、RFC 4862、RFC 5942、RFC 6724。
> 实验状态：未验证。

## 1. 概述

主机已经有一个全局 IPv6 地址，为什么仍然没有默认路由？又为什么默认路由的下一跳是 `fe80::1`，而发往远端的包却使用另一个前缀的源地址？

一份路由器通告可以分别影响默认路由、链上前缀和主机地址。排查时要逐项检查主机实际接受了哪些信息，再看它为这次发送选择了哪个地址。

## 2. 基本概念

- 路由器请求（Router Solicitation，RS，ICMPv6 133）让主机主动请求通告。路由器也可以周期性发送路由器通告（Router Advertisement，RA，134）。
- 前缀信息选项（Prefix Information Option，PIO）给出一段前缀及其标志、寿命。L 标志关系到该前缀的链上判定，A 标志允许主机在其他条件满足时自主生成地址；二者各自生效。一份 RA 可有多个 PIO，默认路由器寿命则属于通告者。
- 无状态地址自动配置（SLAAC）利用允许自治配置的前缀和本地生成的接口标识构造地址。常规重复地址检测（DAD）完成后，地址才可正常使用。

## 3. 工作原理

### 3.1 把一份 RA 拆开读

设 A 的 `a0` 收到来自 `fe80::1` 的合法 RA，通告前缀为 `2001:db8:1::/64`。假定主机接受相应选项、寿命有效、无其他来源的路由。合法 RA 的 IPv6 源地址是链路本地地址，外层 Hop Limit 为 255。通告中另有 Cur Hop Limit 字段，可建议主机在后续出站单播中使用的初始跳数。

| 信息 | 控制什么 | 在 A 上到哪里核对 |
| --- | --- | --- |
| Router Lifetime 为正 | 发送者可成为默认路由器，下一跳用 RA 的链路本地源地址并关联 `a0` | `ip -6 route show default` |
| PIO 中 `L=1`（On-link） | 提供该前缀在本链路上的信息，可直接对目标做邻居解析 | `ip -6 route show dev a0` |
| PIO 中 `A=1`（Autonomous） | 允许使用这个前缀生成地址，还需满足长度、寿命与本机配置等条件 | `ip -6 address show dev a0` |

把 Router Lifetime 改为 0，可以撤销该发送者的默认路由器资格，PIO 仍可生效。`L=1, A=0` 可提供链上前缀而不触发 SLAAC。`L=0, A=1` 仍可用于生成地址，`L=0` 对链上属性不作声明，也不会直接撤销已经学到的链上信息。

RA 的 M、O 标志分别提示可通过 DHCPv6 获取地址或其他配置。它们与 PIO 的 A 标志分属不同字段。服务端与前缀委派见[第 43 章](../part04-linux-router/43-dhcp-and-prefix-delegation.md)。

### 3.2 一个地址有两段寿命

| 地址状态 | 判读 |
| --- | --- |
| `tentative` | 正在检测重复地址。正常 DAD 使用以 `::` 为源的 NS，详见[第 26 章](26-arp-ndp-and-neighbors.md) |
| `dadfailed` | 重复地址检测失败，先核对冲突与链路上的 NS、NA |
| 首选寿命（`preferred_lft`）大于 0 且检测通过 | 地址可作为新通信的首选候选 |
| `deprecated` | 首选寿命耗尽，地址仍可能有效。已有通信可以继续，新通信优先考虑合适的其他地址 |
| 有效寿命（`valid_lft`）耗尽 | 地址失效，不能再作为有效地址使用 |

首选寿命不应超过有效寿命。默认路由器还有自己的计时器。排查“过一段时间才断网”时，将抓到的 RA 时间、路由剩余寿命和地址的两个寿命分开记录。

对同一个 PIO，若 `L=1, A=1` 且把两个寿命都通告为 0，已学到的链上前缀可以立即被撤销。已有 SLAAC 地址的有效寿命则有缩短保护。在本基线的普通更新路径中，剩余有效寿命为 3 小时的地址收到这种通告，会把有效寿命减到 2 小时，首选寿命按通告更新为 0。若原本只剩 1 小时，则继续保留这 1 小时。地址可能依旧列在接口上、已进入弃用状态，发往同前缀内其他地址却需要重新依据路由选下一跳。这个推演假设该前缀和地址均由相同 PIO 建立且没有其他配置覆盖。

### 3.3 为确定的目的地址挑选源地址

应用未绑定源地址、路由也未指定首选源时，可按 RFC 6724 理解候选的比较。作用域是否合适、是否已弃用、是否属于出口、地址标签和临时地址偏好等因素都参与选择。比较源与目的的公共前缀长度是较后的步骤。

例如 `a0` 上的候选为 `fe80::a`、`2001:db8:1::1` 和 `2001:db8:2::a`。对于映射到同一出接口的远端目的地址 `2001:db8:2:1::2`，若后两者在作用域、地址标签、地址类型与其他较早规则上相同且均未弃用，`2001:db8:2::a` 的公共前缀较长，可被选为源地址。让它进入 `deprecated` 后仍保留地址，新的查询可以优先选 `2001:db8:1::1`。这两次查找的下一跳都可以是 `fe80::1`。应用从多个 DNS 结果中选择目的地址是另一个问题。

### 3.4 两台路由器通告同一前缀时撤回了什么

在同一 LAN，R1、R2 以不同的链路本地地址发送 RA，均通告同一 /64，且默认路由器生存时间都大于零。主机可为同一前缀配置地址，同时记录两个候选默认路由器。现在 R1 发送 Router Lifetime 为零的 RA，但前缀信息中的有效寿命仍为正。主机应移除 R1 的默认路由器资格；R2 的资格由 R2 自己的通告维护，主机地址也有独立的寿命。

因此，“撤掉一个出口”与“让整个 LAN 换前缀”需要观察不同字段。前者看发送者的链路本地地址、路由器生存时间及下一跳可达性；后者看具体前缀、自动配置标志及首选和有效寿命。若原 TCP 流使用的地址仍有效、R2 也有回程，切换下一跳无需改变该连接的源地址。[RFC 4861 第 6.3.4 节](https://www.rfc-editor.org/rfc/rfc4861.html#section-6.3.4)

## 4. Linux 实现概览

接收端在 `net.ipv6.conf.a0` 下逐项检查参数。若有用户空间网络管理程序接管 RA，还需核对它实际安装的地址和路由。

| 参数 | Linux 内核处理中的作用 |
| --- | --- |
| `forwarding`、`accept_ra` | `accept_ra=0` 不接受，1 仅在接口未启用转发时接受，2 允许启用转发时仍接受 |
| `accept_ra_defrtr` | 是否从 RA 学习默认路由器 |
| `accept_ra_min_lft` | 可过滤低于阈值的非零通告寿命，寿命为 0 的撤销通告仍需按具体选项处理 |
| `accept_ra_pinfo` | 是否处理通告中的前缀信息 |
| `autoconf` | 是否根据有自治配置标志的前缀生成地址。本基线的普通 PIO 配址分支检查前缀长度为 64 |

启用 IPv6 转发本身不会开始发送 RA。若一台路由器需要在上联接收 RA、在下联发布前缀，要分别规划这两个角色。`/64` 的配址条件也不能推广为所有 IPv6 路由的长度限制。

## 5. 内核源码索引

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`include/net/ipv6.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/ipv6.h?h=v6.1.194)、[`net/ipv6/ndisc.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ndisc.c?h=v6.1.194) | `ipv6_accept_ra()` 结合接口转发状态判定，`ndisc_router_discovery()` 分别处理默认路由与前缀选项 |
| [`net/ipv6/addrconf.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/addrconf.c?h=v6.1.194) | `addrconf_prefix_rcv()` 分开处理 `onlink` 与 `autoconf`，`addrconf_prefix_rcv_add_addr()` 在更新已有地址时处理有效寿命下限。对照 `addrconf_dad_start()` 和 `ipv6_dev_get_saddr()` 阅读地址状态与选择 |
| [`net/ipv6/route.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/route.c?h=v6.1.194) | `inet6_rtm_getroute()` 与 `rt6_fill_node()` 的查询和源地址返回条件 |

## 6. 基础实验

先做[双栈转发与故障定位实验](../labs/dual-stack-routing/README.md)步骤 A、B。在 A 显式改变地址的首选寿命，保持出接口、下一跳和目的地址不变。这里使用静态地址，不生成 RA。

```sh
sudo ip -n mln-left -6 route get 2001:db8:2::2
sudo ip -n mln-left -6 address add 2001:db8:1::a/64 dev a0
sudo ip -n mln-left -6 address show dev a0
```

确认 `::a` 已完成 DAD 且可用，再依次执行以下命令。最后两条恢复原地址寿命并移除新增地址。

```sh
sudo ip -n mln-left -6 address change 2001:db8:1::1/64 dev a0 valid_lft forever preferred_lft 0
sudo ip -n mln-left -6 address show dev a0
sudo ip -n mln-left -6 route get 2001:db8:2::2
sudo ip -n mln-left -6 address change 2001:db8:1::1/64 dev a0 valid_lft forever preferred_lft forever
sudo ip -n mln-left -6 address del 2001:db8:1::a/64 dev a0
```

**预期结果**为初次查询选 `2001:db8:1::1`，它变为 `deprecated` 后仍列在接口上，新查询倾向于 `2001:db8:1::a`。两次都经 `2001:db8:1::fe`。按实验页清理全部节点。验证状态为**未验证**，此步骤不验证 RA 收发或 SLAAC 生成地址。

## 7. 本章小结

从 RA 到一次发送，分别核对默认路由器、链上判定、地址生成与源地址选择。仅看到一个可用地址，无法推断其他三项都已满足。

## 8. TODO

- [ ] 在隔离链路加入 RA 发送端，分别改变 Router Lifetime、L 和 A，记录地址、路由与 DAD 事件的时间关系。

## 9. 参考资料

- [RFC 4861 第 4.2 节](https://www.rfc-editor.org/rfc/rfc4861.html#section-4.2)、[RFC 4861 第 4.6.2 节](https://www.rfc-editor.org/rfc/rfc4861.html#section-4.6.2)、[RFC 5942](https://www.rfc-editor.org/rfc/rfc5942.html) 说明默认路由器、前缀信息和链上判定。
- [RFC 4862 第 5.5 节](https://www.rfc-editor.org/rfc/rfc4862.html#section-5.5)、[RFC 6724 第 5 节](https://www.rfc-editor.org/rfc/rfc6724.html#section-5) 说明地址寿命与源地址选择。
- Linux `v6.1.194` 的[IP 参数说明](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/ip-sysctl.rst?h=v6.1.194)和 iproute2 `v6.1.0` 的 [ip-address(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-address.8.in?h=v6.1.0) 说明接收开关与地址寿命参数。

2026-12-14 初查，2026-12-21 复核。核对范围见[内核资料](../references/kernel.md)、[协议资料](../references/rfcs.md)和[项目资料](../references/projects.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](33-vrf.md) · [下一章](35-ip-multicast-routing.md)
