# 第 129 章 SoC 流量加速、硬件 NAT 与 QoS 协同

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Linux `v6.1.194` 的 Netfilter 流表与 MediaTek PPE，iproute2 `v6.1.0`。
> 实验状态：未验证，未测量硬件命中率或整形效果。

## 1. 概述

打开硬件加速后吞吐上升，软件队列的计数却几乎不变。需要回答两个独立问题：流量是否已经由芯片转发？原先承诺的限速、优先级和隔离是否仍然成立？本章看一条连接在三种处理位置之间如何流转，以及 QoS 在卸载后如何保留。

## 2. 定位与设计目标

硬件加速的目标是让已建流绕开主机的逐包处理，由包处理引擎（PPE）直接匹配并改写。但加速不能破坏原有策略：准入、限速、审计、撤销都要在「绕过主机」之后仍然成立。硬件 NAT 只负责对特定流做地址/端口改写，**不负责替产品决定哪些连接应被授权**。

## 3. 软硬件分工与数据路径

| 路径 | 处理方式 | 观测约束 |
| --- | --- | --- |
| 经典转发 | 路由、连接跟踪、过滤、NAT 和发送 | 可在经过的钩子及出口队列上观察 |
| 软件 Flowtable | 入口匹配已建流，复用转发与改写信息 | 命中后绕过后续部分钩子，仍需核实实际输出设备和队列 |
| 硬件流表 | 驱动把受支持的匹配与动作交给 PPE | 后续报文可能不再经过主机发送队列 |

### 「已请求」与「在转发」相差几步

`nf_flow_table_offload.c` 用工作队列处理增删和统计；`flow_offload_rule_add()` 尝试下发原方向，按流标志决定是否下发应答方向；只要有一次下发被接受，`flow_offload_work_add()` 就可以设置连接的 `IPS_HW_OFFLOAD_BIT`。

以本版 MediaTek 驱动为例，驱动先翻译匹配与改写动作，普通三层候选项可先进入软件散列表；接收路径收到硬件报告的特定未绑定原因时，再尝试匹配候选项并绑定到硬件表。可从 `mtk_flow_offload_replace()`、`mtk_poll_rx()` 和 `__mtk_ppe_check_skb()` 核对这三步。这一实现不能直接推广到厂商专有加速引擎。

## 4. 关键状态与生命周期

连接跟踪中的 `[HW_OFFLOAD]` 是重要的控制面证据，但它只说明「已请求并至少一侧被接受」，仍需方向性计数或端到端测试验证实际命中。关键状态的生命周期是：策略准入 → 驱动接受 → 硬件绑定 → 双向命中，每步都需要不同证据。

## 5. 观测、调试与验证入口

服务质量（QoS）要在真正经过的瓶颈队列执行：若业务要求[第 77 章](../part06-advanced-networking/77-dscp-ecn-cake-and-sqm.md)中的软件整形，就要让该类流经过对应队列；若转交芯片执行，应逐项核对类别映射、速率单位、突发量、调度层级和拥塞丢弃——仅有优先级映射无法保证总速率上限。

假设 WAN 口协商为 1 Gbit/s、业务规定的出口上限是 200 Mbit/s。先确认普通转发在这一出口排队且同层计量下的稳态速率符合规定；软件流表的出包仍可能经过相关队列。若换到硬件路径后主机队列字节增量降低、且接收速率超出允许范围，再从硬件出口队列确认该速率约束是否已接管。用 `tc -s qdisc show dev DEV` 观察队列计数，在同样负载下比较排队时延和速率，可排除「将队列绕过误记为整形优化」。

## 6. 边界与失败模式

- **`[HW_OFFLOAD]` 不等于正在转发**：只是控制面证据，需方向性计数验证实际命中。
- **QoS 绕过瓶颈队列即失效**：换到硬件路径后若主机队列计数降低，要确认硬件出口队列是否接管了限速。
- **实现不可推广**：MediaTek PPE 的三步流程不代表厂商专有引擎的行为。
- **策略失效要能撤销**：初始准入、例外报文、策略变化和失效处理见[第 50 章](../part04-linux-router/50-flowtable.md)及[第 132 章](132-proxy-vpn-and-offload-integration.md)。

## 7. 基础验证

按[样机实验](../labs/router-validation/README.md)固定同一转发策略和速率上限，依次比较普通转发、软件流表及可用的硬件流表。每轮重建连接，分别观察 `tc -s qdisc show dev DEV`、接收速率、延迟和可用硬件计数。

**预期结果**是路径改变可能改变软件计数覆盖率。若接收速率超过规定上限，先验证单位、突发窗口和瓶颈位置，再决定哪些流应退出卸载。本实验未验证。

## 8. 本章小结

把卸载拆成策略准入、驱动接受、硬件绑定和双向命中，再验证服务质量。每项都需要不同的证据。

## 9. TODO

- [ ] 记录硬件表项老化和出口切换后旧项撤销时长，比较重新建流期间的延迟与限速。

## 10. 参考资料

- Linux `v6.1.194` · [`Documentation/networking/nf_flowtable.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/nf_flowtable.rst?h=v6.1.194#n185)、[`net/netfilter/nf_flow_table_ip.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_flow_table_ip.c?h=v6.1.194#n346)、[`net/netfilter/nf_flow_table_offload.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_flow_table_offload.c?h=v6.1.194#n955)、[`drivers/net/ethernet/mediatek/mtk_ppe_offload.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/mediatek/mtk_ppe_offload.c?h=v6.1.194#n236)、[`drivers/net/ethernet/mediatek/mtk_ppe.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/mediatek/mtk_ppe.c?h=v6.1.194#n570)、[`drivers/net/ethernet/mediatek/mtk_ppe.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/mediatek/mtk_ppe.c?h=v6.1.194#n629)。
- Linux `v6.1.194` 接收路径观察 PPE 命中原因 · [`drivers/net/ethernet/mediatek/mtk_eth_soc.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/mediatek/mtk_eth_soc.c?h=v6.1.194#n1938)。
- iproute2 `v6.1.0` · [`tc.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc.8?h=v6.1.0)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](128-switchdev-devlink-and-offload-state.md) · [下一章](130-cfg80211-and-mac80211.md)
