# 第 63 章 GRO、GSO、TSO 与校验和卸载机制

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：同版内核文档，tcpdump 在线手册、iperf3 3.22.1 调用说明。
> 实验状态：Linux 实验未验证。

## 1. 概述

发送端抓到一个超过接口 MTU 的 TCP 包，还提示校验和错误，对端却能收到完整数据。要解释这组观察，先确认抓包点看到的是哪个阶段的 skb，再判断分段和校验和工作交给了谁。

## 2. 合并与拆分的单位

| 机制 | 处理位置 | 工作单位的变化 |
| --- | --- | --- |
| 通用接收聚合（GRO） | 接收端，常在 NAPI 中 | 将满足条件的多个段组合为较大的 skb，减少上层重复处理 |
| 通用分段卸载（GSO） | 发送路径的通用表示与软件分段框架 | 用元数据描述待分段的包，必要时在软件中生成一组 skb |
| TCP 分段卸载（TSO） | 支持该能力的发送设备 | 设备按协议头和参数生成多个 TCP 段，并完成相应校验和 |

`tcp_gro_receive()` 检查序号连续性、确认号、标志和选项等。即使同属一个流，缺一段也不能直接跨过缺口合并。发送侧 `skb_shared_info` 中的 `gso_type` 指示类型，普通 TCP 的 `gso_size` 表示每段目标载荷上限，`gso_segs` 可记录段数。分段生成各自的 TCP 首部和序号，与 [第 28 章](../part03-layer3/28-fragmentation-pmtu-and-mss.md)的 IP 分片不同。

## 3. 校验和状态要结合方向

| `skb->ip_summed` | 常见含义 |
| --- | --- |
| 接收 `CHECKSUM_NONE` | 没有可用的卸载校验结果，交给协议栈按需核验 |
| 接收 `CHECKSUM_UNNECESSARY` | 对适用协议已有足够的验证信息，可免去相应校验计算 |
| 接收 `CHECKSUM_COMPLETE` | `skb->csum` 提供报文校验和计算结果，协议层仍要结合自身规则判定 |
| 发送 `CHECKSUM_PARTIAL` | 从 `csum_start` 指定位置开始计算，将结果写到该位置加 `csum_offset` 的字段 |

`validate_xmit_skb()` 按当前报文的有效设备特性选择处理。若需要软件分段则调用 `skb_gso_segment()`。非该分支还会检查线性化和部分校验和，必要时由软件补齐。虚拟设备可以把部分工作继续交给后续路径。

### 用同一段 TCP 字节流比较三个位置

取 4000 字节连续 TCP 数据，首字节相对序号为 1001。IPv4 首部 20 字节、TCP 首部 32 字节、路径 MTU 1500 时，每段载荷预算为 `1500 − 20 − 32 = 1448`。按此预算分满，三个字节区间为 `[1001,2449)`、`[2449,3897)`、`[3897,5001)`。线上三份 IP 包分别长 1500、1500、1156 字节。下面在不同位置始终追踪这个区间，长度不计链路首部。

| 观察位置 | 可能看到的单位 |
| --- | --- |
| 设备提交前 | 一份 GSO skb，携带 `gso_size` 和校验和计算位置 |
| 驱动入口或独立链路观察点 | 软件分段后驱动可收到多个 skb，TSO 路径则可能提交一个大 skb，由设备在链路上生成多个段 |
| 接收协议层 | GRO 可再次合并连续数据。丢段、标志变化或不兼容选项会影响合并边界 |

`netif_skb_features()` 根据当前 skb 的封装、标签和设备检查结果计算有效特性。因此，同一个接口支持普通 TCP 的 TSO，也可能对某类封装回落到软件处理。发送抓包看到预填校验字段时，先查抓包位置及 `CHECKSUM_PARTIAL` 的计算约定。只有独立的链路观测，或接收端明确的协议校验结果，才能进一步判断线上校验和。

### 改变分段位置后，用什么量核对两份抓包

保持上述 4000 字节、MTU 和分段大小不变。设备支持 TSO 且本包满足条件时，驱动可以接到一个描述 `[1001,5001)` 的大 skb。如果最后一级设备不能承担所请求的分段，发送路径可能要先用软件生成三个 skb。两种情况在驱动入口的记录数不同，链路上应传送的有效序号范围相同。观察点必须说明是在分段之前、之后还是在独立链路上。

再设中间段 `[2449,3897)` 在途中丢失，另外两段已经到达。接收方即使暂存了后一段，累计确认仍不能越过 2449。三个包里究竟缺了哪段，要对齐字节区间、首发与重传时序；既不能用发送端一个大 skb 证明三段都已上网，也不能用 GRO 合并后的记录条数计算丢包量。

## 4. 内核源码索引与参考资料

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`netif_skb_features()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n3688)、[`validate_xmit_skb()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n3800) | 逐 skb 的有效特性、软件分段与校验回退 |
| [`net/core/gro.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/gro.c?h=v6.1.194#n530)、[`net/ipv4/tcp_offload.c` 第 260 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_offload.c?h=v6.1.194#n260) | 聚合候选、TCP 合并条件与结束时机 |
| [`net/core/dev.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n3800)、[`net/ipv4/tcp_offload.c` 第 132 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_offload.c?h=v6.1.194#n132) | 能力判断、软件分段及序号调整 |
| [`include/linux/skbuff.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/skbuff.h?h=v6.1.194#n106)、[`Documentation/networking/segmentation-offloads.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/segmentation-offloads.rst?h=v6.1.194#n27) | 不同方向的校验和语义与分段元数据 |

观测选项见 [tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html) 与 [iperf3 调用说明](https://software.es.net/iperf/invoking.html)。

## 5. 基础验证

先做一个量纲检查。假设 TCP 载荷 4000 字节，`gso_size=1448`，不考虑重传，**预期结果**为分成 1448、1448、1104 字节三段。分段前后的包数不同，覆盖的序号区间相同。

再复用[软件路由器实验](../labs/linux-router/README.md)步骤 E 中未启用流表的那轮传输。开始前在 A 和 B 各开一个终端，分别执行下面第一行和第二行。记录 A 发起的各连接的源端口，用两端地址和端口区分数据连接与控制连接。

```sh
sudo ip netns exec mln-left tcpdump -ni a0 -S -vv 'tcp port 5201'
sudo ip netns exec mln-right tcpdump -ni b0 -S -vv 'tcp port 5201'
```

**预期结果**为同一方向的数据可按绝对序号范围对齐，包数、单包长度或校验提示可能不同。若两端都显示大包，需记录 Veth 两端的卸载能力。这里没有独立物理链路抓包点，不能据此证明硬件 TSO。用 `Ctrl+C` 停止两个观察终端，按实验页清理。

## 6. 本章小结

优先比较字节范围与协议语义。只有先确定抓包位置和卸载状态，单包长度及校验提示才有可比性。

## 7. TODO

- [ ] 在可独立抓取线速帧的隔离链路对照发送前、链路上与接收聚合后的序号范围。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](62-packet-transmit-path.md) · [下一章](64-bridge-and-vlan-internals.md)
