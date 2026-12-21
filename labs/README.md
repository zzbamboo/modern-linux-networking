# 网络实验

每个可复现实验使用独立的稳定主题目录，包含实验说明、配置和专用脚本。使用[实验模板](../templates/lab.md)记录环境、拓扑、搭建、验证、实际结果和清理方法。

默认目标内核固定为 Linux 6.1.194。每个实验记录实际运行的内核、配置及工具版本，使用其他版本时注明与全书基线的差异。

以下实验已编写步骤，均未验证。

| 入口 | 对应内容 |
| --- | --- |
| [基础网络隔离实验](network-basics/README.md) | 第 4—9、11—13 章共用。观察双命名空间直连、TCP 连接与半关闭、Veth 状态、地址及路由变更通知 |
| [IPv4 本地交付与单跳转发实验](ipv4-forwarding/README.md) | 第 13、14 章。用三节点拓扑对照路由器本地应答与转发，比较双侧 MAC、IP 地址和 TTL |
| [二层交换与 VLAN 隔离实验](vlan-aware-bridge/README.md) | 第 15—21、23 章共用。对照接入口与干道口、FDB 与邻居表，验证 VLAN 隔离，比较未知单播泛洪、入口缺 PVID 和出口带标签的故障，可选观察 IGMP/MDB 与经典 STP |
| [IPv4 路由查找实验](routing-lookup/README.md) | 第 29—32 章共用。用两个 Dummy 接口对照本机路由、`noprefixroute` 与直连主机路由，再观察最长前缀、同前缀度量、标记选表和 `throw` 回退，可选比较两种 ECMP 散列策略 |
| [双栈转发与故障定位实验](dual-stack-routing/README.md) | 第 24—30、34、36 章。复用 IPv4 单跳拓扑，加入 IPv6，对照邻居解析、正常转发、跳数耗尽、回程缺路及 MTU 边界 |
| [软件路由器与双栈访问控制实验](linux-router/README.md) | 第 37—42、44、49—51 章。复用双栈拓扑，验证本机与转发策略、连接标记、DNS 缓存，可选对照 IPv4 伪装和软件 Flowtable |
| [内核收发跟踪与回归实验](kernel-tracing/README.md) | 第 61、62、66、74 章。复用单跳拓扑，用独立 tracefs 实例对照两侧抓包，比较本地应答、正常转发与 TTL 耗尽 |
| [分类、整形与故障注入实验](traffic-control/README.md) | 第 75、76、119、120 章。区分入口动作统计、出口令牌等待、单向延迟和随机丢弃 |
| [双端隧道与内外层路由实验](site-tunnel/README.md) | 第 78、79、97、107 章。对照 IPIP 与 WireGuard 的内外层地址，改变允许前缀验证接收源检查 |
| [透明接入对照实验](proxy-ingress/README.md) | 第 86、87、93 章。用同一 IPv4 TCP 请求比较直达、REDIRECT、TPROXY 以及透明监听停止后的拒绝路径 |
| [嵌入式路由器样机验证](router-validation/README.md) | 第 122、127、129、132、134、137、141、142 章。对照同桥与跨网转发、访客隔离、软件与硬件流表、上联恢复与持续运行 |

第 1—3 章的基础观察命令和小型抓包示例，以及[第 9 章的 Dummy 与回环对照](../part01-fundamentals/09-veth-dummy-loopback.md)、[第 10 章的 TUN/TAP 生命周期](../part01-fundamentals/10-tun-tap.md)和[第 11 章的 epoll 就绪实验](../part01-fundamentals/11-socket-programming-and-event-driven-io.md)保留在对应章节，均未实际运行。

第二篇的[第 18 章](../part02-layer2/18-vlan-and-qinq.md)在共用实验中补充双层 VLAN 接口检查。[第 22 章](../part02-layer2/22-bonding-and-lacp.md)单独用两对 Veth 观察 Bonding 主备选择。两项均未验证。

第三篇的[第 33 章](../part03-layer3/33-vrf.md)在临时命名空间中对比两个 VRF 的重叠前缀。[第 34 章](../part03-layer3/34-ipv6-ra-slaac-and-address-selection.md)在双栈实验中改变 IPv6 地址的首选寿命。[第 35 章](../part03-layer3/35-ip-multicast-routing.md)在二层实验的加组步骤中补查组播路由缓存。三项均未验证。

第四篇的[第 45 章](../part04-linux-router/45-ppp-and-pppoe.md)用双栈拓扑模拟 1492 字节的出口限制，[第 46 章](../part04-linux-router/46-multi-wan-and-failover.md)复用路由查找实验。第 47、48 章提供已搭建 FRR 环境的只读观察步骤。这些网络操作均未验证。第 43、49 章的离线计算只检查地址边界和换算。

第五篇的[第 52 章](../part05-kernel-networking/52-kernel-source-reading.md)在独立目录构建内核目标。[第 54 章](../part05-kernel-networking/54-network-initialization-and-netns.md)和[第 70 章](../part05-kernel-networking/70-udp-and-multicast-internals.md)复用直连拓扑观察回环别名、UDP 组播回送。[第 63 章](../part05-kernel-networking/63-segmentation-and-checksum-offloads.md)比较两端的 TCP 序号范围，[第 73 章](../part05-kernel-networking/73-qdisc-internals.md)在单跳拓扑临时挂接 FIFO 队列。以上 Linux 操作均未验证。

第六篇的三组实验分别从全新的 IPv4 单跳拓扑开始，使用相同的节点名。先清理上一组再开始下一组。其余章内观察以相应的隔离软件或硬件环境为前提。[第 106 章](../part06-advanced-networking/106-cross-site-routing-addressing-and-dns.md)和[第 107 章](../part06-advanced-networking/107-remote-networking-labs-and-troubleshooting.md)已执行离线算例，未实测跨站点业务或直连率。

第七篇的样机实验需要物理端口和独立管理通道，未在设备上执行。[第 121 章](../part07-embedded-router/121-embedded-router-architecture-and-platforms.md)的包率、[第 139 章](../part07-embedded-router/139-firmware-partitions-and-reliable-upgrades.md)的分区容量和[第 142 章](../part07-embedded-router/142-embedded-router-integration-and-validation.md)的统计边界算例已在本地执行。计算结果不代表产品实测值。

实验只在自有或授权的隔离 Linux 环境运行，文档维护脚本不会执行这些实验。
