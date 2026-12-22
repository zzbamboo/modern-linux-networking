# 第 115 章 多队列、RSS/RPS/RFS/XPS 与 CPU 亲和性

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Linux `v6.1.194` 随树扩展性文档，ethtool 在线手册，实机版本待记录。
> 实验状态：未验证。

## 1. 概述

八个接收队列已经启用，一个 CPU 仍然很忙。先确认压测是否只有一个大流，再把硬件队列、中断 CPU、协议栈 CPU 和应用线程画在同一张表上。本章看四个「选 CPU」的机制各自发生在什么时间、依据什么。

## 2. 为什么需要多层选择

一个包从网卡到应用要经过多个可并行的环节：网卡选队列、中断选 CPU、协议栈选处理核、应用选消费核、发送选队列。任何一层把流量集中到单核，多队列就白费。理解每层选择发生的时机，才能定位「队列分散了却仍单核忙」的原因。

## 3. 四种选择发生在不同时间

| 机制 | 选择依据和结果 | 主要入口 |
| --- | --- | --- |
| 接收侧扩展（RSS） | 网卡按报文字段散列，经间接表选 RX 队列 | `ethtool -x`、硬件分队列统计 |
| 接收包引导（RPS） | 软件按流散列选另一个 CPU 处理接收协议栈 | `rx-N/rps_cpus` |
| 接收流引导（RFS） | 结合应用近期消费位置调整目标 CPU，迁移时考虑在途积压 | `rps_sock_flow_entries` 与 `rx-N/rps_flow_cnt` |
| 发送包引导（XPS） | 按发送 CPU 或关联 RX 队列约束 TX 队列选择 | `tx-N/xps_cpus`、`tx-N/xps_rxqs` |

队列相对路径位于 `/sys/class/net/设备/queues/`。`get_rps_cpu()` 参与接收侧软件选择，`netdev_pick_tx()` 可复用已缓存的发送队列、也可查询 `get_xps_queue()`；驱动有自己的选择逻辑时要另查。

## 4. 亲和性与代价

中断请求（IRQ）的允许 CPU 列表可从 `/proc/irq/编号/smp_affinity_list` 查看，它描述许可范围，实际增量还要读 `/proc/interrupts`。NAPI 轮询可能一次处理多个包，IRQ 数量不能直接换成包速率。

硬件队列已分散时再跨核转交，可能增加处理器间通知与缓存迁移。隧道外层散列字段单一时，内层多流仍可能集中到一个队列——先确定网卡散列层次，再考虑调整。

### 先画一条流，再画多条流

假设网卡把单一 UDP 五元组分到 RX 队列 3，IRQ 在 CPU 2，应用在 CPU 6。没有 RPS 时，初始协议栈工作通常仍在接收轮询所在 CPU；配置 RPS 后，后续协议栈处理可经每 CPU backlog 交到另一核；启用 RFS 且表容量足够时，应用最近的消费 CPU 会影响允许的迁移时机，减少乱序；XPS 决定反向发送采用哪个 TX 队列，不会重新分配前面的 RX 队列。

| 看到的结果 | 验证方向 |
| --- | --- |
| 多流仍挤在一队列 | 硬件散列字段、间接表和隧道是否只散列外层 |
| RX 分散、协议栈单核忙 | IRQ 和 RPS/RFS 目标，应用消费位置 |
| 分布均匀、时延恶化 | 跨 NUMA 访问、跨核通知和每队列积压 |

## 5. 局限

- **散列不保证均匀**：外层字段单一时，内层多流可能挤在一队列。
- **跨核转交有成本**：处理器间通知与缓存迁移可能抵消并行收益。
- **IRQ 数 ≠ 包速率**：NAPI 一次轮询处理多包。
- **NUMA 因素**：均匀分布却跨节点访问可能反而恶化时延。

## 6. 基础验证

在授权物理测试口上用实际接口名替换 `eth0`。单流和多流使用同一总发送速率，分别在开始和结束时读取：

```sh
ethtool -l eth0
ethtool -x eth0
ethtool -S eth0
cat /proc/interrupts
```

**预期结果**为单一散列值通常落在同一接收队列，多流有机会分散。若驱动不提供某项，记录不可用并核对队列目录。本实验未运行。

## 7. 本章小结

按队列、中断、协议处理、应用消费和发送队列分别取证。优化目标是减少瓶颈和跨核成本，不能只追求中断均匀。

## 8. TODO

- [ ] 对照固定与变化的外层 UDP 源端口，记录 RSS 队列分布与应用尾时延。

## 9. 参考资料

- 项目与工具 · [ethtool(8)](https://man7.org/linux/man-pages/man8/ethtool.8.html)。
- Linux `v6.1.194` · [`Documentation/networking/scaling.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/scaling.rst?h=v6.1.194)、[`Documentation/core-api/irq/irq-affinity.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/core-api/irq/irq-affinity.rst?h=v6.1.194)、[`net/core/dev.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n4186)、[`net/core/dev.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n4608)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](114-virtio-vhost-and-sriov.md) · [下一章](116-numa-zero-copy-and-busy-polling.md)
