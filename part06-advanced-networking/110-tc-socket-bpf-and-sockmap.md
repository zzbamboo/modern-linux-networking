# 第 110 章 TC BPF、Socket BPF 与 Sockmap

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Linux `v6.1.194` 网络 BPF 接口，iproute2 `v6.1.0`。
> 实验状态：已在 macOS 上执行本章只读源码检索，Linux 网络实验未验证。

## 1. 概述

一个过滤程序返回整数 0，包会通过还是被丢弃？TC 直接动作、传统套接字过滤和套接字消息裁决各有自己的返回约定。把一段逻辑移到另一个挂点之前，先检查输入对象和输出语义。本章比较三类网络 BPF 挂点的返回码，并说明 Sockmap 如何连接两个套接字。

## 2. 为什么返回码需要逐挂点理解

BPF 程序在不同位置处理的对象不同：设备上的包、套接字接收候选、应用发送的消息。同一个整数 0 在这些位置有相反或不同的含义。混淆返回码是网络 BPF 最常见的故障来源之一。

## 3. 同一个数值的几种解释

| 程序位置 | 处理对象 | 返回值或作用 |
| --- | --- | --- |
| TC BPF 分类器 | 设备入口或出口处的包 | 普通分类模式返回 0 可继续找其他匹配项 |
| TC 直接动作（direct-action） | `__sk_buff` 上下文 | `TC_ACT_OK` 为 0 允许继续，`TC_ACT_SHOT` 丢弃 |
| Socket Filter | 某个套接字的接收候选 | 0 拒绝向该套接字交付，正值影响保留长度 |
| `SK_LOOKUP` | 传输层寻找本地接收者 | 可为 TCP 监听或未连接 UDP 选择套接字 |

`cls_bpf_classify()` 在集成动作分支解释动作码、普通分支解释类标识；`sk_filter_trim_cap()` 处理套接字过滤长度时还考虑调用方要求的最小保留值。过滤抓包套接字不会据此阻止系统其他服务接收。

## 4. Sockmap 与 Sockhash 如何连接两端

套接字映射（Sockmap）用整数索引，Sockhash 使用散列键。控制程序把满足条件的套接字放入表中，数据路径可以利用关联的程序决定是否传递或重定向。

以 TCP 为例，`SK_SKB` 流解析程序可划定消息范围、裁决程序处理接收数据；`SK_MSG` 作用于发送消息路径，可用 `bpf_msg_redirect_map()` 选择目标。分段边界与应用消息边界可能不同，两端仍需建立连接并处理背压、半关闭和映射失效，见[第 82 章](82-proxy-architecture-and-tls.md)。

### 写入同一套返回数值会怎样

给同一个四元组分别经过三个受控路径：TC 直接动作中返回 0 时该包继续经过其他处理；普通 TC 分类程序返回 0 时该分类器继续搜索匹配；套接字过滤器返回 0 则会拒绝向这一套接字交付。

对 Sockmap，应用先建立上下游 TCP 套接字，控制程序再登记待重定向的连接。接收侧 `SK_SKB` 可用解析与裁决识别流内单位，发送侧 `SK_MSG` 在发送消息路径决策。消息可能跨多个 TCP 分段，重定向能力也依赖套接字状态和可关联的程序类型；一端关闭或表项变更时应停止将新数据交给失效项。

## 5. 局限

- **返回码因挂点而异**：不能把一段逻辑的返回语义直接套到另一挂点。
- **消息与分段边界不同**：Sockmap 的解析/裁决次数不等于 TCP 分段数。
- **状态失效需自管**：套接字关闭或表项变更时，需按应用约定处理缓冲与半关闭。

## 6. 基础验证

在[第 52 章](../part05-kernel-networking/52-kernel-source-reading.md)的源码根目录比较两个返回值解释点，再看套接字加入映射的位置：

```sh
grep -nE 'exts_integrated|filter_res == 0' net/sched/cls_bpf.c
grep -n 'pkt_len ? pskb_trim' net/core/filter.c
grep -nE 'sock_map_link\(|bpf_msg_redirect_map,' net/core/sock_map.c
```

实机若用 `tc filter show dev r0 ingress` 复核，应先识别是否启用直接动作。本实验未运行。

## 7. 本章小结

先识别程序类型和触发时刻，再解释返回码。设备包、套接字接收副本与应用消息各有独立的处理范围。

## 8. TODO

- [ ] 对照一个消息跨多次写入和多个消息合并提交，记录解析与裁决次数。

## 9. 参考资料

- 项目与工具 · [`tc-bpf.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-bpf.8?h=v6.1.0)。
- Linux `v6.1.194` · [`net/sched/cls_bpf.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/sched/cls_bpf.c?h=v6.1.194#n80)、[`net/core/filter.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/filter.c?h=v6.1.194#n127)、[`net/core/sock_map.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/sock_map.c?h=v6.1.194#n217)、[`include/uapi/linux/bpf.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/bpf.h?h=v6.1.194#n938)、[`Documentation/bpf/prog_sk_lookup.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/bpf/prog_sk_lookup.rst?h=v6.1.194)、[`include/uapi/linux/pkt_cls.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/pkt_cls.h?h=v6.1.194#n64)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](109-xdp-and-af-xdp.md) · [下一章](111-ebpf-network-applications.md)
