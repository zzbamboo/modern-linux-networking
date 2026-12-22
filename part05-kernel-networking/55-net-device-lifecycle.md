# 第 55 章 `struct net_device` 与网络设备生命周期

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`，操作与环境沿用基础网络隔离实验。
> 实验状态：Linux 实验未验证。

## 1. 概述

在[第 6 章](../part01-fundamentals/06-network-interfaces-and-devices.md)，`ip link` 能列出一块尚未启用的网卡。驱动已经完成了哪些工作？如果把接口关掉，再次启用还要重新注册吗？理解 `struct net_device` 要区分对象注册、管理状态与下层载波。

## 2. 设备对象与操作表

`struct net_device` 是网络核心表示接口的对象。用所在网络命名空间、`ifindex` 和时间定位一次观察。名称可变，删除后接口号也可能复用。`netdev_ops` 指向 `struct net_device_ops`，驱动按需提供回调。

| 阶段 | 关键操作 | 读代码时检查 |
| --- | --- | --- |
| 分配与设置 | `alloc_netdev_mqs()` 等按队列数量和私有数据大小分配对象，调用设置方法 | 此时驱动可以填写操作表；若等到注册后才补齐，查到设备的其他内核路径就可能观察到半配置对象 |
| 注册 | `register_netdevice()` 可调用 `ndo_init`，完成校验并发布设备 | 注册失败的出口分别释放了什么 |
| 打开和关闭 | 启用时可调用 `ndo_open`，关闭时可调用 `ndo_stop` | 设备仍然可以在空间里被找到，驱动按需申请或撤销运行资源 |
| 注销与释放 | 关闭、移出索引、通知相关子系统、等待引用消退并回收 | 注销回调 `ndo_uninit` 与最终释放的职责不同 |

有些设备没有打开回调。即使打开成功，下层链路也可能尚不可用。链路恢复通常无需重新分配设备。

## 3. 谁负责最终释放

普通驱动在未持有 RTNL 时可用 `register_netdev()` 和 `unregister_netdev()`，前者内部取得锁并调用 `register_netdevice()`。已持锁的路径可使用 `register_netdevice()` 和 `unregister_netdevice()`。不要在已持锁路径重复获取同一互斥锁。

以 Dummy 驱动为例，`dummy_setup()` 设置 `needs_free_netdev`。注册成功后，注销流程可安排核心释放设备。`dummy_dev_init()` 和 `dummy_dev_uninit()` 分别分配和释放每 CPU 统计。若注册本身失败，自动释放约定尚未生效，仍要查创建者的错误出口。手动管理的驱动则要配对自己的 `free_netdev()`。

### 从一次接口启用区分三种状态

假设设备刚注册，接口尚未启用。按所在空间和 `ifindex` 可以查询它。执行 `ip link set dev <接口> up` 时，核心在既有对象上执行 `__dev_open()`。若驱动打开失败，设备仍处于注册状态，但这次启用未成功。若打开成功，管理标志 `IFF_UP` 生效，物理载波仍要等待驱动报告。拔掉网线也可能产生状态通知，此时管理标志仍为启用。

| 操作 | 应核对的对象或状态 |
| --- | --- |
| 关闭同一接口 | Qdisc 停用，由驱动的停止回调撤销运行资源，原接口仍可查询 |
| 恢复链路 | 观察驱动报告的载波与 `LOWER_UP`，并保留管理状态单独对照 |
| 删除虚拟设备 | 查注销通知和索引移除，再查尚未归还的设备引用 |

`register_netdevice()` 在通知订阅子系统前已把设备加入索引。若 `NETDEV_REGISTER` 通知失败，核心进入注销回退，并清掉 `needs_free_netdev`，让调用者显式释放。判断失败清理时要确认走到了哪一步。例如 `ndo_init` 自己失败时，初始化回调须处理其部分分配。后续阶段失败则有单独的 `ndo_uninit` 路径。见[并发查找](53-network-context-locking-and-rcu.md)。

### 从一次失败的打开区分注册和可用性

驱动完成注册后，管理员已经能按接口名找到设备。随后请求启用接口，打开方法还要取得本次运行需要的资源，例如驱动使用的收发缓冲或中断。若打开失败，管理请求可以报错而接口仍可列出。这与根本没有注册设备有不同的后果，下一次启用可以针对同一个对象再次尝试。

因此，设备列表回答“对象是否已发布”，启用请求及返回值回答“驱动是否接受进入工作状态”，载波和收发进度再回答“下层是否能交付流量”。撤销启用通常要释放运行期资源并停止相应活动；注销还要撤除对外索引并等待使用者退出。若代码把两段清理合并理解，容易把可再次打开的设备误认为已经结束生命周期。

## 4. 内核源码索引与参考资料

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`include/linux/netdevice.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/netdevice.h?h=v6.1.194#n2042)、[`net/core/dev.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n10429) | 设备、操作表、加锁包装和注销后的待办处理 |
| [`drivers/net/dummy.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/dummy.c?h=v6.1.194#n92)、[`Documentation/networking/netdevices.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/netdevices.rst?h=v6.1.194#n90) | 虚拟设备的回调组合、自动释放条件与失败责任 |
| [`__dev_open()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n1468)、[`register_netdevice()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n10199) | 管理启用、注册发布及错误退出 |

## 5. 基础验证

按[基础网络隔离实验](../labs/network-basics/README.md)的“接口状态观察”操作。记录 B 端接口索引，关闭 B，分别查看 A 和 B，再恢复 B。

**预期结果**为 B 管理状态改变时，两端接口仍可列举。A 的下层状态可能随对端改变，原有索引保持不变。最后按实验页清理两端。Veth 的对端行为只用来区分关闭和注销，不能替代物理驱动的资源检查。

## 6. 本章小结

判断设备能否工作要依次检查注册可见性、管理状态和下层链路。判断能否释放还要查引用和释放责任。

## 7. TODO

- [ ] 将 Dummy 的注册失败出口与一块物理网卡探测失败时的资源释放顺序并列记录。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](54-network-initialization-and-netns.md) · [下一章](56-skbuff-page-pool-and-memory.md)
