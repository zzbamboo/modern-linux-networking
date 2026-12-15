# 术语表

按问题查常用术语。章节链接指向集中解释该概念的位置。协议与实现的版本依据见[参考资料](../references/README.md)。

## 帧从哪里转发，包交给谁

| 缩写或术语 | 全称与含义 | 讲解 |
| --- | --- | --- |
| VLAN | Virtual Local Area Network，虚拟局域网。用于划分二层广播域 | [第 18 章](../part02-layer2/18-vlan-and-qinq.md) |
| PVID | Port VLAN Identifier，端口默认 VLAN 标识。用于确定未标记入帧的 VLAN 归属 | [第 19 章](../part02-layer2/19-vlan-aware-bridge.md) |
| FDB | Forwarding Database，转发数据库。启用 VLAN 过滤时，网桥用 MAC 与 VID 查找目的端口或本地项 | [第 17 章](../part02-layer2/17-bridge-fdb.md)、[第 64 章](../part05-kernel-networking/64-bridge-and-vlan-internals.md) |
| 邻居表 | Neighbor Table。以太网上按设备和下一跳 IP 地址查询链路层地址与可达状态 | [第 26 章](../part03-layer3/26-arp-ndp-and-neighbors.md)、[第 65 章](../part05-kernel-networking/65-neighbor-state-machine.md) |
| ARP / NDP | Address Resolution Protocol，地址解析协议。Neighbor Discovery Protocol，邻居发现协议。分别用于 IPv4 和 IPv6 的邻居地址解析，NDP 还承担路由器发现等职责 | [第 26 章](../part03-layer3/26-arp-ndp-and-neighbors.md)、[第 65 章](../part05-kernel-networking/65-neighbor-state-machine.md) |
| RIB | Routing Information Base，路由信息库。控制平面用它组织候选路由 | [第 29 章](../part03-layer3/29-linux-routing-model-and-fib.md) |
| FIB | Forwarding Information Base，转发信息库。根据查找条件确定下一跳、本地交付等处理结果 | [第 29 章](../part03-layer3/29-linux-routing-model-and-fib.md)、[第 68 章](../part05-kernel-networking/68-fib-and-ip-forwarding-internals.md) |
| RPDB | Routing Policy Database，路由策略数据库。按规则决定查表顺序或执行其他动作 | [第 31 章](../part03-layer3/31-policy-routing-and-fwmark.md) |
| VRF | Virtual Routing and Forwarding，虚拟路由与转发。Linux 用 VRF 设备关联路由表，划分三层路由域 | [第 33 章](../part03-layer3/33-vrf.md) |

## 连接状态与报文长度

| 缩写或术语 | 全称与含义 | 讲解 |
| --- | --- | --- |
| MTU / PMTU | Maximum Transmission Unit，最大传输单元。Path MTU 是给定方向和路径上各段 MTU 的最小值 | [第 6 章](../part01-fundamentals/06-network-interfaces-and-devices.md)、[第 28 章](../part03-layer3/28-fragmentation-pmtu-and-mss.md) |
| MSS | Maximum Segment Size，最大报文段大小。计 TCP 数据，不含 IP 与 TCP 首部 | [第 4 章](../part01-fundamentals/04-tcp-connections-and-congestion-control.md)、[第 28 章](../part03-layer3/28-fragmentation-pmtu-and-mss.md) |
| RTT / RTO | Round-Trip Time，往返时间。Retransmission Timeout，重传超时。前者的测量用于估计后者 | [第 4 章](../part01-fundamentals/04-tcp-connections-and-congestion-control.md) |
| Conntrack | Connection Tracking，连接跟踪。将原始与应答方向的报文关联到同一记录，UDP 也能被跟踪 | [第 41 章](../part04-linux-router/41-conntrack-and-flow-marks.md)、[第 72 章](../part05-kernel-networking/72-conntrack-and-nat-internals.md) |
| SNAT / DNAT | Source / Destination Network Address Translation，源地址转换与目的地址转换。按改写的地址字段区分 | [第 42 章](../part04-linux-router/42-nat-and-hairpin.md) |
| TPROXY | Transparent Proxy，透明代理。Linux 可将流量交给透明套接字，保留原目的地址，需配合本地交付路径 | [第 87 章](../part06-advanced-networking/87-transparent-proxy-tproxy.md) |
| ICE | Interactive Connectivity Establishment，交互式连接建立。通过连通性检查和提名选择候选对 | [第 99 章](../part06-advanced-networking/99-stun-turn-and-ice.md) |

## 内核收发与设备

| 缩写或术语 | 全称与含义 | 讲解 |
| --- | --- | --- |
| skb | `struct sk_buff` 的常用简称。一个对象可以关联多段数据 | [第 56 章](../part05-kernel-networking/56-skbuff-page-pool-and-memory.md) |
| DMA | Direct Memory Access，直接内存访问。网卡用映射后的地址访问收发缓冲 | [第 59 章](../part05-kernel-networking/59-network-driver-dma-and-rings.md) |
| NAPI | Linux 网络轮询接口。驱动按预算处理一批工作，轮询次数和包数可能不同 | [第 60 章](../part05-kernel-networking/60-interrupts-softirqs-and-napi.md) |
| GRO | Generic Receive Offload，通用接收聚合。接收路径合并符合条件的段 | [第 63 章](../part05-kernel-networking/63-segmentation-and-checksum-offloads.md) |
| GSO / TSO | Generic Segmentation Offload，通用分段卸载。TCP Segmentation Offload，TCP 分段卸载。前者描述通用分段机制，后者由支持的设备执行 TCP 分段 | [第 63 章](../part05-kernel-networking/63-segmentation-and-checksum-offloads.md) |
| Qdisc | Queueing Discipline，排队规则。决定包怎样排队、调度或丢弃 | [第 73 章](../part05-kernel-networking/73-qdisc-internals.md)、[第 76 章](../part06-advanced-networking/76-queueing-shaping-and-aqm.md) |
| XDP | eXpress Data Path，快速数据路径。挂接模式影响程序所处的接收位置 | [第 109 章](../part06-advanced-networking/109-xdp-and-af-xdp.md) |
| BSP | Board Support Package，板级支持包。组织目标板启动、内核、设备树与驱动等适配内容 | [第 123 章](../part07-embedded-router/123-cross-compilation-bootloader-and-bsp.md) |
| DSA | Distributed Switch Architecture，分布式交换架构。Linux 将交换芯片的用户端口呈现为网络设备 | [第 132 章](../part07-embedded-router/132-dsa-and-bridge-vlan-integration.md) |

[附录入口](README.md) · [命令速查](command-reference.md) · [源码索引](source-index.md)
