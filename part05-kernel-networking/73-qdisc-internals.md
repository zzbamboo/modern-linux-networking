# 第 73 章 Qdisc 与流量调度内核框架

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`，实际 tc 与 ping 版本待记录。
> 实验状态：Linux 实验未验证。

## 1. 概述

在 Veth 接口上看到 `noqueue`，却能在内核事件中看到 `net_dev_queue`，两者矛盾吗？[第 62 章](62-packet-transmit-path.md)已经定位了事件位置。本章继续看排队规则（Queueing Discipline，Qdisc）如何挂到设备、何时真正入队以及何时需要重新调度。

## 2. 配置一个实例

用户空间流量控制工具 `tc` 通过 Rtnetlink 发送 `RTM_NEWQDISC`。内核的 `tc_modify_qdisc()` 处理创建或修改。创建时 `qdisc_create()` 按类型查找操作表并初始化实例，`qdisc_graft()` 将它挂到设备或父节点。

| 对象 | 职责 |
| --- | --- |
| `struct Qdisc_ops` | 描述一类调度算法可用的初始化、入队、出队和销毁等方法。同一种算法的两个实例可复用这组操作，但各自管理所属队列的运行状态 |
| `struct Qdisc` | 保存实例的队列、状态、统计和方法。可有算法私有数据 |
| `struct netdev_queue` | 设备发送队列。发送时按选定队列读取 `qdisc`，多队列设备还要区分根和各叶子 |

以先进先出（FIFO）为例，`pfifo_enqueue()` 按队列长度与包数上限比较，`bfifo_enqueue()` 按积压字节与新包记账长度比较。超出容量可以丢弃到来的包。两者的 `limit` 单位不同，均未指定每秒允许发送多少字节。

## 3. 沿一次出队读调度

- `noqueue_init()` 将实例的 `enqueue` 置空，`__dev_queue_xmit()` 因此可走无入队方法的路径。另一种情况是存在真实 Qdisc，但它允许旁路、队列为空且能取得运行权，也可直接尝试发送。
- 需要入队时，`__dev_xmit_skb()` 调用入队逻辑。`qdisc_run_begin()` 和 `qdisc_run_end()` 协调运行权，避免多个执行者同时推进同一实例的出队循环。
- `__qdisc_run()` 以 `dev_tx_weight` 为本轮配额，重复尝试 `qdisc_restart()`。配额耗尽可安排后续运行。`sch_direct_xmit()` 检查报文和设备队列，若发送暂停或驱动返回忙，未提交部分可经 `dev_requeue_skb()` 重排。

因此 `backlog` 反映采样时尚在排队的量，`requeues` 反映重新排队，`drops` 记录丢弃。持续为零的积压快照不能证明从未发生等待。

### 解释同一出口的不同计数变化

在单队列 `r1` 挂接 `pfifo limit 32`。若路径处理及时，空队列允许旁路，`tc -s` 中的发送统计仍可增长，采样时积压为零。如果有 32 个 skb 同时排队且尚未来得及出队，下一个经过 `pfifo_enqueue()` 的 skb 会被丢弃。换成 `bfifo` 后，准入依据改为当前积压字节与新 skb 的队列记账长度之和。

软件分段的位置也影响读数。普通 FIFO 的队列长度按排队的 skb 计，发送前可能把一个 GSO skb 分成多个驱动提交。`qdisc_pkt_len_init()` 会按条件计入分段增加的首部开销，具体 Qdisc 的统计还可能使用另外的包数记账。比较 `tc -s`、设备发送计数与链路帧数，应先确定各自的观测位置。见[第 63 章](63-segmentation-and-checksum-offloads.md)。

如果队列已经取出一个 skb，而设备队列同时停用，未提交的 skb 可进入重排并继续等待下一轮。此时增长的 `requeues` 与 FIFO 容量不足导致的 `drops` 对应不同事件，应结合设备队列状态和发送返回值判断。

### 调度器已经选出一个包，为什么它还会回到队列

在有排队规则的普通发送路径，qdisc 先按自身算法选出下一份 skb，核心随后检查相应发送队列并尝试交给驱动。若队列已停止，或者驱动在符合返回约定的情况下报告忙，核心可将未完成发送的 skb 重新排队。这个动作延后的是同一份待处理工作，不等于线上发出了第二份副本。

因此，在设备资源短缺的窗口，调度器选取次数、重排计数、驱动接受数和线上帧数可能都不相等。若 qdisc 有积压而发送队列频繁停止，应检查驱动完成回收与唤醒；若设备一直可接收而整形器尚未给出发送资格，则等待来自调度策略。两种现象都表现为出口未持续发包。[Linux `v6.1.194` 的提交与重排](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/sched/sch_generic.c?h=v6.1.194#n360)

## 4. 内核源码索引与参考资料

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [队列组包长度](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n3883)、[重排](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/sched/sch_generic.c?h=v6.1.194#n168)、[调度配额](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/sched/sch_generic.c?h=v6.1.194#n454) | skb 与分段字节计量、重排路径及调度续跑 |
| [`include/net/sch_generic.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/sch_generic.h?h=v6.1.194#n72)、[`net/sched/sch_api.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/sched/sch_api.c?h=v6.1.194#n1595)、[`net/sched/Kconfig`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/sched/Kconfig?h=v6.1.194#n6) | 实例、操作表、配置入口与 FIFO 选项 |
| [`net/core/dev.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n3940)、[`net/sched/sch_generic.c` 第 356 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/sched/sch_generic.c?h=v6.1.194#n356)、[`net/sched/sch_generic.c` 第 749 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/sched/sch_generic.c?h=v6.1.194#n749) | 旁路、调度、重排与无队列实例 |
| [`net/sched/sch_fifo.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/sched/sch_fifo.c?h=v6.1.194#n19)、[`drivers/net/veth.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/veth.c?h=v6.1.194#n1614) | 两种限额和 Veth 的无队列标志 |

用户端见 iproute2 `v6.1.0` 的 [tc(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc.8?h=v6.1.0)、[FIFO 手册](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-bfifo.8?h=v6.1.0)与 [tc_qdisc.c](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/tc/tc_qdisc.c?h=v6.1.0)。

## 5. 基础验证

在[IPv4 单跳实验](../labs/ipv4-forwarding/README.md)新建的 R 上操作，需 `CONFIG_NET_SCHED` 和完整 `tc`。先查 `r1`，仅在根为默认 `noqueue` 时继续。逐条运行，添加失败就停止，不删除已有配置。

```sh
sudo ip netns exec mln-router tc -s qdisc show dev r1
sudo ip netns exec mln-router tc qdisc add dev r1 root handle 73: pfifo limit 32
sudo ip netns exec mln-left ping -4 -n -c 3 -W 1 198.51.100.2
sudo ip netns exec mln-router tc -s qdisc show dev r1
```

**预期结果**为根规则变为 `pfifo`，上限 32 个包，正常转发可见发送统计增加。低速探测可能观察不到积压和丢弃。只在本次添加成功且根仍为 `73:` 时删除，并复查默认状态。

```sh
sudo ip netns exec mln-router tc qdisc del dev r1 root handle 73:
sudo ip netns exec mln-router tc -s qdisc show dev r1
```

完成后按单跳实验清理。此处只验证规则挂接和统计，分类与整形留给 [第 75 章](../part06-advanced-networking/75-traffic-control-and-actions.md)和 [第 76 章](../part06-advanced-networking/76-queueing-shaping-and-aqm.md)。

## 6. 本章小结

先辨认设备队列与 Qdisc 实例，再判断是否入队、能否出队和驱动是否接手。不同阶段的统计不能相互替代。

## 7. TODO

- [ ] 在固定负载下同时记录队列统计与驱动忙返回，区分主动丢弃、容量限制和重排。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](72-conntrack-and-nat-internals.md) · [下一章](74-kernel-network-debugging-and-regression.md)
