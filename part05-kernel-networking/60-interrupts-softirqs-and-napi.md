# 第 60 章 硬中断、软中断与 NAPI

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：采用同版内核源码和随附文档。
> 实验状态：已核对轮询分支，实际中断与轮询未验证。

## 1. 概述

一次中断可以带来一批报文，一次轮询也可能只回收发送资源。要解释中断数、轮询次数和包数的差异，可以沿 [第 59 章](59-network-driver-dma-and-rings.md)的 `igb` 队列向量找到网络轮询接口（NAPI）的调度与完成条件。

## 2. 从中断通知到轮询

下图取 `igb` 的 MSI-X 队列中断和普通非线程化 NAPI 路径，箭头含调度关系，跨越了执行上下文。

```mermaid
flowchart TD
    I["队列硬中断 igb_msix_ring"] --> S["napi_schedule 尝试取得调度权"]
    S -->|新调度| L["本 CPU 轮询列表与 NET_RX 软中断"]
    L --> P["net_rx_action 分批轮询"]
    P --> D["igb_poll 回收 TX 并处理 RX"]
    D -->|尚有工作| R["返回预算，等待再轮询"]
    R --> P
    D -->|清理完成| C["napi_complete_done"]
    C -->|允许恢复| E["恢复队列中断"]
```

`netif_napi_add()` 把驱动的轮询方法与 `struct napi_struct` 关联。`napi_schedule_prep()` 检查禁用、已调度等状态，避免同一实例重复入队。普通路径把实例放到每 CPU 的 `softnet_data.poll_list` 并触发 `NET_RX_SOFTIRQ`。软中断可以在中断返回阶段处理，也可能由 `ksoftirqd` 继续处理。线程化 NAPI 另有唤醒分支。

## 3. 两层预算和一个容易漏掉的边界

- **单次轮询。** 普通 `__napi_poll()` 将实例权重作为预算传给回调。`igb_poll()` 先回收发送完成项，再按预算接收。接收工作量达到预算，或发送清理未完成，都可能返回整个预算。
- **一次软中断。** 同一个 CPU 的 `net_rx_action()` 可轮询多个实例。它从本轮总包数预算 `netdev_budget` 中扣除各回调报告的工作量，还检查 `netdev_budget_usecs` 对应的截止时间。任一界限到达都可能增加 `time_squeeze`，让剩余工作留到后续调度。因此这个数反映服务窗口受限，不能换算成丢包数。
- **恰好用完。** 即使最后一个就清空了接收环，`igb` 在本轮收到恰好 `budget` 个包时仍按未完成处理。下轮可能无包可收。只有完成函数允许时，该驱动才重新允许相应中断。

### 当新的工作与完成操作重叠

假设某个队列向量的 NAPI 已被调度，又有一次 `napi_schedule()` 尝试。普通 `napi_schedule_prep()` 会在已经调度时记录 `NAPIF_STATE_MISSED`，避免重复把实例加入列表。随后驱动认为已做完本轮工作，调用 `napi_complete_done()`。如果完成处理读到错过标志，核心保留调度状态、再安排一次轮询，并返回 `false`。`igb` 此时不会走正常的中断重新启用分支。

比较三个观测量时，设备中断统计说明通知次数，`napi_poll` 的 `work` 是回调返回值，接口统计按设备的计数定义累计。收到 63 个包但发送完成项未清完时，`igb` 可能照样返回 64。观察满预算应同时检查收发方向和后续轮询。普通 NAPI 完成过程中也可能刷新 GRO 列表，随后才出现协议层的批量接收事件。见[第 63 章](63-segmentation-and-checksum-offloads.md)。

### 增大预算时，排队可能转移到哪里

假设一次突发到达两个忙碌队列，两者的 NAPI 都由同一个 CPU 服务。允许第一个实例在一轮里处理更多接收工作，可以减少对这批包反复调度的次数，却也可能推迟第二个队列或应用线程取得 CPU 的时间。若瓶颈本来就在应用读取，提前把更多包送到协议栈，只会让等待发生在另一处。满预算返回本身不足以决定应该提高哪个参数。

应把各队列到达量、轮询工作量、软中断的时间或包数限制、套接字积压和业务延迟放在同一时窗。若第一个队列处理进度提高而第二个队列等待变长，这是公平性与批处理之间的权衡；若设备环已经没有可用缓冲，则应回到驱动的补充与回收路径。两种情况都可能表现为 CPU 忙，却需要不同证据。

## 4. 内核源码索引与参考资料

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`napi_schedule_prep()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n6170)、[`napi_complete_done()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n6213) | 错过标志、补调度、完成返回及聚合列表 |
| [`include/linux/netdevice.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/netdevice.h?h=v6.1.194#n482)、[`net/core/dev.c` 第 4513 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n4513) | 调度准备、本地入队、线程化分支 |
| [`net/core/dev.c` 第 6667 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n6667)、[`net/core/dev.c` 第 6837 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n6837)、[`kernel/softirq.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/kernel/softirq.c?h=v6.1.194) | 回调权重、软中断预算与执行环境 |
| [`drivers/net/ethernet/intel/igb/igb_main.c` 第 7033 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/intel/igb/igb_main.c?h=v6.1.194#n7033)、[`drivers/net/ethernet/intel/igb/igb_main.c` 第 8158 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/intel/igb/igb_main.c?h=v6.1.194#n8158) | 队列中断、轮询返回值与重新启用中断 |
| [`include/trace/events/napi.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/trace/events/napi.h?h=v6.1.194#n14) | 轮询事件的设备名、工作量和预算字段 |

## 5. 基础验证

只读比较驱动与网络核心的两个判断。

```sh
sed -n '8169,8192p' drivers/net/ethernet/intel/igb/igb_main.c
sed -n '6679,6694p' net/core/dev.c
```

假设预算为 64，发送已清完，分别代入接收 63 和 64。**预期结果**为前者尝试完成，后者返回 64。观察运行内核时可按 [第 74 章](74-kernel-network-debugging-and-regression.md)的方法先查 `napi:napi_poll` 的 `format`，注意其设备字段是 `dev_name`。虚拟接口实验无法验证这款网卡的中断行为。

## 6. 本章小结

中断负责通知，NAPI 控制何时轮询，驱动与核心各自有预算。解释满预算返回值要先读驱动实际计算方式。

## 7. TODO

- [ ] 在相同负载窗口对齐队列中断增量、轮询的 work 与 budget 及网卡丢包统计。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](59-network-driver-dma-and-rings.md) · [下一章](61-packet-receive-path.md)
