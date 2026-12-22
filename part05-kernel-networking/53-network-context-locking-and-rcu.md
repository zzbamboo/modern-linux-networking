# 第 53 章 网络执行上下文、锁与 RCU

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：采用同版内核源码和随附文档。
> 实验状态：仅做静态阅读，并发运行未验证。

## 1. 概述

一边用接口名查设备，一边删除接口，查到的指针能用多久？这个问题需要拆成三件事。调用者能否睡眠，谁能并发修改索引，离开查找区间后对象靠什么存活。

## 2. 先判断执行上下文

以下以普通非实时内核为例。可抢占实时内核（`PREEMPT_RT`）的锁语义需要单独检查。

| 常见位置 | 约束 | 对代码的影响 |
| --- | --- | --- |
| 进程执行配置请求 | 未处在原子区时通常可睡眠 | 设备配置可用路由 Netlink 锁（RTNL）串行化，底层使用互斥锁 |
| 硬中断处理程序 | 不能睡眠，可能打断本 CPU 上的其他工作 | 尽快处理必要的设备状态，把批量收包留给轮询 |
| 普通网络软中断 | 不能睡眠，其他 CPU 也能并发运行 | 共享可写状态仍需同步。由内核线程代为执行也要遵守相应回调约束 |

进程和软中断共享一把自旋锁时，进程侧常用 `spin_lock_bh()` 同时禁止本 CPU 的下半部执行，避免本地软中断重入后等待同一把锁。若硬中断也会取锁，还要考虑保存和屏蔽本地中断。只禁止本地执行不能排除别的 CPU。

## 3. 设备查找中的三种保证

读复制更新（Read-Copy Update，RCU）允许读者一边遍历受保护的索引，写者一边替换或移除其中的项。设读者甲已经从旧链表取得设备指针，写者此时摘掉这个节点。新查找可不再返回它，但甲仍可能正在读；写者要等相应的宽限期，还要满足对象自己的引用规则，才能回收内存。RCU 解决这段重叠期的安全访问，某个可变字段能否一致地读取还须看该字段的同步约定。

| 按名查找 | 调用约定 | 返回后要做什么 |
| --- | --- | --- |
| `__dev_get_by_name()` | 已持有 RTNL 或源码注明的设备表锁 | 借用指针，不增加引用 |
| `dev_get_by_name_rcu()` | 调用者持有 RCU 读锁 | 在保护区内使用，跨区需另取有效引用 |
| `dev_get_by_name()` | 内部进入 RCU 读侧并取得引用 | 判空，使用结束后配对 `dev_put()` |

例子中，读者查到设备并持有引用，写者随后注销它。即使对象内存仍在，设备也可能已停止，名称还可能被另一设备复用。要修改设备配置，还得按操作要求取得锁并检查当前状态。

### 同一次注销的三个时间点

1. CPU A 在 RCU 读侧通过名字取得设备。CPU B 持 RTNL 从设备表移除该对象。此后重新查找可能返回空，先前的读者仍可能持有旧指针。
2. 网络核心通过 `synchronize_net()` 等待相应的既有读侧活动结束。A 如果只做借用，到退出读侧就必须停止使用该指针。
3. A 如果通过 `dev_get_by_name()` 持有引用，可以在读侧结束后继续按对象约定访问。注销后的最终清理还要等待这些引用释放。名称是否存在、对象内存是否存活和设备能否收发，此时可能给出三个不同答案。

因此，轮询路径读取设备索引时可以采用短暂的 RCU 借用，跨工作队列保存设备则要处理引用归还。若进一步读取会变化的设备成员，还应查看该成员自己的访问约定。RTNL 用来保护配置和拓扑变化，数据路径通常有自己的同步方法。见[设备生命周期](55-net-device-lifecycle.md)。

### 引用计数能保证回调读到旧配置吗

设读者在设备索引中找到网卡，取得有效引用后将统计工作排到稍后执行。持有引用解决的是对象内存能否延续到工作完成。等工作真正运行时，接口可能已经改名、停止发送或进入注销。若任务需要报告“触发事件当时的名字”，应在适当的保护下保存那一刻的值；若任务要操作当前设备，则需在操作时重新检查适用的生命周期状态。

三种需求因此有不同的结束时点。RCU 读区间让借用指针可供本次遍历，引用把对象寿命延长到使用者归还，锁或专门的同步约定约束相关字段的并发更新。把任务移出软中断能获得可睡眠的执行环境，同时也拉长了查找到使用之间的时间窗。分析时应写出“保护哪个对象、哪种变化仍可发生、在哪里释放”。

## 4. 内核源码索引与参考资料

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`include/linux/spinlock.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/spinlock.h?h=v6.1.194#n354)、[`net/core/rtnetlink.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/rtnetlink.c?h=v6.1.194#n70)、[`Documentation/locking/locktypes.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/locking/locktypes.rst?h=v6.1.194) | RTNL 互斥锁、可睡眠锁与实时内核差异 |
| [`net/core/dev.c` 第 745 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n745)、[`net/core/dev.c` 第 11076 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n11076) | 三种查找的注释与函数体，注销过程中的同步 |
| [`Documentation/RCU/whatisRCU.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/RCU/whatisRCU.rst?h=v6.1.194#n156)、[`Documentation/networking/netdevices.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/netdevices.rst?h=v6.1.194#n212) | 读侧、宽限期及设备操作的执行环境 |

## 5. 只读验证

按[第 52 章](52-kernel-source-reading.md)准备源码树，查看三种查找方法的注释与实现。

```sh
sed -n '745,808p' net/core/dev.c
```

**预期结果**为第三个函数先取读锁，在解锁前对查找结果调用 `dev_hold()`。试把取引用挪到解锁之后，在纸上插入“删除索引、读者退出、对象回收”三个事件，就能看出裸指针在哪个间隙失去保护。无需改源码或制造竞态。

## 6. 本章小结

用锁约束修改，用 RCU 保护查找窗口，用引用延长使用期。三者各自回答一个并发问题。

## 7. TODO

- [ ] 选一条异步使用设备的工作队列路径，逐个标记成功、失败和取消时释放引用的位置。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](52-kernel-source-reading.md) · [下一章](54-network-initialization-and-netns.md)
