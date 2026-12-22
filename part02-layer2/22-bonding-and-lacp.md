# 第 22 章 Bonding、LACP 与链路冗余

> 状态：V0.3 技术原理已完善。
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
| `802.3ad`（动态聚合） | LACP 先确定可参与收发的聚合成员，发送散列再从合格成员中为流量选路。对端独立选择返回方向的成员 | 两端都要配置兼容的聚合，比较系统标识、聚合键和成员状态；只看到两条链路都有载波不足以证明能同时转发 |

链路聚合组（Link Aggregation Group，LAG）向上呈现一条逻辑链路。Linux 保留 `802.3ad` 这一模式名，标准背景见 [IEEE 802.1AX-2020](https://1.ieee802.org/tsn/802-1ax-rev/)。若两根线接到两台独立交换机，必须确认对端能否作为同一个聚合系统协作，不能仅根据交换机型号相同就合组。

链路绑定把下层的多条链路呈现为一个逻辑设备，可在其上直接配 IP，也可加入网桥。假设在[第 19 章](19-vlan-aware-bridge.md)的拓扑中用 `bond0` 替代带标签的 `pb`，在桥上配置的是 `bond0` 的 VLAN 成员关系。哪些成员可发送，由 Bonding 模式和对端状态决定。上游还需允许聚合口承载所需的 VLAN。这样更换成员时，上层网桥的端口结构与 VLAN 表可以保持原样。

## 3. LACP 选成员，发送策略分流

链路聚合控制协议（Link Aggregation Control Protocol，LACP）通过控制报文（LACPDU）交换本端（Actor）与对端（Partner）的系统标识、端口、聚合键和状态。每端观察的是自己通告的 Actor 信息和从邻端学到的 Partner 信息。比较两条成员时，同侧的系统标识和聚合键要兼容，每条链路的端口标识可以不同。Actor 与 Partner 是两端维护的信息，键值无需在两端使用同一个数字。

例如本端两口都有载波，却从第二条线收到不同的 Partner 系统标识。此时先检查两口是否确实接到同一个聚合系统，再核对活动聚合器和逐口状态。同步（Synchronization）、收集（Collecting）和分发（Distributing）分别提供聚合一致性、接收和发送的证据。即使聚合状态正常，业务帧还要通过对端的 VLAN 和转发检查。

真正发送业务帧时，Linux 按 `xmit_hash_policy` 选择成员，对端独立选择回程方向。以许多连接经同一个网关出站为例，三种策略能利用的信息不同。

- `layer2` 使用 MAC 和协议类型等信息。相同的二层地址对和协议类型可能使大量连接集中到同一成员。
- `layer2+3` 还考虑 IP 地址，有机会把发往不同远端的流量分散。
- `layer3+4` 在可用时利用传输层端口，同一地址对的多条连接也有机会分开。分片可能改变可用的散列字段，需要评估乱序风险。

同一条稳定的 TCP 连接通常固定在一个成员上。两条链路的聚合可以为多条流提供总带宽，单流仍受所选成员能力约束。不同流的散列值也可能落到同一成员。若 Linux 侧发送分布均衡但接收集中，检查对端的发送散列策略和流量字段。测试时记录多条流、双向吞吐和逐成员计数，成员失效后再观察流量是否迁移。

### 为什么主备已切换，入流还可能走旧链路

设主备模式向外呈现一个保持不变的业务 MAC，两条成员接在同一二层域。旧成员失效后，Bond 可以很快改用新成员发送，此时本机的活动成员记录已经正确。上游交换机此前学到的却是“业务 MAC 在旧端口”，若未因链路断开及时清项，发往这个 MAC 的单播仍可能交给旧端口。

新成员发出的、带业务源 MAC 的帧可促使上游从新入口重新学习。若所选 MAC 策略还使业务 MAC 本身改变，邻居设备的 IP 到 MAC 映射也要更新。这是两个不同的缓存键。故障切换时分别记录本机成员、上游 FDB 及对端邻居表，就能解释发送先恢复而接收较晚的情况。链路聚合中的成员选择应另按 LACP 协商状态分析。

## 4. 冗余是否真的可用

| 观察项 | 含义 |
| --- | --- |
| `miimon 100` | 按 100 毫秒间隔检查成员链路状态。上游更远处发生故障时，本地载波可能保持正常 |
| `lacp_rate fast` | 在动态聚合模式请求对端每秒发送 LACPDU。业务恢复时间还取决于失效判断、成员切换和转发状态 |
| `min_links` | 在 `802.3ad` 模式限制宣告逻辑链路有载波所需的活动链路数 |
| `primary_reselect` | 在主备模式配置首选成员后，控制首选成员恢复时何时重新选它 |
| `/proc/net/bonding/设备名` | 查看模式、活动成员、各端口的链路和故障计数，动态聚合时还可查聚合器与对端信息 |

以 `active-backup` 为例，拔除活动成员的线缆时，MII 监测可感知链路变化，随后 Bonding 选择备用成员。常用的默认 MAC 策略下，逻辑接口继续使用原 MAC，上游需要从新入口重新学习这个地址。若改用 `fail_over_mac active`，逻辑接口的 MAC 会跟随活动成员，通信对端还需要更新邻居缓存。Bonding 可以在切换后触发无请求的 ARP 和 IPv6 邻居通告，具体发送取决于接口配置。业务可用要等到实际请求和应答都走通。

如果只是上游的远侧链路断开，本地两个成员的载波可能都正常。需要覆盖这类故障时，可评估主备模式的 ARP 监测及探测目标，或在更高层监测端到端可达性。动态聚合的 `lacp_rate` 只影响对端 LACPDU 的发送节奏，且 `min_links` 表示聚合设备自身的载波门槛。网络其他位置的环路按[第 20 章](20-spanning-tree-and-loop-prevention.md)分析。

## 5. 内核源码索引

| Linux `v6.1.194` 入口 | 核对点 |
| --- | --- |
| [`bond_main.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/bonding/bond_main.c?h=v6.1.194) | `bond_enslave()`、`bond_mii_monitor()`、`bond_change_active_slave()` 和 `bond_xmit_hash()` |
| [`bond_3ad.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/bonding/bond_3ad.c?h=v6.1.194) | `ad_rx_machine()`、`ad_agg_selection_logic()` 与 `ad_mux_machine()` 分别涉及接收、聚合器选择及成员收发状态 |
| [`bond_procfs.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/bonding/bond_procfs.c?h=v6.1.194) | `bond_info_show_master()` 和 `bond_info_show_slave()` 展示逻辑接口与成员信息 |

## 6. 基础实验

在自有或授权的隔离 Linux 虚拟机中单独运行。目标内核需有网络命名空间、Veth、`CONFIG_BONDING` 和可读的 procfs。按[第 5 章](../part01-fundamentals/05-network-lab-environment.md)记录实际版本。只用两对 Veth 模拟载波变化，不接管理网卡或网桥。

整块执行。若 `mln-ab` 已存在，创建失败便退出，只有本次创建成功才安装退出清理钩子。脚本等待看到有效的活动成员，关闭对应的 Veth 对端，再等待另一个成员接替。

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
active_member() {
    awk '/^Currently Active Slave:/ {print $4}'
}
wait_for_member() {
    previous=$1
    for attempt in 1 2 3 4 5; do
        status=$(bond_status) || return 1
        member=$(printf '%s\n' "$status" | active_member)
        case "$member" in
            m1|m2)
                if [ "$member" != "$previous" ]; then
                    printf '%s\n' "$status"
                    return 0
                fi
                ;;
        esac
        sleep 1
    done
    printf '%s\n' "$status" >&2
    return 1
}
before=$(wait_for_member '') || {
    echo '等待初始活动成员超时或读取状态失败' >&2
    exit 1
}
printf '%s\n' "$before"
active=$(printf '%s\n' "$before" | active_member)
case "$active" in
    m1) peer=p1 ;;
    m2) peer=p2 ;;
esac
ip -n mln-ab link set dev "$peer" down
after=$(wait_for_member "$active") || {
    echo '未观察到另一个成员接替，或读取状态失败' >&2
    exit 1
}
printf '%s\n' "$after"
ip -n mln-ab link set dev "$peer" up
sleep 2
bond_status
BOND
sudo ip netns list
```

**预期结果**是初始两个成员链路可用，活动成员的对端关闭后，另一成员成为活动成员。恢复链路后采样一次并记录实际选择。脚本等待的上限与采样间隔用于判定是否看到切换，测量业务中断时长还需要连续发送流量。确认 `mln-ab` 已清理，异常中断时仅在确认属于本次搭建后用 `sudo ip netns del mln-ab` 删除。

**未验证**。本例只检查主备选择逻辑，没有业务对端，不能证明端到端恢复、LACP 协商或吞吐能力。

## 7. 本章小结

先选对端支持的模式，再分别验证检测、成员选择、流量分布和实际业务。一个逻辑设备处于 `UP` 状态不足以回答这些问题。

## 8. TODO

- [ ] 在有授权的聚合对端记录双方键值、逐成员状态和双向多流分布，再测单成员失效对业务的影响。

## 9. 参考资料

- Linux `v6.1.194` [Bonding 驱动文档](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/bonding.rst?h=v6.1.194) 的模式、链路监测、发送散列策略与交换机要求。
- [IEEE 802.1AX-2020](https://1.ieee802.org/tsn/802-1ax-rev/) 项目说明定义了向上呈现为一条逻辑链路的聚合设计目标。
- iproute2 `v6.1.0` [`iplink_bond.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iplink_bond.c?h=v6.1.0) 负责解析模式与监测参数。实验工具版本另记。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](21-multicast-snooping-and-mdb.md) · [下一章](23-layer2-labs-and-troubleshooting.md)
