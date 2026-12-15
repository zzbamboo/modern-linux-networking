# 命令速查

以下为书稿中已有的查询示例，**Linux 网络与样机实验均未验证**。先按[第 5 章](../part01-fundamentals/05-network-lab-environment.md)记录内核、工具版本和权限。默认目标为 Linux 6.1.194，工具版本另见[版本基线](../docs/version-baseline.md)。仅在自有或授权的隔离环境使用。

## 在当前网络命名空间查询

| 观察目标 | 命令 | 怎样读结果 |
| --- | --- | --- |
| 运行内核与工具 | `uname -r`、`ip -Version`、`ss -V` | 记录实际版本，另查发行版补丁和构建配置。见[第 5 章](../part01-fundamentals/05-network-lab-environment.md) |
| 接口与地址 | `ip -br link`、`ip -br address` | 按接口名对照链路与地址。同名接口可能属于不同命名空间。见[第 6 章](../part01-fundamentals/06-network-interfaces-and-devices.md) |
| 主路由表 | `ip -4 route show table main`、`ip -6 route show table main` | 分开看两个地址族。策略查找还可能用到其他表。见[第 29 章](../part03-layer3/29-linux-routing-model-and-fib.md)、[第 31 章](../part03-layer3/31-policy-routing-and-fwmark.md) |
| TCP 监听端点 | `ss -lnt` | 查看本地监听地址与端口，再确认客户端访问的是哪个地址。见[第 1 章](../part01-fundamentals/01-linux-network-overview.md)、[第 11 章](../part01-fundamentals/11-socket-programming-and-event-driven-io.md) |
| 命名空间名称 | `sudo ip netns list` | 先确认实验创建的名字。无名空间或已移除名称的空间可能仍被进程持有。见[第 8 章](../part01-fundamentals/08-network-namespaces.md) |

## 在实验拓扑内定位问题

先打开对应实验页完成搭建，只查询当前实验创建的资源。以下各行可独立查阅。不同实验可能复用同名节点，切换前按原实验页清理。

| 实验与观察目标 | 查询命令 | 对照依据 |
| --- | --- | --- |
| [基础隔离](../labs/network-basics/README.md)中的 TCP 连接 | `sudo ip netns exec mln-b ss -tina '( sport = :39004 or dport = :39004 )'` | 在半关闭前后比较状态，结合[第 4 章](../part01-fundamentals/04-tcp-connections-and-congestion-control.md)区分监听和已连接端点 |
| [二层交换](../labs/vlan-aware-bridge/README.md)中的端口归属 | `sudo bridge -n mln-sw vlan show` | 查看端口成员关系、PVID 和出口去标签标志。见[第 19 章](../part02-layer2/19-vlan-aware-bridge.md) |
| 同一网桥的转发表 | `sudo bridge -n mln-sw -s fdb show br br0 vlan 10` | 将目的 MAC 和 VLAN 一起查，区分本地项和转发项。见[第 17 章](../part02-layer2/17-bridge-fdb.md) |
| [双栈转发](../labs/dual-stack-routing/README.md)中的 IPv6 去程 | `sudo ip -n mln-router -6 route get 2001:db8:2::2 from 2001:db8:1::1 iif r0` | 给出源地址与入接口，再检查出口。查到路由后仍需检查回程。见[第 36 章](../part03-layer3/36-dual-stack-routing-labs-and-troubleshooting.md) |
| 同一拓扑中路由器的右侧邻居 | `sudo ip -n mln-router neigh show dev r1` | 用下一跳地址查映射及状态，与左端主机的邻居表分开看。见[第 26 章](../part03-layer3/26-arp-ndp-and-neighbors.md) |
| [软件路由器](../labs/linux-router/README.md)的规则 | `sudo ip netns exec mln-router nft -a list table inet mln` | 加载实验规则后核对链、挂点和规则句柄。见[第 40 章](../part04-linux-router/40-nftables.md) |
| 同一拓扑中的 UDP 跟踪 | `sudo ip netns exec mln-router conntrack -L -f ipv4 -p udp` | DNS 请求后核对原始与应答方向，注意记录会过期。见[第 41 章](../part04-linux-router/41-conntrack-and-flow-marks.md) |
| [单跳转发](../labs/ipv4-forwarding/README.md)的出口队列 | `sudo ip netns exec mln-router tc -s qdisc show dev r1` | 按[第 73 章](../part05-kernel-networking/73-qdisc-internals.md)在挂接前后比较类型、积压和丢弃统计 |

## 在 OpenWrt 隔离样机上查询

[第 126 章](../part07-embedded-router/126-uci-ubus-netifd-and-procd.md)以逻辑接口 `wan` 为例。先用 `uci -q get network.wan.proto` 查协议配置，再用 `ubus call network.interface.wan status` 查看当前状态，对照 `ip address show` 和 `ip route show`。接口名以实际配置为准，输出可能含敏感信息。样机基线及恢复条件见[样机验证](../labs/router-validation/README.md)。

[附录入口](README.md) · [术语表](glossary.md) · [源码索引](source-index.md)
