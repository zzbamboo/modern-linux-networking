# 第 22 章 Bonding、LACP 与链路冗余

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：IEEE 802.1AX-2020 项目说明，Linux `v6.1.194` 随附 Bonding 文档，iproute2 `v6.1.0`。
> 实验状态：未验证。

## 1. 概述

两条网线接到上游，希望断一条后仍能通信，或者让多条连接分担带宽。这是两个不同的目标。Linux 链路绑定驱动（Bonding）把多个成员接口组合成一个逻辑网络设备，工作模式决定哪些成员可以发送、如何选路，以及对端需要怎样配合。

## 2. 先选模式，再接线

| Linux 模式 | 发送方式 | 对端条件与限制 |
| --- | --- | --- |
| `active-backup`（主备） | 一个活动成员承担普通发送，失效后选择可用备用成员 | 通常不要求配置聚合组，两条路径都要能到达预期的二层网络 |
| `balance-xor`（静态散列） | 按发送散列策略选成员 | 常规交换机互联需匹配的静态聚合配置，不进行 LACP 协商 |
| `802.3ad`（动态聚合） | 在活动聚合器的可用成员中按策略分流 | 对端需支持并配置动态聚合，同组成员要有兼容的速率、双工和聚合参数 |

链路聚合组（Link Aggregation Group，LAG）向上呈现一条逻辑链路。Linux 保留 `802.3ad` 这一模式名，标准背景见 [IEEE 802.1AX-2020](https://1.ieee802.org/tsn/802-1ax-rev/)。若两根线接到两台独立交换机，必须确认对端能否作为同一个聚合系统协作，不能仅根据交换机型号相同就合组。

## 3. LACP 选成员，发送策略分流

链路聚合控制协议（Link Aggregation Control Protocol，LACP）通过控制报文（LACPDU）交换本端（Actor）与对端（Partner）的系统标识、端口、聚合键和状态。两端据此判断哪些链路可以同组使用。排查时核对成员是否进入相应聚合器，是否同步，以及是否允许接收（Collecting）和发送（Distributing）数据。链路有载波只能证明其中一部分条件成立。

真正发送业务帧时，Linux 按 `xmit_hash_policy` 选择成员，对端独立选择回程方向。以许多连接经同一个网关出站为例，三种策略能利用的信息不同。

- `layer2` 使用 MAC 和协议类型等信息。相同的二层地址对和协议类型可能使大量连接集中到同一成员。
- `layer2+3` 还考虑 IP 地址，有机会把发往不同远端的流量分散。
- `layer3+4` 在可用时利用传输层端口，同一地址对的多条连接也有机会分开。分片可能改变可用的散列字段，需要评估乱序风险。

同一条稳定的 TCP 连接通常固定在一个成员上。要评价聚合带宽，应同时检查多条流、两个方向和逐成员计数。

## 4. 冗余是否真的可用

| 观察项 | 含义 |
| --- | --- |
| `miimon 100` | 按 100 毫秒间隔检查成员链路状态。上游更远处发生故障时，本地载波可能保持正常 |
| `lacp_rate fast` | 在动态聚合模式请求对端每秒发送 LACPDU。业务恢复时间还取决于失效判断、成员切换和转发状态 |
| `min_links` | 在 `802.3ad` 模式限制宣告逻辑链路有载波所需的活动链路数 |
| `/proc/net/bonding/设备名` | 查看模式、活动成员、各端口的链路和故障计数，动态聚合时还可查聚合器与对端信息 |

典型的桥接拓扑把两个物理口加入 `bond0`，再将 `bond0` 作为一个逻辑端口加入 `br0`。主备切换后，上游可能需要从新入口重新学习原 MAC，见[第 17 章](17-bridge-fdb.md)。聚合只处理这组并行链路，网络其他位置的环路仍须按[第 20 章](20-spanning-tree-and-loop-prevention.md)分析。

## 5. 内核源码索引

| Linux `v6.1.194` 入口 | 核对点 |
| --- | --- |
| [`bond_main.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/bonding/bond_main.c?h=v6.1.194) | `bond_enslave()`、`bond_mii_monitor()`、`bond_change_active_slave()` 和 `bond_xmit_hash()` |
| [`bond_3ad.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/bonding/bond_3ad.c?h=v6.1.194) | `ad_rx_machine()`、`ad_agg_selection_logic()` 与 `ad_mux_machine()` 分别涉及接收、聚合器选择及成员收发状态 |
| [`bond_procfs.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/bonding/bond_procfs.c?h=v6.1.194) | `bond_info_show_master()` 和 `bond_info_show_slave()` 展示逻辑接口与成员信息 |

## 6. 基础实验

在自有或授权的隔离 Linux 虚拟机中单独运行。目标内核需有网络命名空间、Veth、`CONFIG_BONDING` 和可读的 procfs。按[第 5 章](../part01-fundamentals/05-network-lab-environment.md)记录实际版本。只用两对 Veth 模拟载波变化，不接管理网卡或网桥。

整块执行。若 `mln-ab` 已存在，创建失败便退出，不会安装删除钩子。成功后由退出钩子清理，仅在读取到明确的活动成员时才关闭对应的 Veth 对端。

```sh
sudo sh -eu <<'BOND'
ip netns add mln-ab
trap 'ip netns del mln-ab' EXIT
ip -n mln-ab link add name ab0 type bond mode active-backup miimon 100
for n in 1 2; do
    ip -n mln-ab link add name "m$n" type veth peer name "p$n"
    ip -n mln-ab link set dev "m$n" master ab0
    ip -n mln-ab link set dev "p$n" up
done
ip -n mln-ab link set dev ab0 up
bond_status() {
    ip netns exec mln-ab cat /proc/net/bonding/ab0
}
sleep 2
before=$(bond_status)
printf '%s\n' "$before"
active=$(printf '%s\n' "$before" | awk '/^Currently Active Slave:/ {print $4}')
case "$active" in
    m1) peer=p1 ;;
    m2) peer=p2 ;;
    *) echo '未选出活动成员，停止测试' >&2; exit 1 ;;
esac
ip -n mln-ab link set dev "$peer" down
sleep 2
bond_status
ip -n mln-ab link set dev "$peer" up
sleep 2
bond_status
BOND
sudo ip netns list
```

**预期结果**是初始两个成员链路可用，活动成员的对端关闭后，另一成员成为活动成员。恢复链路后记录实际选择，不预设立即切回。等待时间只是采样间隔。确认 `mln-ab` 已清理，异常中断时仅在确认属于本次搭建后用 `sudo ip netns del mln-ab` 删除。

**未验证**。本例只检查主备选择逻辑，没有业务对端，不能证明端到端恢复、LACP 协商或吞吐能力。

## 7. 本章小结

先选对端支持的模式，再分别验证检测、成员选择、流量分布和实际业务。一个逻辑设备处于 `UP` 状态不足以回答这些问题。

## 8. TODO

- [ ] 在有授权的聚合对端记录双方键值、逐成员状态和双向多流分布，再测单成员失效对业务的影响。

## 9. 参考资料

- Linux `v6.1.194` [Bonding 驱动文档](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/bonding.rst?h=v6.1.194) 的模式、链路监测、发送散列策略与交换机要求。
- iproute2 `v6.1.0` [`iplink_bond.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iplink_bond.c?h=v6.1.0) 负责解析模式与监测参数。实验工具版本另记。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](21-multicast-snooping-and-mdb.md) · [下一章](23-layer2-labs-and-troubleshooting.md)
