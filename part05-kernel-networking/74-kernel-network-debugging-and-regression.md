# 第 74 章 内核网络调试、Tracepoint 与回归验证

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Linux 同版 tracefs 与事件定义，工具版本见配套实验。
> 实验状态：Linux 实验未验证。

## 1. 概述

版本更新后，A 仍能访问 R，却不能经 R 到达 B。只在 `r1` 上看到少了一个请求，无法区分路由、转发检查、邻居、排队和观测失败。先用一对已知行为不同的请求校准观察点，再用相同条件比较两个版本。

## 2. 选择能回答问题的跟踪点

跟踪点（Tracepoint）是代码中的观测位置。事件定义决定写入什么字段，事件跟踪系统通过 tracefs 提供开关、过滤器和缓冲区。先在运行内核查 `events/系统/事件/format`，再读调用点。打印出来的标签未必能直接用作过滤字段。

| 事件 | 本版本位置或字段 | 能回答什么 |
| --- | --- | --- |
| `net:netif_receive_skb` | 公共接收函数入口，含 `name`、`len` 和 `skbaddr` | 哪个当前设备进入接收核心，见 [第 61 章](61-packet-receive-path.md) |
| `net:net_dev_queue` | 已选择发送队列，尚未判断 `q->enqueue` | 到达设备提交路径，未必排队 |
| `net:net_dev_start_xmit` | 调用发送方法前，含 `queue_mapping`、`gso_size` 等 | 驱动即将接收怎样的 skb |
| `net:net_dev_xmit` | 发送方法返回，含 `rc` | 驱动调用的结果，不能确认物理完成 |
| `napi:napi_poll` | `dev_name`、`work`、`budget` | 某次轮询返回多少工作量，见 [第 60 章](60-interrupts-softirqs-and-napi.md) |
| `skb:kfree_skb` | `location`、`protocol`、`reason` | 为释放原因提供线索，缺少上述设备名字段，不能直接复用同一过滤器 |

抓包保留报文身份，接口计数提供增量，跟踪点提供内核位置。skb 地址会复用，克隆、聚合和分段也会改变对应关系。网络软中断可能在其他任务上下文处理，只按 `ping` 的进程号过滤会漏掉事件。

## 3. 从第一个分歧开始排查

| 与可用基线相比 | 下一项检查 |
| --- | --- |
| `r0` 有请求，缺少 `r1` 提交 | 确认目标确实是 B。检查带入接口的路由、TTL、转发开关、过滤计数和下一跳解析 |
| 已见 `net_dev_queue`，缺少发送开始 | 查 [第 73 章](73-qdisc-internals.md)的积压、重排、队列停止及 [第 63 章](63-segmentation-and-checksum-offloads.md)的软件分段或校验失败 |
| 已见发送返回，B 没有对应请求 | 查返回码、实际出口、对端接收与抓包丢失。物理设备另查发送完成 |
| 有应答但事件缺失 | 检查运行版本、过滤字段、事件是否启用、缓冲区覆盖及旁路。优先修复观测条件 |

把一次回归写成可反驳的判断。例如“候选版本接受了请求，但没有向出口驱动提交”要求入站证据在两个版本都成立，差异首先出现在提交之前。当邻居表一个是冷态、另一个是热态时，这个对照还不能归因于版本。应对齐版本、配置、输入、初态和采集窗口，恢复基线后重测。跨 CPU 的打印顺序只能辅助关联，不能替代因果次序。

### 把一次缺失判定写成可复测的证据

假设候选内核的转发组只在 `r0` 抓到请求。先用本地组确认 `r0` 的接收和发送观测仍有效，再用 TTL 为 1 的一组确认抓包可以识别超时差错引用的原请求。三组分别使用独立 Echo 标识符。接口名过滤的跟踪事件仍会收进其他报文，按抓包中的地址、标识符和序号判定哪组请求缺失，用跟踪数据缩小范围。

若候选版本的正常转发组在 `r0` 出现 TTL 足够的请求，`r1` 没有匹配报文，且该组的事件字段、开启状态、缓冲和抓包丢失都已核对，再查 `FORWARD` 计数、下一跳状态和出口提交。恢复基线重跑时，也要用相同的配置、邻居预热、起始 TTL 和负载。若候选版本可重复地漏转发，而基线在相同输入下持续成功，就把它记为待定位的回归。

如果需要加观测点，按假设选择最少的事件。例如 `fib:fib_table_lookup` 可以说明表查询的结果，`skb:kfree_skb` 可以提供释放原因。两者的字段不同，分别核对运行内核的 `format`。比较跨 CPU 时间戳时，保存所用的跟踪时钟及两侧抓包时间基准。

### 一条跟踪记录为何不能直接当作一个线上包

假设基线版本对一个请求触发一次设备发送事件，候选版本记录到两次。要声称“重复发包”，先核对事件所在层和对象身份：同一业务字节可能先交给 VLAN 等逻辑设备，再交给下层物理接口；分段工作的位置改变也会改变 skb 个数。仅用 skb 地址关联又可能遇到复制、释放和地址重用。

可把证据拆成两条线。一条按设备、方向、事件名和相邻事件顺序追内核处理，另一条在链路两端按协议标识、序号或数据范围追实际交付。若事件多出一次而线上数据区间只出现一次，差异发生在处理表示或采集口径。若两线都显示重复，再检查重复发生在哪个设备边界，并核实采集窗口没有丢记录。

## 4. 内核源码索引与参考资料

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [FIB 跟踪事件定义](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/trace/events/fib.h?h=v6.1.194)、[设备收发事件定义](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/trace/events/net.h?h=v6.1.194) | 追加的查表观测及设备事件的字段边界 |
| [`include/trace/events/net.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/trace/events/net.h?h=v6.1.194#n14)、[`include/trace/events/napi.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/trace/events/napi.h?h=v6.1.194#n14)、[`include/trace/events/skb.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/trace/events/skb.h?h=v6.1.194#n24) | 网络收发、轮询与释放事件的字段 |
| [`net/core/dev.c` 第 5463 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n5463)、[`net/core/dev.c` 第 4376 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n4376)、[`net/core/dev.c` 第 3729 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n3729) | 接收、选择队列后和调用驱动前后的准确位置 |
| [`kernel/trace/Kconfig`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/kernel/trace/Kconfig?h=v6.1.194#n144)、[`kernel/trace/trace.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/kernel/trace/trace.c?h=v6.1.194#n8528)、[`kernel/trace/trace_events.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/kernel/trace/trace_events.c?h=v6.1.194#n1737) | 事件支持、每 CPU 缓冲统计和字段格式 |
| [`Documentation/trace/events.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/trace/events.rst?h=v6.1.194#n102)、[`Documentation/trace/ftrace.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/trace/ftrace.rst?h=v6.1.194#n3418) | 事件过滤、实例建立和回收 |

系列文档另见 [Event Tracing](https://docs.kernel.org/6.1/trace/events.html) 和 [ftrace](https://docs.kernel.org/6.1/trace/ftrace.html)。

## 5. 基础验证

执行[内核收发跟踪与回归实验](../labs/kernel-tracing/README.md)。它在同一 R 上固定两个观察接口，每组单独创建跟踪实例，比较以下三个输入。

| 输入 | 预期结果 |
| --- | --- |
| A 请求 R，TTL 为 8 | R 左侧本地应答，右侧无对应请求 |
| A 请求 B，TTL 为 8 | R 左侧接收，右侧发出 TTL 为 7 的请求，反向有应答 |
| A 请求 B，TTL 为 1 | R 不向右转交该请求，在允许发送差错时向左返回超时消息 |

第三组提供已知不转发的对照。只有抓包确认了差错类型，才能把非零退出状态归因于跳数耗尽。结束后检查实例和命名空间均已清理。

## 6. 本章小结

把事件放回源码位置，用抓包识别同一个请求，再对照可用基线找出第一个发生差异的位置。

## 7. TODO

- [ ] 在目标内核保存三组可重复的原始记录，固定工具与配置后再运行一次候选版本并复核差异。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](73-qdisc-internals.md) · [下一章](../part06-advanced-networking/75-traffic-control-and-actions.md)
