# 第 134 章 SoC 流量加速、硬件 NAT 与 QoS 协同

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Linux `v6.1.194` 的 Netfilter 流表与 MediaTek PPE，iproute2 `v6.1.0`。
> 实验状态：未验证，未测量硬件命中率或整形效果。

## 1. 概述

打开硬件加速后吞吐上升，软件队列的计数却几乎不变。需要回答两个独立问题。流量是否已经由芯片转发？原先承诺的限速、优先级和隔离是否仍然成立？

## 2. 同一条连接的三种处理位置

| 路径 | 处理方式 | 观测约束 |
| --- | --- | --- |
| 经典转发 | 路由、连接跟踪、过滤、网络地址转换（NAT）和发送 | 可在经过的钩子及出口队列上观察 |
| 软件 Flowtable | 入口匹配已建流，复用转发与改写信息 | 命中后绕过后续部分钩子，仍需核实实际输出设备和队列 |
| 硬件流表 | 驱动把受支持的匹配与动作交给包处理引擎（PPE） | 后续报文可能不再经过主机发送队列 |

硬件 NAT 是对特定流执行地址、端口等改写的能力。它不负责替产品决定哪些连接应被授权。初始准入、例外报文、策略变化和失效处理见[第 50 章](../part04-linux-router/50-flowtable.md)及[第 137 章](137-proxy-vpn-and-offload-integration.md)。

## 3. “已请求”与“在转发”相差几步

`nf_flow_table_offload.c` 用工作队列处理增删和统计。`flow_offload_rule_add()` 统计成功次数，返回成功不能证明两个方向都已命中。`flow_offload_work_add()` 成功后设置连接的 `IPS_HW_OFFLOAD_BIT`。

在 MediaTek 示例中，`mtk_flow_offload_replace()` 翻译匹配键和动作，遇到不支持的组合可以返回 `-EOPNOTSUPP`。普通三层条目的 `mtk_foe_entry_commit()` 先把候选项加入软件散列表。再看 `__mtk_ppe_check_skb()` 如何匹配硬件项及调用 `__mtk_foe_entry_commit()`。删除入口是 `mtk_flow_offload_destroy()`。

因此，连接跟踪中的 `[HW_OFFLOAD]` 是重要的控制面证据，仍需方向性计数或端到端测试验证实际命中。这一实现不能直接推广到厂商专有加速引擎。

## 4. 服务质量怎样保留

服务质量（QoS）要在真正经过的瓶颈队列执行。若业务要求[第 77 章](../part06-advanced-networking/77-dscp-ecn-cake-and-sqm.md)中的软件整形，就要让该类流经过对应队列。若转交芯片执行，应逐项核对类别映射、速率单位、突发量、调度层级和拥塞丢弃。仅有优先级映射无法保证总速率上限。

## 5. 基础验证

按[样机实验](../labs/router-validation/README.md)固定同一转发策略和速率上限，依次比较普通转发、软件流表及可用的硬件流表。每轮重建连接，分别观察 `tc -s qdisc show dev DEV`、接收速率、延迟和可用硬件计数。

**预期结果**是路径改变可能改变软件计数覆盖率。若接收速率超过规定上限，先验证单位、突发窗口和瓶颈位置，再决定哪些流应退出卸载。恢复基线并重测，不能把不支持硬件的样本归到硬件组。

## 6. 本章小结

把卸载拆成策略准入、驱动接受、硬件绑定和双向命中，再验证服务质量。每项都需要不同的证据。

## 7. TODO

- [ ] 记录硬件表项老化和出口切换后旧项撤销时长，比较重新建流期间的延迟与限速。

## 8. 参考资料

- Linux `v6.1.194` · [`Documentation/networking/nf_flowtable.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/nf_flowtable.rst?h=v6.1.194#n185)、[`net/netfilter/nf_flow_table_ip.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_flow_table_ip.c?h=v6.1.194#n346)、[`net/netfilter/nf_flow_table_offload.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_flow_table_offload.c?h=v6.1.194#n955)、[`drivers/net/ethernet/mediatek/mtk_ppe_offload.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/mediatek/mtk_ppe_offload.c?h=v6.1.194#n236)、[`drivers/net/ethernet/mediatek/mtk_ppe.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/mediatek/mtk_ppe.c?h=v6.1.194#n570)、[`drivers/net/ethernet/mediatek/mtk_ppe.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/mediatek/mtk_ppe.c?h=v6.1.194#n629)。
- iproute2 `v6.1.0` · [`tc.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc.8?h=v6.1.0)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](133-switchdev-devlink-and-offload-state.md) · [下一章](135-cfg80211-and-mac80211.md)
