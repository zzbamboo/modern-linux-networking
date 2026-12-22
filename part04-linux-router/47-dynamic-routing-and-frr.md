# 第 47 章 动态路由与 FRRouting：OSPF、BGP 及路由策略

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：FRRouting（FRR）10.2 系列手册 `stable-10.2`，iproute2 `v6.1.0`。
> 实验状态：未验证。

## 1. 概述

邻居状态正常，FRR 能显示目的前缀，业务仍从另一个出口发出。排查时要分清协议学到的路径、路由管理进程选中的路径、内核安装的路由，以及某个包最终查询到的表。

## 2. 两类协议回答不同问题

| 维度 | 开放最短路径优先（OSPF） | 边界网关协议（BGP） |
| --- | --- | --- |
| 常见用途 | 一个管理域内按链路状态计算可达路径 | 在自治系统（AS）之间交换可达信息，也在 AS 内传播 BGP 路径 |
| 交换内容 | 在相应洪泛范围内同步链路状态通告（LSA），各节点从自己的位置计算路径 | 通告或撤销可达前缀，携带下一跳和 AS 路径等属性；对端据本地策略选路，无需取得发送方的整个内部拓扑 |
| 选择依据 | 依据链路状态数据库（LSDB）进行最短路径计算，关注开销、区域与路由类型 | 先应用策略，再按路径属性和可达条件选择候选 |
| 邻接与承载 | OSPFv2 直接使用 IP 协议号 89，常用于 IPv4。OSPFv3 常用于 IPv6 | 基于 TCP，通常使用 179 端口。按地址族检查可交换的路由 |

### 2.1 OSPF 从邻居到前缀

Hello 用于发现和维持邻居关系。应建立邻接的双方继续同步数据库，链路变化后重新计算路径。广播网络中两个既非指定路由器（DR）也非备份指定路由器（BDR）的节点之间，可以正常停在 2-Way。先看网络类型、角色和区域，再判断是否应达到 Full。

假设同一区域内到达同一目标有两条同类路径，开销分别为 `10 + 10` 与 `5 + 30`。只看第一跳会选错。核对完整路径和目标前缀是否进入数据库，再看计算结果。

若第一条路径的第二段失效，邻接状态可能首先在远端设备变化，本机与直接邻居仍为 Full。关联链路状态通告传播后，本机才会基于更新后的数据库重新计算。此时若第二条路径仍可用，目标路由可从总开销 20 切换至 35。记录数据库变化和活动下一跳的时间，比仅采样一次邻居状态更接近实际收敛过程。

### 2.2 BGP 从会话到策略

外部 BGP（eBGP）会话进入 Established 只说明会话已建立。要分别检查接收策略、下一跳解析、路径选择和发送策略。FRR 10.2 的 `bgp ebgp-requires-policy` 在 traditional 配置中默认开启，在 datacenter 配置中默认关闭。开启时，缺入向策略不接收，缺出向策略不通告。应核实所用配置并明确两个方向的授权。

### 2.3 同一处断链，OSPF 和 BGP 分别传播什么

在同一区域内，R 到目的网段的首选 OSPF 路径经 X，另有一条开销较高的路经 Y。R—X 失效后，反映链路变化的 LSA 在区域内传播，各路由器按自己的视角重算最短路径。若 R 仍能经 Y 到达该网段，改变的是下一跳与总代价，目的前缀可以继续留在转发表。不同路由器接收更新及完成计算的时刻并不完全相同。[OSPFv2 的最短路径计算](https://www.rfc-editor.org/rfc/rfc2328.html#section-16.1)

BGP 邻居通常只需要知道被通告的前缀及路径属性。若本地对外提供的前缀、下一跳和相关属性没有改变，内部这次绕行不一定要求对外撤销前缀。反过来，对端撤销某条 BGP 路径时，本地可先从已接收且符合策略的其他路径中重选，再由 Zebra 更新内核。邻接、候选、选中、安装和真实流量是五个不同的观察时点。

## 3. 只接受约定的前缀

假设隔离对端只被授权通告 `203.0.113.0/24`。下面是策略定义片段，未配置邻居或绑定方向。

```text
ip prefix-list LAB-IN seq 10 permit 203.0.113.0/24
route-map FROM-LAB permit 10
 match ip address prefix-list LAB-IN
```

没有 `ge` 或 `le` 时，这条前缀列表要求长度也相同。若该 route-map 是唯一一项，匹配的 /24 通过，`203.0.113.0/25` 和默认路由落到末尾的隐含拒绝。若后面再加无条件的 `permit` 项，结论就会改变。前缀列表未匹配只表示当前匹配条件不成立，还需继续看策略后续项。

使用时应在预定邻居、地址族的入方向引用 `FROM-LAB`。出方向另列允许发布的本地前缀。在 OSPF 与 BGP 之间重分发时，同样要限制来源、范围和回灌路径，避免把上游路由重新发布给上游。

## 4. FRR 与 Linux 的交界

`ospfd`、`ospf6d`、`bgpd` 在用户空间维护协议状态。常规安装模式下，协议进程向 `zebra` 提交候选，后者管理路由信息库（RIB），在同前缀的不同来源间按管理距离等条件选择并请求安装到内核转发信息库（FIB）。

### 4.1 追踪 /24 从候选到具体报文

假设获准的 BGP 路径通告 `203.0.113.0/24`，其下一跳通过本地 OSPF 路由可解析。另有一条内核中已安装的、去往不同接口的 `203.0.113.128/25`。

| 改动 | 预期检查结果 |
| --- | --- |
| 只撤销能解析 BGP 下一跳的 OSPF 路由，且没有可用替代 | 对等会话可以继续存活。检查 BGP 路径有效性、Zebra 选路和内核中 /24 的撤销 |
| /24 和 /25 都已安装且查同一张表 | `203.0.113.70` 匹配 /24，`203.0.113.140` 匹配 /25。后者体现的是表内最长前缀匹配 |
| 业务的策略规则改查另一张表并得到路由 | 主表的两条路由仍可存在。按实际入接口、源地址和标记重做业务的路由查询 |

协议层的下一跳可达性、Zebra 的最佳路由和内核的查询结果要分别取证。Zebra 的数据平面子系统处理内核安装，`show zebra dplane` 可查看更新统计。生效时间仍要以目标表实际状态和业务测试为准。

不要直接比较 OSPF 开销和 BGP 的 AS 路径长度。即使安装成功，另一个策略表、更长前缀或不同路由域也可改变最终查找。内核查找见[第 29 章](../part03-layer3/29-linux-routing-model-and-fib.md)与[第 31 章](../part03-layer3/31-policy-routing-and-fwmark.md)。

## 5. 基础核验

在自有隔离 FRR 节点上，假设已运行 `zebra`、`ospfd`、`bgpd`，有 OSPF 邻接提供下一跳可达性，测试对端通告上述 /24 和 /25，入方向已绑定示例策略。在同一路由域中做只读对照。

```sh
sudo vtysh -c 'show ip ospf neighbor'
sudo vtysh -c 'show ip ospf database'
sudo vtysh -c 'show bgp ipv4 unicast summary'
sudo vtysh -c 'show bgp ipv4 unicast'
sudo vtysh -c 'show ip route 203.0.113.0/24'
ip -4 rule show
ip -4 route show table main
ip -4 route get 203.0.113.70
```

**预期结果**为来自该对端的 /24 通过策略，/25 不通过。再查 /24 是否被选中和安装，最后确认具体目的是否命中它。若 BGP 有路由而内核没有，先核对下一跳、其他来源和安装反馈。命令只读，无需清理。本节不包含建邻与通告步骤。

## 6. 本章小结

按“邻居、协议数据、策略、RIB、FIB、具体查找”逐项核实。每一步都要固定前缀、地址族和路由域。

## 7. TODO

- [ ] 增加隔离 FRR 拓扑，记录撤销下一跳和撤销业务前缀时各层变化的先后。

## 8. 参考资料

- [RFC 2328](https://www.rfc-editor.org/rfc/rfc2328.html) 与 [RFC 5340](https://www.rfc-editor.org/rfc/rfc5340.html) 说明 OSPF，[RFC 4271](https://www.rfc-editor.org/rfc/rfc4271.html) 与 [RFC 8212](https://www.rfc-editor.org/rfc/rfc8212.html) 说明 BGP 和 eBGP 的默认策略要求。
- FRR [10.2 发布记录](https://github.com/FRRouting/frr/releases/tag/frr-10.2)及同系列的 [OSPFv2](https://docs.frrouting.org/en/stable-10.2/ospfd.html)、[BGP](https://docs.frrouting.org/en/stable-10.2/bgp.html)、[前缀过滤](https://docs.frrouting.org/en/stable-10.2/filter.html)、[Route Maps](https://docs.frrouting.org/en/stable-10.2/routemap.html) 和 [Zebra](https://docs.frrouting.org/en/stable-10.2/zebra.html) 手册。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](46-multi-wan-and-failover.md) · [下一章](48-gateway-ha-and-vrrp.md)
