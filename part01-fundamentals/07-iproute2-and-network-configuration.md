# 第 7 章 iproute2 与 Linux 网络配置管理

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已核对 IPv4 地址匹配、寿命更新和自动路由。
> 软件与文档版本：iproute2 `v6.1.0`，实际安装版本待记录。
> 实验状态：未验证。

## 1. 概述

给接口加了一个 IPv4 地址，为什么路由表也会变化？如果重启后地址消失，应该检查哪一层？

[第 6 章](06-network-interfaces-and-devices.md)介绍了接口及其状态。本章沿用直连实验中的 `mln-a0`，用 iproute2 分别检查**谁在配置、内核保存了什么、一次查找会选哪条路**。

## 2. 基本概念

iproute2 的命令对应不同的内核对象。接口存在但没有地址，查 `ip link` 和 `ip address`；地址已在而目的不可达，再查 `ip route` 和 `ip neigh`。`ss` 查询端点，`bridge` 管理网桥对象，`tc` 管理分类和调度。命令运行在哪个网络命名空间、使用哪个地址族，决定它能看到哪份状态。命令退出后，已被内核接受的配置仍按对象自身的生命周期生效。

| 问题 | 在实验节点 A 上查询 | 读什么 |
| --- | --- | --- |
| 设备存在且启用吗？ | `ip -n mln-a -d link show dev mln-a0` | 类型、标志、MTU、对端关系 |
| 配了哪些 IPv4 地址？ | `ip -n mln-a -4 address show dev mln-a0` | 地址、前缀长度、作用域和有效期 |
| 哪些规则决定查表顺序？ | `ip -n mln-a -4 rule show` | 优先级、匹配条件和动作 |
| 主表里有什么？ | `ip -n mln-a -4 route show table main` | 直连前缀、网关与出口 |
| 去 B 会怎么走？ | `ip -n mln-a -4 route get 192.0.2.2` | 此次查找的出口与源地址选择 |
| 链路上的下一跳已解析吗？ | `ip -n mln-a -4 neigh show dev mln-a0` | 邻居地址、链路层地址与状态 |

表中省略 `sudo`。`-n mln-a` 选择命名空间，`-4`、`-6` 选择地址族，`dev` 是对象的设备参数。`-br` 便于快速浏览地址或链路，`-s` 可查看统计，脚本可优先使用命令支持的 `-j`（JSON）输出。完整语法见 [ip(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip.8?h=v6.1.0)。

## 3. 工作原理

### 3.1 从地址到路由，再到邻居

在已启用的 `mln-a0` 上按常规配置 `192.0.2.1/24`，保留初始 IPv4 规则。一次配址同时提供两条有用信息。

- `local` 表里的本地路由标识本机地址 `192.0.2.1`。目的为这个地址的通信可以在本机结束。
- `main` 表里的 `192.0.2.0/24` 直连路由告诉内核，经 `mln-a0` 可以尝试直接到达 `192.0.2.2`。配址时使用 `noprefixroute` 可抑制这条自动前缀路由。

`route show` 列出现有表项，`route get` 按给定条件求一次结果，不会发出探测包。即使查到了出口，邻居表仍可能为空。真正发往 B 时，若缺少可用映射，才需要通过地址解析协议（ARP）等机制获得链路地址。若路由指向网关，先查网关的邻居项。详见[第 26 章](../part03-layer3/26-arp-ndp-and-neighbors.md)与[第 29 章](../part03-layer3/29-linux-routing-model-and-fib.md)。

### 3.2 修改前先确定对象

以 [IPv4 路由命令](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0)为例，`add` 请求新增，`change` 修改已有项，`replace` 允许修改或新增，`del` 删除匹配项。前缀相同的路由可能属于不同表或具有不同度量。修改前要核对表、前缀和度量等匹配条件。

IPv4 地址也有自己的匹配条件。以 `mln-a0` 原有 `192.0.2.1/24` 为例，内核在该接口的地址集合内对照掩码、地址前缀和本地地址。iproute2 `v6.1.0` 的 `address replace` 以 `RTM_NEWADDR` 加 `NLM_F_CREATE | NLM_F_REPLACE` 提交，按匹配结果产生两种变化。

| 请求中的本地地址 | 内核找到的对象 | 预期查询结果 |
| --- | --- | --- |
| 同一个 `192.0.2.1/24`，更新有效寿命 | 匹配原地址，在已有对象上更新寿命 | 该地址仍只有一条，`valid_lft` 更新 |
| 新增 `198.51.100.7/32` | 无匹配，插入新地址 | 两个地址同时存在，`local` 多出一条地址路由 |

需要换址时，应明确删除哪个旧地址，并回读地址集合和相关路由。若是短期配址，`preferred_lft` 到期会使地址进入弃用状态，`valid_lft` 到期则删除地址。除了外部管理程序修改，地址自身的计时也会引起运行状态变化。依据见 iproute2 `v6.1.0` [ip-address(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-address.8.in?h=v6.1.0)及下文内核源码。

### 3.3 配置一组对象时，怎样解释部分成功

把新出口投入使用需要依次启用接口、配置本地地址、安装经同网段网关的路由。若配址完成而添加网关路由失败，前一步成功的地址及其派生路由仍可存在。脚本重试时直接从头执行 `add`，可能先碰到已有地址的错误，从而永远到不了真正需要修复的路由。

恢复时按对象核对。链路是否存在并启用，地址是否已经带着预期的前缀长度，目标表里是否已有相同前缀、网关和出口？相等的状态可复用，有差异的对象按其更新语义处理。最后用一组带源和目的的实际选路条件检查结果。命令返回值描述那一次请求；三步之间的依赖和失败后的收敛由调用者管理。

## 4. Linux 实现概览

`ip address` 等命令通过路由 Netlink（Rtnetlink）向内核发送请求。内核检查权限和参数，更新运行状态，并可向订阅者发出通知。[第 12 章](12-netlink-fundamentals.md)会解释请求应答与变更通知的区别。

| 层次 | 谁维护 | 如何验证 |
| --- | --- | --- |
| 持久配置 | 系统实际采用的网络管理服务、配置文件或启动脚本 | 找出该接口的管理者，核对它下次会应用什么 |
| 运行状态 | 当前命名空间的内核网络栈 | 用 `ip` 回读地址、规则、路由和邻居，必要时用 `ip monitor` 观察后续变化 |
| 实际通信 | 发送端、中间节点、接收端共同参与 | 检查双向路径、抓包和应用响应 |

手工执行 `ip address add` 不会替你改写网络管理服务的配置。若地址刚加上又消失，先记录变化时间，再对照管理服务日志和地址有效期。若只在重启后消失，优先检查启动时加载的配置。

批量执行 `ip -batch` 时，默认遇错停止，`-force` 可让后续命令继续执行。先前成功的更改不会自动撤销。修改时应先保存相关状态，准备精确的撤销操作，并保留[第 5 章](05-network-lab-environment.md)所述的独立控制台。

## 5. 源码索引

| 项目与入口 | 已核对的内容 |
| --- | --- |
| iproute2 `v6.1.0` [`ip/ipaddress.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/ipaddress.c?h=v6.1.0)、[`ip/iproute.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iproute.c?h=v6.1.0) | 地址与路由的新增、替换和删除请求，单次查找使用 `RTM_GETROUTE` |
| Linux `v6.1.194` [`net/ipv4/devinet.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/devinet.c?h=v6.1.194) | `find_matching_ifa()` 查找已有地址，`inet_rtm_newaddr()` 区分更新与插入，`check_lifetime()` 处理寿命到期 |
| Linux `v6.1.194` [`net/ipv4/fib_frontend.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_frontend.c?h=v6.1.194) | `fib_add_ifaddr()` 分别处理本地地址路由和有条件创建的前缀路由 |

## 6. 基础实验

按[基础网络隔离实验](../labs/network-basics/README.md)搭建 A、B，执行其中的“地址变更与通知”。先预测给 A 增加 `198.51.100.7/32` 后，`local` 和 `main` 哪张表会出现新条目，再回读两张表。

**预期结果**是 A 新增一条本地地址路由。普通单地址的 `/32` 没有额外的直连网段，不会让 `198.51.100.8` 也变成可达邻居。原有通往 B 的直连前缀仍在。按实验步骤撤销临时地址并清理拓扑。**未验证**。

## 7. 本章小结

读配置时把命名空间、地址族和对象写清楚。一次配址可联动路由，一次查找只说明选路结果。持久化需要查管理配置，实际可达性需要另外验证。

## 8. TODO

- [ ] 在基线虚拟机对照 `/24`、`/32` 和 `noprefixroute` 三种情况，记录两张路由表的差异。

## 9. 参考资料

- iproute2 `v6.1.0` 的 [ip-address(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-address.8.in?h=v6.1.0)、[ip-rule(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-rule.8?h=v6.1.0)、[ip-neighbour(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-neighbour.8?h=v6.1.0)。
- [用户空间工具](../references/projects.md)与[内核资料](../references/kernel.md)。2026-12-18 补核地址替换与寿命分支，实际运行版本另记。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](06-network-interfaces-and-devices.md) · [下一章](08-network-namespaces.md)
