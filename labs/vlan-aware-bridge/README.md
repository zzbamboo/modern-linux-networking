# 二层交换与 VLAN 隔离实验

> 状态：步骤已编写，未验证。
> 对应章节：[第 15 章](../../part02-layer2/15-ethernet-and-layer2-forwarding.md)至[第 21 章](../../part02-layer2/21-multicast-snooping-and-mdb.md)、[第 23 章](../../part02-layer2/23-layer2-labs-and-troubleshooting.md)。[第 22 章](../../part02-layer2/22-bonding-and-lacp.md)另有独立的主备切换实验。

## 目标

用一个软件网桥、两个无标签接入口和一个带标签干道口，观察同一请求在端口之间的变化。先证明两个 VLAN 分别能通信，再检验广播边界。最后制造两种都表现为 `ping` 失败的故障，用 ARP 往返区分它们。

## 环境与前置条件

| 项目 | 要求与记录 |
| --- | --- |
| 环境 | 使用自有或授权的隔离 Linux 虚拟机，保留控制台。发行版、架构、实际内核和日期待记录 |
| 内核 | 目标 Linux 6.1.194。需网络命名空间、Veth、IPv4、包套接字、`CONFIG_BRIDGE`、`CONFIG_VLAN_8021Q` 和 `CONFIG_BRIDGE_VLAN_FILTERING`。组播步骤另需 IPv4 组播和 `CONFIG_BRIDGE_IGMP_SNOOPING` |
| 工具 | POSIX Shell、iproute2 的 `ip` 和 `bridge`、iputils 的 `ping`、tcpdump。组播步骤另需 Python 3。按[第 5 章](../../part01-fundamentals/05-network-lab-environment.md)记录版本，补记 `bridge -V` |
| 权限 | 虚拟机内使用 `sudo` 管理命名空间、配置设备和抓包。各终端使用同一台虚拟机 |
| 验证状态 | 未验证，未记录实测输出 |

## 拓扑与资源归属

```text
A (mln-l2a) a0 ------- pa ┐
                          │  br0 (mln-sw)
B (mln-l2b) b0 ------- pb ├  VLAN 10: pa, pb
                          │  VLAN 20: pc, pb
C (mln-l2c) c0 ------- pc ┘
```

三条连接均为 Veth。所有端点直接创建在实验空间内。交换节点只做二层转发，不配业务 IP。B 的两个 VLAN 接口各有一个直连网段，不开启 IP 转发，不设默认路由，不接入管理网络。地址取自 [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html)。

| 节点 | 端点 MAC | IPv4 地址 | 交换侧 |
| --- | --- | --- | --- |
| A | `02:00:00:00:00:01` | `a0` 上 `192.0.2.1/24` | `pa`，PVID 10，出口无标签 |
| B | `02:00:00:00:00:02` | `b0.10` 上 `192.0.2.2/24`，`b0.20` 上 `198.51.100.2/24` | `pb`，10 和 20 均带标签，无 PVID |
| C | `02:00:00:00:00:03` | `c0` 上 `198.51.100.3/24`，另加 `192.0.2.3/24` | `pc`，PVID 20，出口无标签 |

C 的第二个地址仅用于隔离对照。A 会把 `192.0.2.3` 视为直连目标并发 ARP，避免因 A 没有路由而误判隔离成功。用 C 到 B 的另一网段通信证明 C 的链路可用。

## 搭建与操作

### 1. 创建四个命名空间

在管理终端整块执行。`ip netns add` 拒绝重名，出错后退出钩子只删除本次成功创建的空间。成功后保留拓扑，重复执行不会重置已有实验。搭建失败时停止，不对原有同名空间执行后续命令。

```sh
sudo sh -eu <<'SETUP'
created=""
cleanup_incomplete_setup() {
    for ns in $created; do
        ip netns del "$ns" || echo "请核对残留空间 $ns" >&2
    done
}
trap cleanup_incomplete_setup EXIT
for ns in mln-sw mln-l2a mln-l2b mln-l2c; do
    ip netns add "$ns"
    created="$ns $created"
    ip -n "$ns" link set dev lo up
done

ip -n mln-sw link add name br0 type bridge vlan_filtering 1 vlan_default_pvid 0
ip link add name a0 netns mln-l2a type veth peer name pa netns mln-sw
ip link add name b0 netns mln-l2b type veth peer name pb netns mln-sw
ip link add name c0 netns mln-l2c type veth peer name pc netns mln-sw
for port in pa pb pc; do
    ip -n mln-sw link set dev "$port" master br0
done
bridge -n mln-sw vlan add dev pa vid 10 pvid untagged
bridge -n mln-sw vlan add dev pb vid 10
bridge -n mln-sw vlan add dev pb vid 20
bridge -n mln-sw vlan add dev pc vid 20 pvid untagged
for dev in br0 pa pb pc; do
    ip -n mln-sw link set dev "$dev" up
done

ip -n mln-l2a link set dev a0 address 02:00:00:00:00:01
ip -n mln-l2b link set dev b0 address 02:00:00:00:00:02
ip -n mln-l2c link set dev c0 address 02:00:00:00:00:03
ip -n mln-l2a link set dev a0 up
ip -n mln-l2b link set dev b0 up
ip -n mln-l2c link set dev c0 up
for vid in 10 20; do
    ip -n mln-l2b link add link b0 name "b0.$vid" type vlan id "$vid"
    ip -n mln-l2b link set dev "b0.$vid" up
done
ip -n mln-l2a address add 192.0.2.1/24 dev a0
ip -n mln-l2b address add 192.0.2.2/24 dev b0.10
ip -n mln-l2b address add 198.51.100.2/24 dev b0.20
ip -n mln-l2c address add 198.51.100.3/24 dev c0
ip -n mln-l2c address add 192.0.2.3/24 dev c0
trap - EXIT
SETUP
```

### 2. 保存通流前的状态

```sh
sudo ip -n mln-sw -d link show dev br0
sudo ip -n mln-sw -s link show master br0
sudo bridge -n mln-sw -d link show
sudo bridge -n mln-sw vlan show
sudo bridge -n mln-sw -s fdb show br br0
sudo ip -n mln-l2a -br link show
sudo ip -n mln-l2b -d link show type vlan
sudo ip -n mln-l2c -4 address show dev c0
sudo ip -n mln-l2a -4 route get 192.0.2.3
```

**预期结果**是 `br0` 开启过滤，端口表与上表一致，三个桥端口在链路就绪后可转发。B 的两个 VLAN 接口使用同一个下层设备和 MAC。A 到 C 的查询应选择 `a0`，没有网关。动态项可能已因 IPv6 等背景流量出现，不能预设整张 FDB 为空。

### 3. 准备抓包

在三个观察终端各执行一条，等监听就绪后再发流量。初次不按 `arp` 或 `icmp` 过滤，避免带标签帧的协议偏移影响匹配。`-p` 避免主动开启混杂模式，`-e` 显示链路头。需要比较主机视角时，可另在 B 执行 `sudo ip netns exec mln-l2b tcpdump -p -i b0.10 -nne -vv`。

```sh
sudo ip netns exec mln-sw tcpdump -p -i pa -nne -vv -s 0
```

```sh
sudo ip netns exec mln-sw tcpdump -p -i pb -nne -vv -s 0
```

```sh
sudo ip netns exec mln-sw tcpdump -p -i pc -nne -vv -s 0
```

## 验证与预期结果

### 4. 先验证两条路径，再验证隔离

在管理终端逐条执行。对 A 的两次测试都只清除对应目标的动态邻居缓存，以便复测时也能观察 ARP。最后一次 `ping` 预期失败，测试命令不要放入遇错退出的搭建块。

```sh
sudo ip -n mln-l2a -4 neigh flush to 192.0.2.2 dev a0
sudo ip netns exec mln-l2a ping -4 -n -t 8 -c 2 -W 1 192.0.2.2
sudo ip -n mln-l2a -4 neigh show dev a0
sudo bridge -n mln-sw -s fdb show br br0 vlan 10
sudo ip netns exec mln-l2c ping -4 -n -t 8 -c 2 -W 1 198.51.100.2
sudo bridge -n mln-sw -s fdb show br br0 vlan 20
sudo ip -n mln-sw -s link show master br0
sudo ip -n mln-l2a -4 neigh flush to 192.0.2.3 dev a0
sudo ip netns exec mln-l2a ping -4 -n -c 2 -W 1 192.0.2.3
sudo ip -n mln-l2a -4 neigh show dev a0
```

| 测试 | 预期可见的帧与表项 | 判断依据 |
| --- | --- | --- |
| A → B 的 `192.0.2.2` | `pa` 无标签，`pb` 承载 VID 10。FDB 在 10 下记录 A → `pa`、B → `pb` | 同一 Echo 请求的 MAC、标识符、序号与 TTL 8 一致，应答方向相反 |
| C → B 的 `198.51.100.2` | `pc` 无标签，`pb` 承载 VID 20。FDB 在 20 下记录 C → `pc`、B → `pb` | 两组正向测试都应有应答。相同的 B 地址在两张 VID 筛选结果中都能找到 |
| A → C 的 `192.0.2.3` | A 的 ARP 请求在 `pa` 和 VLAN 10 的 `pb` 可见，不应出现在 `pc` | A 无法解析该目标，邻居可能在探测中或已失败。按 ARP 目标地址和源 MAC 对照，不能只看超时 |

若标签显示与预期不同，先检查抓包位置和卸载，参见[第 18 章](../../part02-layer2/18-vlan-and-qinq.md)。正向测试失败时先排查正常路径，再进入下面的故障对照。

### 5. 故障一，ARP 能往返，单播却失败

先让 A 再访问一次 B，确认 VID 10 下有 B 的动态项。关闭 `pb` 学习，定点删除该项，暂时保留泛洪。其余 VLAN 不清表。逐条执行，若删除失败先查表，不继续假定已经删掉。

```sh
sudo ip netns exec mln-l2a ping -4 -n -c 1 -W 1 192.0.2.2
sudo bridge -n mln-sw -s fdb show br br0 vlan 10
sudo bridge -n mln-sw link set dev pb learning off
sudo bridge -n mln-sw fdb del 02:00:00:00:00:02 dev pb master vlan 10
sudo ip netns exec mln-l2a ping -4 -n -c 2 -W 1 192.0.2.2
sudo bridge -n mln-sw -s fdb show br br0 vlan 10
```

**预期结果**是仍能通信。B 回包不再触发 `pb` 的普通源地址学习，但 A 到 B 的未知单播仍可向 `pb` 泛洪。现在仅关闭这个出口的未知单播泛洪，清除 A 到 B 的邻居项，强制重新解析。

```sh
sudo bridge -n mln-sw link set dev pb flood off
sudo bridge -n mln-sw -d link show dev pb
sudo ip -n mln-l2a -4 neigh flush to 192.0.2.2 dev a0
sudo ip netns exec mln-l2a ping -4 -n -c 2 -W 1 192.0.2.2
sudo ip -n mln-l2a -4 neigh show dev a0
sudo bridge -n mln-sw -s fdb show br br0 vlan 10
```

**预期结果**是 ARP 广播仍从 `pb` 发出，应答可按 A 的已知位置返回，A 得到 B 的 MAC。Echo 请求到达 `pa`，因没有 B 的转发项且 `pb` 禁止未知单播泛洪而无法到达 B。恢复两个开关再复测，确认 B 回包后表项重新出现。

```sh
sudo bridge -n mln-sw link set dev pb learning on flood on
sudo ip netns exec mln-l2a ping -4 -n -c 2 -W 1 192.0.2.2
sudo bridge -n mln-sw -s fdb show br br0 vlan 10
```

### 6. 故障二，ARP 请求进不了 VLAN

在基线软件网桥上，对已有成员再次执行 `vlan add` 可以更新标志。保留 `pa` 的 VID 10 和 `untagged`，省略 `pvid`。先查表确认标志已改变，再发起测试。

```sh
sudo bridge -n mln-sw vlan add dev pa vid 10 untagged
sudo bridge -n mln-sw vlan show dev pa
sudo ip -n mln-l2a -4 neigh flush to 192.0.2.2 dev a0
sudo ip netns exec mln-l2a ping -4 -n -c 2 -W 1 192.0.2.2
sudo ip -n mln-l2a -4 neigh show dev a0
```

**预期结果**是 `pa` 仍能抓到无标签 ARP 请求，`pb` 看不到对应请求，A 无法获得应答。旧的 FDB 记录即使还在，也不能替代入口分类。按下列步骤恢复 PVID 并再次强制解析。

```sh
sudo bridge -n mln-sw vlan add dev pa vid 10 pvid untagged
sudo bridge -n mln-sw vlan show dev pa
sudo ip -n mln-l2a -4 neigh flush to 192.0.2.2 dev a0
sudo ip netns exec mln-l2a ping -4 -n -c 2 -W 1 192.0.2.2
```

复测应收到应答。若中途出错，先恢复各步骤更改的标志，或者直接清理本次实验并重新搭建。

恢复后可选做一次出口封装对照。保留 PVID 10 并移除 `untagged`，继续在 `pa` 和 `pb` 抓包，使用同一个目标重新解析。

```sh
sudo bridge -n mln-sw vlan add dev pa vid 10 pvid
sudo bridge -n mln-sw vlan show dev pa
sudo ip -n mln-l2a -4 neigh flush to 192.0.2.2 dev a0
sudo ip netns exec mln-l2a ping -4 -n -c 2 -W 1 192.0.2.2
sudo ip -n mln-l2a -4 neigh show dev a0
```

**预期结果**是 `pb` 可见 ARP 请求和应答。应答在 `pa` 出口带 VID 10，A 的 `a0` 未建立匹配的 VLAN 接口，因此本轮仍无法解析 B。按本节上一组恢复命令重新设置 `pvid untagged` 并重测，再进入下一步。

### 7. 可选，观察 IGMP 报告与 MDB

保留 `pa` 抓包。在管理终端检查 `br0` 的 `mcast_snooping` 是否开启并保存加入前的 MDB。此步骤不启用桥上查询器。

```sh
sudo ip -n mln-sw -d link show dev br0
sudo bridge -n mln-sw -d -s mdb show dev br0
```

在另一终端运行以下程序。`ip_mreq` 的两个 IPv4 字段依次指定组地址和本地接口地址。程序持有 Socket 60 秒，也可按 Ctrl+C 提前结束。

```sh
sudo ip netns exec mln-l2a python3 - <<'PY'
import socket
import time

request = socket.inet_aton("239.1.2.3") + socket.inet_aton("192.0.2.1")
with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, request)
    time.sleep(60)
PY
```

在程序运行期间和退出后各执行一次。

```sh
sudo ip -n mln-l2a maddr show dev a0
sudo bridge -n mln-sw -d -s mdb show dev br0
```

**预期结果**是加入后 `a0` 出现 IP 组成员，`pa` 可见包含该组记录的报告，MDB 中可查到组 `239.1.2.3`、端口 `pa` 和 VID 10。报告的 IP 目的地址可能与报告内的组地址不同。退出后比较主机与网桥状态，允许两者删除时间不同。这里不验证组播数据剪枝。

### 8. 可选，观察经典 STP 端口过渡

等前一项结束，确认本拓扑没有任何额外连接。先关闭 `pc`，在这个非初始网络命名空间的桥上启用 STP，再重新启用 `pc`。观察终端可以先运行 `sudo bridge -n mln-sw -t monitor link`。

```sh
sudo ip -n mln-sw link set dev pc down
sudo ip -n mln-sw link set dev br0 type bridge stp_state 1
sudo ip -n mln-sw link set dev pc up
sudo ip -n mln-sw -d link show dev br0
sudo bridge -n mln-sw link show dev pc
```

**预期结果**是在默认非零转发延迟下，`pc` 经监听、学习后进入转发。重复最后一条命令，配合通知检查状态。进入转发后复测，并恢复这个无环实验网桥的初始设置。

```sh
sudo ip netns exec mln-l2c ping -4 -n -c 2 -W 1 198.51.100.2
sudo ip -n mln-sw link set dev br0 type bridge stp_state 0
```

## 实际结果

未验证。运行后记录工具版本、拓扑状态、每轮请求的标识符和序号、各观察点是否看到目标帧、邻居与 FDB/MDB 变化、故障恢复及清理结果。排查顺序见[第 23 章](../../part02-layer2/23-layer2-labs-and-troubleshooting.md)。

## 清理

先停止本次抓包、监控和订阅程序。仅在搭建成功且确认四个空间均属于本次实验后执行。若有残留进程，先核实身份并在原终端结束，再重复检查。

```sh
sudo sh -eu <<'CLEANUP'
for ns in mln-l2a mln-l2b mln-l2c mln-sw; do
    pids=$(ip netns pids "$ns")
    if [ -n "$pids" ]; then
        echo "$ns 中仍有进程 $pids" >&2
        exit 1
    fi
done
for ns in mln-l2a mln-l2b mln-l2c mln-sw; do
    ip netns del "$ns"
done
ip netns list
CLEANUP
```

确认列表中不再有这四个名称。本实验的 Veth、VLAN 接口和网桥随所属空间释放。若搭建时异常中断，只检查并删除本次实际创建的空间。

## 参考资料

- iproute2 `v6.1.0` [ip-netns(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-netns.8.in?h=v6.1.0)、[ip-link(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0)、[bridge(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/bridge.8?h=v6.1.0)、[ip-neighbour(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-neighbour.8?h=v6.1.0)。
- Linux `v6.1.194` [`br_vlan.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_vlan.c?h=v6.1.194) 的 `nbp_vlan_add()` 和 `__vlan_flags_update()`，以及 [`br_fdb.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_fdb.c?h=v6.1.194) 的按端口、地址和 VID 删除路径。
- [IP_ADD_MEMBERSHIP(2const)](https://man7.org/linux/man-pages/man2/IP_ADD_MEMBERSHIP.2const.html)、[Python Socket](https://docs.python.org/3.9/library/socket.html)、[tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html) 和 [ping(8)](https://man7.org/linux/man-pages/man8/ping.8.html)。

[网络实验](../README.md) · [第二篇](../../part02-layer2/README.md)
