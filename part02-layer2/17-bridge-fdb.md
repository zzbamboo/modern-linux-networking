# 第 17 章 FDB 学习、老化与转发控制

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0` 的 `bridge(8)` 和 `bridge/fdb.c`。
> 实验状态：未验证。

## 1. 概述

A 的邻居表里有 B 的 MAC，A 发出的单播却需要网桥泛洪。另一种情况下，网桥已经知道 B 的端口，B 仍收不到帧。要解释这两个现象，需要把**学到地址、查到出口、允许发送**分开看。

## 2. 如何读一条 FDB 记录

在一台开启 VLAN 过滤的 Linux 网桥内，转发数据库（FDB）按 MAC 地址和 VLAN 标识符（VID）查找。B 在同一个带标签端口上使用两个 VLAN，即使两个子接口的 MAC 相同，也可以分别学习。关闭过滤时，本章讨论的普通桥接路径使用 VID 0 查表。

| 表项或标志 | 对普通软件网桥的意义 |
| --- | --- |
| 动态项（dynamic） | 普通动态学习记录以 VID 与 MAC 为键、端口为位置。源出现在新端口可触发移动；只以它为目的发送，不能替代源学习刷新老化时间 |
| 静态转发项（static） | 指向端口，不按普通动态项老化 |
| 本地项（local / permanent） | 目的命中时交给本机，常见于桥及端口自身的地址 |
| `sticky` | 限制学习过程改变表项所指的端口，与是否老化是两个问题 |
| `extern_learn` | 记录有外部学习来源，普通动态项的清理逻辑会跳过仍带此标志的项 |

读表时先用端点实际 MAC 和 VID 过滤，再区分本地项与转发项。一个端口允许承载多台下游主机，端口自身的 MAC 不能代替这些主机的地址。

## 3. 学习、移动与老化

### 3.1 怎样学到一个方向

允许学习的端口收到普通数据帧，入口检查通过后，桥按**源 MAC 和 VID** 查找。查无记录则创建动态项，同口再次出现则刷新。若同一个键从另一个端口出现，普通动态项可以移向新端口。

主机迁移或主备切换都可能造成一次位置变化。若两个端口持续交替学习同一键，应把时间线与链路事件对照，排查重复地址和[二层环路](20-spanning-tree-and-loop-prevention.md)。不同 VID 下的同一 MAC 不构成这种移动。

在此版本的 Linux 软件桥上，手工配置的 `static` 项可免于普通动态老化。如果从另一个允许学习的口收到同 MAC、同 VID 的普通帧，非本地、未设 `sticky` 的表项仍可能被移到新端口。因此检查固定端口的需求时，要同时核对老化属性和移动策略。

### 3.2 为什么 A 一直给 B 发包，B 的表项仍会过期

Linux `v6.1.194` 分别维护 `updated` 和 `used`。普通源地址学习会刷新前者，转发时目的查找命中非本地项会更新后者。假设 B 只收不发，网桥虽然一直在使用 B 的记录，却没有收到以 B 为源的帧来刷新这条记录。

普通动态项按 `updated` 和保留时间清理。初始老化时间为 300 秒，网桥标记拓扑变化时，`hold_time()` 改用转发延迟。实际删除还受清理任务调度影响，端口失效也可能更早移除记录。

以默认 300 秒为例，B 在第 0 秒发了一帧，此后只接收，A 在第 240 秒给 B 发送一次单播。此时可用 `used` 表示最近一次命中 B，`updated` 仍源于第 0 秒。若没有背景报文、配置和拓扑变化，B 的记录仍在第 300 秒左右达到老化阈值。之后 A 即使拥有有效邻居项，也可能走未知单播路径。网桥没有收到 B 的应答前，连续向 B 发包只会重复命中已有项或重复查找失败。

### 3.3 移机后的第一帧为什么可能走旧端口

一台虚拟机 M 保留原 MAC 从 `p1` 迁到 `p2`。迁移前桥里有动态表项 `(VID, M) → p1`，假设旧端口仍工作、表项也未被显式清除。A 立刻向 M 发包，只会让桥更新 A 的源位置。查目的时依旧命中 `p1`，因此这一帧甚至不会像未知单播那样到达 `p2`。

若 M 先从 `p2` 发出一帧且该口允许学习，桥读到相同 VID、相同源 MAC 和新的入口，才有依据更新动态位置。A 的下一帧随后可以命中 `p2`。另一条恢复路径是旧表项老化后出现未知单播，在允许泛洪的端口中重新找到 M。两种恢复的时点分别取决于新源流量和老化计时。应在迁移前后记录表项类型，静态项另由管理操作维护。

## 4. 转发控制作用在哪个方向

| `bridge link` 端口选项 | 在 `pb` 上关闭后的影响 |
| --- | --- |
| `learning` | 停止从该口普通来帧学习源地址，已有项不会因此立即消失 |
| `flood` | 未知单播泛洪时跳过该出口，已知单播仍可定向发送 |
| `bcast_flood` | 限制来自其他端口的广播向该口泛洪，可能影响 ARP |
| `mcast_flood` | 限制普通组播泛洪，成员转发另看[第 21 章](21-multicast-snooping-and-mdb.md) |

若目的已知但选中的端口不允许发送，普通转发不会因为这次出口检查失败就回头向全桥泛洪。配置静态项时还要区分操作主体。`master` 请求上级网桥处理，`self` 面向指定设备本身。iproute2 `v6.1.0` 的 `bridge fdb add` 省略类型会默认使用 `local`，指定远端转发项应明确写出 `static`、端口、VID 和适用的操作主体。

只关闭 `pb` 的 `learning`，会影响从这个端口进来的 B 的应答。在删除旧项后，只要 `pb` 仍允许未知单播泛洪，A 的单播照样可能到达 B。再关闭 `pb` 的 `flood`，B 的地址能否被解析仍由 ARP 广播和回程决定。把故障拆成两次变更，就能用[第 23 章](23-layer2-labs-and-troubleshooting.md)中的抓包区分两种开关。

## 5. 内核源码索引

| Linux `v6.1.194` 入口 | 核对点 |
| --- | --- |
| [`br_private.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_private.h?h=v6.1.194) | `struct net_bridge_fdb_key` 的地址和 VLAN 字段，表项的 `dst`、`updated`、`used` |
| [`br_fdb.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_fdb.c?h=v6.1.194)、[`if_bridge.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/if_bridge.h?h=v6.1.194) | `br_fdb_update()`、`hold_time()`、`br_fdb_cleanup()` 与 `BR_DEFAULT_AGEING_TIME` |
| [`br_input.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_input.c?h=v6.1.194)、[`br_forward.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_forward.c?h=v6.1.194) | 目的查找、本地交付、`br_forward()` 和 `br_flood()` 的不同条件 |

## 6. 基础实验

按[共用实验](../labs/vlan-aware-bridge/README.md)分别让 A、C 访问 B 的两个子接口。用 `bridge -n mln-sw -s fdb show br br0` 对照两轮通信。该版工具纯文本中的 `used X/Y` 依次是距使用和距更新的秒数，整数显示可能掩盖很短的间隔。

**预期结果**是 B 的同一个 MAC 在 `pb` 上分别有 VID 10 和 20 的记录。再按实验页临时关闭学习和未知单播泛洪，观察 ARP 成功但单播失败的条件，恢复后重测。**未验证**。清理按实验页执行。

## 7. 本章小结

学习看源，转发看目的，两者都要带上 VLAN 上下文。对照表项的使用与更新时间，可以区分“最近有人发给它”和“最近从这里听到它”。

## 8. TODO

- [ ] 在无背景发包的条件下记录动态项过期、重新学习及对应的端口抓包。

## 9. 参考资料

- iproute2 `v6.1.0` [bridge(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/bridge.8?h=v6.1.0) 的 FDB 类型、操作主体与端口开关。
- 同版本 [`bridge/fdb.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/bridge/fdb.c?h=v6.1.0) 的 `fdb_print_stats()`、表项筛选与请求标志。其他入口见[项目资料](../references/projects.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](16-linux-bridge.md) · [下一章](18-vlan-and-qinq.md)
