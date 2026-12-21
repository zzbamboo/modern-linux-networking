# 第 15 章 Ethernet 帧、MAC 地址与二层转发

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`、tcpdump 在线手册、RFC 826、894、9542。
> 实验状态：未验证。

## 1. 概述

[第 14 章](../part01-fundamentals/14-packet-path-overview.md)里，路由器转发一次 IPv4 请求，出口帧换了源、目的 MAC 地址，IP 包的生存时间（TTL）也减了 1。现在把 A、B 放在同一条逻辑链路上，中间只接一台透明网桥。它需要知道 B 的 IP 吗？第一次通信时，它又从哪里知道 B 接在哪个端口？

先看一帧能提供哪些信息，再按时间顺序读地址解析请求、应答和后续的单播帧。

## 2. 从目的地址读到帧尾

以未加标签的 Ethernet II 以太网帧为例。下表按线上顺序列出，从目的地址起算，省略前导码、帧起始定界符和帧间间隔。

| 字段 | 字节数 | 本章关注点 |
| --- | ---: | --- |
| 目的、源介质访问控制（MAC）地址 | 各 6 | 目的地址决定转发范围，源地址提供学习线索 |
| 以太类型（EtherType） | 2 | `0x0800` 为 IPv4，`0x0806` 为地址解析协议（ARP），`0x86dd` 为 IPv6 |
| 数据及必要的填充 | 通常 46～1500 | 短帧需要填充，填充字节不计入 IPv4 总长度 |
| 帧校验序列（FCS） | 4 | 用于检测传输差错，抓包常看不到这一字段 |

普通 Ethernet/IPv4 ARP 报文长 28 字节。无标签帧在线上按 `14 + 28 + 18 + 4 = 64` 字节计算，其中有 18 字节填充。虚拟以太网对（Veth）上可能只看到 42 字节，因为这里传递的是内核中的包。即使抓包长度覆盖了抓包点交付的全部字节，也可能缺少物理以太网才补上的填充或 FCS。

同一个两字节位置也可承载 IEEE 802.3 长度编码。数值不超过 1500 时可表示数据长度，从 1536（`0x0600`）起属于 EtherType 的取值范围，中间区间保留。读到 `0x8100` 时还要继续读 VLAN 标签与内层的类型或长度，见[第 18 章](18-vlan-and-qinq.md)。抓到 STP 的 BPDU 时则可遇到长度编码和逻辑链路控制（LLC）首部。

按常见十六进制写法，首字节最低位为 0 表示个体地址，为 1 表示组地址。次低位是通用/本地位。实验地址 `02:00:00:00:00:01` 的首字节为二进制 `00000010`，属于本地管理的单播地址，使用者要在同一二层域内避免冲突。`ff:ff:ff:ff:ff:ff` 是广播地址，`01:00:5e:01:02:03` 是组播地址。位定义见 [RFC 9542](https://www.rfc-editor.org/rfc/rfc9542.html)。

## 3. 一次通信如何让网桥学到两个位置

假设 A 接 `pa`、B 接 `pb`，两端同属虚拟局域网（VLAN）10，端口处于转发状态且允许学习。A 尚未解析 B 的 MAC，网桥的转发数据库（Forwarding Database，FDB）也没有两台主机的动态表项。网桥把来帧的源 MAC 和入端口记入表中，称为学习。把一帧复制给同一广播域内符合条件的出口，称为泛洪（Flooding）。

| 到达网桥的帧 | 从源地址学到什么 | 用目的地址做什么 |
| --- | --- | --- |
| A 广播询问谁拥有 B 的 IPv4 地址 | A 在 `pa` | 在 VLAN 10 允许广播的其他端口复制发送 |
| B 单播回答 A | B 在 `pb` | 已知 A 的位置，选择 `pa` |
| A 向 B 发送单播请求 | 刷新 A 的位置 | 已知 B 的位置，选择 `pb` |

第一帧的复制来自**广播目的地址**。若 A 已缓存 B 的 MAC，而网桥恰好忘了 B，A 仍会发出单播帧。此时出现**未知单播泛洪**，复制出去的帧仍以 B 为目的，地址不会变成全 1。普通网桥执行这两种转发都无需先解析 B 的 IP。

换一个条件，假设 A 未缓存 B 的 MAC，但网桥仍记得 B 在 `pb`。A 的首次请求依然用广播 MAC，网桥按广播处理，即使表中已有 B 的记录。反过来，如果只看到单播 TTL 为 8，最多能用它关联同一条桥接请求。要区分已知单播和未知单播，可查发送前的 FDB，或在同 VLAN 的另一个合格出口观察是否存在一份副本。

## 4. Linux 中的观察位置

A 用 `ip neigh` 查询下一跳 IP 对应的链路地址，交换节点用 `bridge fdb` 查询 MAC 所在的端口。两张表可以独立过期，分别见[第 26 章](../part03-layer3/26-arp-ndp-and-neighbors.md)和[第 17 章](17-bridge-fdb.md)。

在普通透明桥接中，匹配同一请求应看到相同的源、目的 MAC 和 IP TTL。接入口与带标签出口之间可以相差一个 VLAN 标签。普通组播还可能根据接收成员缩小出口范围，保留的链路本地控制地址则有各自的处理规则。分别见[第 18 章](18-vlan-and-qinq.md)、[第 21 章](21-multicast-snooping-and-mdb.md)和[第 20 章](20-spanning-tree-and-loop-prevention.md)。

## 5. 内核源码索引

Linux `v6.1.194` 的三个阅读入口分别回答帧的布局、接收分类和去向。

| 入口 | 核对点 |
| --- | --- |
| [`if_ether.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/if_ether.h?h=v6.1.194) | `struct ethhdr` 的字段顺序，`ETH_HLEN`、`ETH_ZLEN`、`ETH_FCS_LEN` 和协议编号 |
| [`eth.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ethernet/eth.c?h=v6.1.194) | `eth_type_trans()` 设置 MAC 首部位置，区分以太类型与长度编码等路径 |
| [`br_input.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_input.c?h=v6.1.194) | `br_handle_frame()` 检查源地址和链路本地目的地址，`br_handle_frame_finish()` 区分单播、广播与组播 |

## 6. 基础实验

按[二层交换与 VLAN 隔离实验](../labs/vlan-aware-bridge/README.md)步骤 1～4 搭建和抓包。步骤 4 只清除 A 的目标邻居项，使 A 再次解析 B 的 `192.0.2.2`。从 ARP 请求开始，按源、目的 MAC 标出表中三帧，再用互联网控制报文协议（ICMP）的标识符和序号核对两侧的同一条 Echo 请求。

**预期结果**是 ARP 应答定向返回，Echo 请求在两处的 TTL 都为 8，MAC 对保持一致。拓扑一旦启动就可能有背景流量，开始实验前的 FDB 可能已有动态项。若要观察邻居命中而 FDB 未命中的情况，可继续做步骤 5 中只关闭学习、保留泛洪的对照。**未验证**。观察结束按实验页停止抓包并清理。

## 7. 本章小结

网桥根据收到的源地址学习位置，依据目的地址和二层域选择出口。想解释一帧为什么出现在多个端口，先看它本来的目的地址，再看当时的 FDB。

## 8. TODO

- [ ] 保存第一次解析和邻居缓存命中时的对照记录，标明虚拟接口上实际可见的长度与标签。

## 9. 参考资料

- [RFC 826](https://www.rfc-editor.org/rfc/rfc826.html) 和 [RFC 894](https://www.rfc-editor.org/rfc/rfc894.html) 分别说明 ARP 报文格式和 IPv4 的以太网封装与填充。
- [Wireshark Ethernet](https://wiki.wireshark.org/Ethernet) 说明帧长口径与 FCS 可见性。地址位和协议资料见[统一索引](../references/rfcs.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](../part01-fundamentals/14-packet-path-overview.md) · [下一章](16-linux-bridge.md)
