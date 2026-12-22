# 第 18 章 VLAN、802.1Q 与 QinQ

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：IEEE 802.1Q-2022 与 802.1ad 项目说明、RFC 7133、iproute2 `v6.1.0`。
> 实验状态：未验证。

## 1. 概述

A 发出一帧无标签的以太网数据，B 却从 `b0.10` 收到。中间的网桥如何在一条线缆上同时运送两组互相隔离的流量？

虚拟局域网（VLAN）在共享的交换设施上划分二层广播域。一个 VLAN 可以跨越多台网桥，一条桥间链路也可以承载多个 VLAN。标签让接收端能在这条链路上区分它们。IP 前缀用于三层寻址，同一前缀中的主机仍可能被划入不同的 VLAN。

## 2. 一个标签占哪四个字节

IEEE 802.1Q 标签插在源 MAC 与原有类型/长度字段之间。下图用十六进制示意 IPv4 帧，假设优先级和丢弃资格位都为零，省略数据和帧尾。

```text
无标签    目的 MAC | 源 MAC |                         0800
单标签    目的 MAC | 源 MAC |             8100 000a | 0800
双标签    目的 MAC | 源 MAC | 88a8 0064 | 8100 000a | 0800
```

| 标签字段 | 位数 | 如何解读 |
| --- | ---: | --- |
| 标签协议标识符（TPID） | 16 | 告诉接收者后面要先读标签控制信息。常见客户标签用 `0x8100`，服务标签用 `0x88a8`；再往后才是下一层标签或所承载协议的类型 |
| 优先级码点（PCP） | 3 | 表达优先级，实际排队取决于设备策略 |
| 丢弃资格指示（DEI） | 1 | 可供拥塞时的丢弃决策使用 |
| VLAN 标识符（VID） | 12 | 普通 VLAN 使用 1～4094，0 用于优先级标签，4095 保留 |

后三项组成 16 位标签控制信息（TCI）。读 VID 时对 TCI 取 `0x0fff` 掩码。例如 `0xa00a` 表示 PCP 为 5、DEI 为 0、VID 为 10。带优先级的 VID 0 帧仍需要入口分类，具体见[第 19 章](19-vlan-aware-bridge.md)。

逐字段读取图中的双标签帧时，偏移 12 的 `88a8` 表示接下来两字节是外层 TCI，`0064` 给出 VID 100。偏移 16 的 `8100` 再引出一个 TCI，`000a` 给出 VID 10。真正指示 IPv4 的 `0800` 在偏移 20，IPv4 首部从偏移 22 开始。这里的偏移以目的 MAC 的第一个字节作为 0。每少一层标签，IPv4 首部就提前 4 字节。

## 3. QinQ 为什么要分内外层

双层 VLAN 封装常称 QinQ。以 IEEE 802.1ad 提供商桥接为例，客户保留内层客户标签（C-Tag），服务商边缘再加一层服务标签（S-Tag）。上图最下一行从外到内依次是服务 VLAN 100 和客户 VLAN 10。

甲、乙都使用客户 VLAN 10，服务商可以在两个接入点把它们分别放入服务 VLAN 100 和 200。中间按外层区分业务，出服务域时移除对应外层标签。内层编号能否复用取决于边缘映射和转发策略。仅看到两层标签，还要核对每层协议和哪一端负责移除。

考虑甲的客户标签仍是 VID 10，但出口误配置为只承载服务 VID 200。服务域按外层 100 选择出口，缺少 100 的成员资格便会中断。把客户 VID 同时改为 200 也不会改变这个判断。反之，服务 VID 100 能贯通时，最终能否交付给甲的 VLAN 10 接口，还要在去掉外层后核对内层的协议和 VID。

每加一层，承载相同长度数据所需的帧空间多 4 字节。例如承载 1500 字节 IP 包时，从目的 MAC 到 FCS 共需 1518、1522 或 1526 字节。检查沿途接口与硬件能承载的帧长，不能仅从标签数推定上层最大传输单元（MTU）必然减少多少。

### 复用客户 VLAN 时，在哪一层区分两个客户

设客户甲和乙都使用 C-VID 10，且各有一台 MAC 相同的虚拟机。若在入口只剥除客户标签，把两份帧交给同一座仅按 MAC 学习的桥，学习记录会相互覆盖。即使外层链路足够快，回包也可能去往最后出现该 MAC 的端口。问题发生在交换上下文选择时，已经无法靠出口补回标签来消除歧义。

一种 QinQ 业务设计给两位客户分别分配 S-VID 100、200。运营方按服务域转发并保持内层客户帧，出口先用外层服务标识找到正确的客户接入，再移除服务标签。这样内层的 10 和客户 MAC 都可重用。设备究竟按哪层 VID 学习、在哪里压入或弹出标签，需要按端口角色确认；在线上看见两个标签只能验证封装，不能单独证明隔离正确。

## 4. Linux 中的两个配置对象

- **VLAN 网络设备**。`ip link add link b0 name b0.10 type vlan id 10` 在下层 `b0` 上建立一个主机可以配地址的接口。`b0.10` 是约定名称，实际匹配由下层设备、标签协议和 VID 决定。
- **网桥端口的 VLAN 表**。`bridge vlan` 配置某端口可以收发哪些 VLAN，以及出端口是否去标签。让交换节点转发 VLAN 10 并不要求给它创建一个拥有 IP 地址的 `br0.10`。

对于上图的收包方向，可在 `b0` 上建立协议为 `802.1ad`、VID 为 100 的 `s100`，再于其上建立协议为 `802.1Q`、VID 为 10 的 `c10`。外层先匹配到 `s100`，内层再匹配到 `c10`。若把 `c10` 直接建在 `b0` 上，`802.1Q/10` 无法匹配该双标签帧的外层 `802.1ad/100`。发送顺序相反，从 `c10` 到 `s100` 再到底层。

收包时标签可能已从帧字节移到内核的包元数据，发包时也可能推迟到下层设备才插入。VLAN 接口默认开启 `reorder_hdr`，交给其上层时通常看不到它已消费的那一层。下层设备的抓包还可能显示从包套接字元数据恢复的标签。先用 `ip -d link` 核对协议、VID 和下层关系，再比较收发两端，必要时查 VLAN 卸载能力。

## 5. 内核源码索引

| Linux `v6.1.194` 入口 | 核对点 |
| --- | --- |
| [`if_vlan.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/if_vlan.h?h=v6.1.194)、[`if_ether.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/if_ether.h?h=v6.1.194) | `VLAN_HLEN`、TCI 各掩码以及 `ETH_P_8021Q`、`ETH_P_8021AD` |
| [`vlan_netlink.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/8021q/vlan_netlink.c?h=v6.1.194) | VLAN ID 校验，`vlan_newlink()` 中下层设备与 MTU 限制 |
| [`vlan_core.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/8021q/vlan_core.c?h=v6.1.194)、[`vlan_dev.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/8021q/vlan_dev.c?h=v6.1.194) | `vlan_do_receive()` 查找接收设备，`vlan_dev_hard_start_xmit()` 准备发送标签 |
| [`af_packet.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/packet/af_packet.c?h=v6.1.194) | 包套接字可携带 TCI 和 TPID 元数据，具体抓包显示还取决于采集工具与位置 |

## 6. 基础实验

先完成[共用实验](../labs/vlan-aware-bridge/README.md)的正常通信。比较 `pa`、`pb` 和 `b0.10` 的同一请求。还可在本次新建的 B 中只创建一对叠加接口，检查下层关系，不配置地址或改变网桥。

```sh
sudo ip -n mln-l2b link add link b0 name s100 type vlan protocol 802.1ad id 100
sudo ip -n mln-l2b link add link s100 name c10 type vlan protocol 802.1Q id 10
sudo ip -n mln-l2b -d link show dev s100
sudo ip -n mln-l2b -d link show dev c10
```

**预期结果**是 `c10` 的下层为 `s100`，`s100` 的下层为 `b0`。从上向下发送时，先处理内层 10，后处理外层 100。这里仅检查设备关系，交换节点未配置服务 VLAN 100，不能据此确认双标签已端到端通过。**未验证**。仅删除本次成功创建的接口，先 `c10` 后 `s100`，或随实验命名空间一并清理。

## 7. 本章小结

读标签从外到内，读发送设备从上到下。链路承载、主机终结和网桥转发分别检查，才能解释为什么某个抓包点没有显示标签。

## 8. TODO

- [ ] 在双端均支持服务标签的隔离链路上抓取两层 TPID 和 VID，记录完整帧长与卸载设置。

## 9. 参考资料

- [IEEE 802.1ad 项目说明](https://www.ieee802.org/1/pages/802.1ad.html)与 [RFC 7133](https://www.rfc-editor.org/rfc/rfc7133.html) 中的客户、服务标签及双标签帧图。
- iproute2 `v6.1.0` [ip-link(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0) 的 VLAN 参数与 `reorder_hdr` 说明。桥接范围见 [IEEE 802.1Q-2022](https://1.ieee802.org/maintenance/p802-1q-rev/)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](17-bridge-fdb.md) · [下一章](19-vlan-aware-bridge.md)
