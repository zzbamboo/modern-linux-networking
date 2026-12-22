# 第 54 章 网络子系统初始化与网络命名空间实现

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`，实际安装版本待记录。
> 实验状态：Linux 实验未验证。

## 1. 概述

[第 8 章](../part01-fundamentals/08-network-namespaces.md)中，两个空网络命名空间都能看到名为 `lo` 的回环设备。它们共享一套内核代码，各自的设备从何而来？从 `struct net` 和按命名空间注册的初始化回调可以找到答案。

## 2. 全局注册和每个空间的实例

网络命名空间（Network Namespace，netns）的内核对象是 `struct net`。初始空间用 `init_net` 表示。开启 `CONFIG_NET_NS` 时，`copy_net_ns()` 根据 `CLONE_NEWNET` 决定沿用旧空间并取得引用，或为新空间分配对象、执行 `setup_net()`。

| 时机 | 代码做什么 |
| --- | --- |
| 启动 | `net_ns_init()` 为初始空间执行基础设置。稍后 `net_dev_init()` 注册回环设备操作，并设置网络收发软中断处理入口 |
| 向已有系统注册功能 | 注册 `struct pernet_operations` 时，为已存在的空间运行相应初始化 |
| 新空间创建 | `setup_net()` 在待发布的空间上逐项执行初始化。全部成功之后才加入全局空间列表；失败时哪些资源需要撤销，取决于已经成功的操作及失败操作自身的清理 |
| 最后一个活动引用释放 | `__put_net()` 安排清理工作。`cleanup_net()` 分阶段从全局可见集合移除并逆序执行退出操作 |

## 3. 跟踪一块回环设备

`register_pernet_subsys()` 把子系统操作排在设备类操作之前，`register_pernet_device()` 把设备操作放在后面。逆序退出时，设备可在其依赖的子系统撤销前清理。

`net_dev_init()` 注册 `loopback_net_ops`。其中的 `loopback_net_init()` 为传入的 `net` 分配 `lo`，用 `dev_net_set()` 指定归属，注册成功后保存到 `net->loopback_dev`。这也解释了为何设备名和接口索引都需要结合空间解释。

用户空间的命名挂载点、持有该空间的进程和内核引用有各自的生命周期。删除命名挂载点后，仍有进程位于其中时不能据此宣布设备已经销毁。

### 为什么启动时的顺序与新建空间不同

`start_kernel()` 先调用 `net_ns_init()`，建立 `init_net` 的基础状态。稍后的 `net_dev_init()` 作为子系统初始化调用运行，注册回环设备操作时，初始命名空间已经存在，所以注册代码会给它补做初始化。用户态后来创建空间时，操作表已经登记，由新空间沿表执行。两条路径复用同一份 `loopback_net_init()`。

假设有三个按顺序注册的操作 A、B、C，新空间执行 B 的初始化时失败。C 还未执行，A 要进入退出流程。`ops_init()` 同时处理为失败操作分配的通用存储，具体回调还要自行撤销已经完成的私有操作。`setup_net()` 只有在全部初始化成功后才把新空间加入全局列表。

名字消失后的排查也遵循同样边界。`ip netns list` 查看的是命名挂载点，已有进程仍可在原空间查询其 `lo`。最后一个活动引用释放才会排队进入异步清理。清理工作先移除空间的可查找入口，再经过 `pre_exit`、RCU 等待及退出回调。相关引用与设备关闭的区别见[第 53 章](53-network-context-locking-and-rcu.md)和[第 55 章](55-net-device-lifecycle.md)。

### 创建新空间时，某个子系统初始化失败会怎样

设已经注册三项每空间操作 A、B、C。新建网络命名空间时，A、B 初始化成功，C 返回错误。`setup_net()` 在各项都成功后才把空间加入全局命名空间列表；失败时则沿已成功的操作反向执行相应退出阶段。逆序的意义在于 B 若使用了 A 建立的基础对象，B 应先停止使用，A 才能回收。失败操作本身还要善后它在返回错误前已取得的资源。

从全局列表看不见这次新建，并不能据此推断 A、B 从未分配资源。阅读一次失败路径，应分别标出何时分配、何时对其他读者可见、哪些回调已成功以及谁回收它们。这也解释了为什么“功能注册一次”和“为每个空间准备一份实例”必须分开研究。[Linux `v6.1.194` 的建立与回退](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/net_namespace.c?h=v6.1.194#n335)

## 4. 内核源码索引与参考资料

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`init/main.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/init/main.c?h=v6.1.194#n1101)、[`init/Kconfig`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/init/Kconfig?h=v6.1.194#n1268)、[`include/net/net_namespace.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/net_namespace.h?h=v6.1.194#n60) | 初始化入口、命名空间选项和回环设备指针 |
| [`net/core/net_namespace.c` 第 313 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/net_namespace.c?h=v6.1.194#n313)、[`net/core/net_namespace.c` 第 1196 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/net_namespace.c?h=v6.1.194#n1196) | 建立、回退、异步清理，以及为已有空间注册操作 |
| [`cleanup_net()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/net_namespace.c?h=v6.1.194#n583) | 从可见列表移除及分阶段退出 |
| [`net/core/dev.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n11716)、[`drivers/net/loopback.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/loopback.c?h=v6.1.194#n215) | 回环操作注册和按空间分配的实例 |

别名语义见 iproute2 `v6.1.0` 的 [ip-link(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0)。

## 5. 基础验证

按[基础网络隔离实验](../labs/network-basics/README.md)搭建两端，先查看两个空间的回环设备，再只改 A 的回环别名。使用该实验新建且未设别名的 `lo`。如已运行过本步骤，先按实验页清理旧拓扑并重建。

```sh
sudo ip -n mln-a link show dev lo
sudo ip -n mln-b link show dev lo
sudo ip -n mln-a link set dev lo alias only-in-a
sudo ip -n mln-a link show dev lo
sudo ip -n mln-b link show dev lo
```

**预期结果**为只有 A 显示 `only-in-a`。两边即使都显示接口号 1，也能持有不同属性。结束后按原实验停止进程、删除本次两个空间，别名随之释放。

## 6. 本章小结

把“向系统注册一次操作”和“给每个空间建立一次对象”分开，就能理解已有空间与新空间为何都具有回环设备。

## 7. TODO

- [ ] 记录命名挂载点消失后仍有进程持有空间的例子，比较进程退出前后的设备可见性。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](53-network-context-locking-and-rcu.md) · [下一章](55-net-device-lifecycle.md)
