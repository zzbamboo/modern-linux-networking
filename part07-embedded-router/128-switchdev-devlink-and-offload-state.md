# 第 128 章 Switchdev、Devlink 与硬件转发状态管理

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Linux `v6.1.194` 的 Switchdev、Devlink 与 DSA，iproute2 `v6.1.0`。
> 实验状态：未验证，设备资源及健康报告能力待实板确认。

## 1. 概述

交换端口已加入网桥，软件里也能看到一条转发表记录。如何判断它是否已经下发？如果芯片表项不足，又能从哪里获得证据？这两个问题分别涉及转发状态同步和设备级管理。本章看 Switchdev 与 Devlink 各自管什么。

## 2. 定位与设计目标

DSA、Switchdev、Devlink 三者的定位不同：DSA 描述交换拓扑和用户端口；Switchdev 把 Linux 的桥/VLAN/FDB 配置翻译成发给驱动的事件，并把芯片学习到的地址反向通知回网桥；Devlink 提供设备级管理（实例、端口、资源、健康报告）。设计目标是让 Linux 的软件视图与芯片的硬件转发状态保持一致，并能观察二者是否一致。

| 机制 | 主要对象 | 典型问题 |
| --- | --- | --- |
| DSA | 交换拓扑、用户端口和标签 | 哪个网络设备对应面板口 |
| Switchdev | 桥端口属性、VLAN 对象、FDB 事件 | 软件配置如何交给驱动，学习变化如何反映回网桥 |
| Devlink | 设备实例、端口、可选资源和健康报告器 | 哪些硬件资源有统计，驱动报告了什么故障 |

三者可以出现在同一驱动栈：DSA 在 `dsa2.c` 中注册 Devlink 端口，也在 `slave.c` 中处理 Switchdev 事件。端口注册成功不保证芯片提供容量统计或健康报告器。

## 3. 软硬件分工与数据路径

### 跟踪一条静态 FDB 记录

1. 通过桥端口的 `master` 语义操作静态条目时，网桥维护自己的记录，并可发出 `SWITCHDEV_FDB_ADD_TO_DEVICE`；直接面向设备的 `self` 操作可能绕开桥数据库。
2. 本版 DSA 的 `dsa_slave_switchdev_event_work()` 按主机地址、聚合口或普通端口选择处理分支，添加出错会记录错误，成功后才执行 `dsa_fdb_offload_notify()`——要给异步处理留出观察窗口。
3. 芯片自行学到的动态地址还要考虑反向通知、老化和驱动导出能力。若驱动只能按需转储硬件表，软件和硬件视图可能并不完整对应。

同一广播若已由芯片分发又上送 CPU，桥还需要避免向同一硬件转发域重复泛洪；`offload_fwd_mark` 用于这一判断，与 FDB 输出中单个条目的 `offload` 标志作用不同。

## 4. 关键状态与生命周期

硬件转发状态有四种彼此独立的生命周期事件：**静态配置**（管理员下发）、**芯片学习**（动态地址）、**表项老化**（超时删除）、**首个报文交付**。看到 `offload` 只说明桥接到了卸载通知，不等于芯片已在转发。

学习条目移到另一个端口时，要检查旧端口记录是否清除。芯片资源即使可查询，容量也可能由多个端口共享；资源占用升高时，先确认所报资源确实容纳该类条目，再对照驱动返回和未知单播的实际行为。

## 5. 观测、调试与验证入口

在已启用 DSA 的隔离交换板上，记下一台测试终端的 MAC 和 VLAN，发起同桥通信前后分别采集：

```sh
bridge fdb show
devlink dev show
devlink port show
devlink health show
```

若驱动提供资源，再以实际设备标识运行 `devlink resource show DEV`。**预期结果**是可按端口、地址和 VID 对齐学习记录。未提供资源或健康接口时单独标为「不支持」或「未知」，不能据此认定表满或设备健康。

## 6. 边界与失败模式

- **`master` 与 `self` 语义不同**：`self` 操作可能绕开桥数据库，导致软件与硬件视图脱节。
- **异步下发**：静态条目下发是异步的，要留出观察窗口。
- **软件/硬件视图不全等**：驱动只能按需转储时，看不到不等于不存在。
- **健康报告不等于数据面正确**：设备健康报告提供驱动上报的错误类别，正常条目是否成功转发还要靠数据面验证。

## 7. 基础验证

按上面的观测命令，在发起同桥通信前后采集 `bridge fdb show`、`devlink dev/port/health show`（及可选的 `resource`）。停流等待自然老化，不清空表或触发恢复。本实验未验证。

## 8. 本章小结

区分桥上的配置意图、驱动下发结果、芯片实际转发和反向学习。Devlink 能补充哪些证据取决于驱动注册的能力。

## 9. TODO

- [ ] 比较设备重启前后静态表恢复与动态表重学，补充一次资源不足的驱动错误记录。

## 10. 参考资料

- Linux `v6.1.194` · [`Documentation/networking/switchdev.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/switchdev.rst?h=v6.1.194#n200)、[`net/switchdev/switchdev.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/switchdev/switchdev.c?h=v6.1.194#n280)、[`net/dsa/slave.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/dsa/slave.c?h=v6.1.194#n3247)、[`net/dsa/dsa2.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/dsa/dsa2.c?h=v6.1.194#n529)、[`net/devlink/leftover.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/devlink/leftover.c?h=v6.1.194#n10911)、[`net/devlink/leftover.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/devlink/leftover.c?h=v6.1.194#n7485)、[`Documentation/networking/devlink/devlink-health.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/devlink/devlink-health.rst?h=v6.1.194)。
- Linux `v6.1.194` 桥硬件转发域 · [`net/bridge/br_switchdev.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_switchdev.c?h=v6.1.194#n67)。
- iproute2 `v6.1.0` · [`bridge.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/bridge.8?h=v6.1.0)、[`devlink-dev.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/devlink-dev.8?h=v6.1.0)、[`devlink-port.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/devlink-port.8?h=v6.1.0)、[`devlink-resource.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/devlink-resource.8?h=v6.1.0)、[`devlink-health.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/devlink-health.8?h=v6.1.0)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](127-dsa-and-bridge-vlan-integration.md) · [下一章](129-soc-flow-acceleration-and-hardware-qos.md)
