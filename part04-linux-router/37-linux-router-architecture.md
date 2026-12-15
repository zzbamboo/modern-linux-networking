# 第 37 章 Linux 软件路由器架构与 LAN/WAN 规划

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`，nftables `v1.0.6`。
> 实验状态：未验证。

## 1. 概述

一台有两个网口的 Linux 主机，能分别访问两侧网络。把它填进客户端的“默认网关”后，客户端却可能连对面的第一台主机也访问不了。区别在于，Linux 自己发出的请求和替别人转交的请求，走的是两条路径。

本篇沿用[第 36 章](../part03-layer3/36-dual-stack-routing-labs-and-troubleshooting.md)的 A、R、B。把 R 左侧定义为局域网（LAN），右侧定义为广域网（WAN）接入侧。B 模拟上游服务，实验没有公网连接。先让双方按原地址往返，再逐项引入访问限制、域名解析和地址转换。

## 2. 从端口画到三层接口

下图是规划示意。虚线表示 R 上的本地域名系统（DNS）服务，实线表示相邻节点间的链路。

```mermaid
flowchart LR
    A["A · LAN 客户端"] --- L["R · r0"]
    L --- F["路由与转发策略"]
    F --- W["R · r1"]
    W --- B["B · 模拟上游"]
    L -.- D["R · DNS 服务"]
```

| 角色 | IPv4 地址 | IPv6 地址 | 到另一侧的下一跳 |
| --- | --- | --- | --- |
| A 的 `a0` | `192.0.2.1/24` | `2001:db8:1::1/64` | R 的 `r0` |
| R 的 `r0` | `192.0.2.254/24` | `2001:db8:1::fe/64` | 左侧直连 |
| R 的 `r1` | `198.51.100.254/24` | `2001:db8:2::fe/64` | 右侧直连 |
| B 的 `b0` | `198.51.100.2/24` | `2001:db8:2::2/64` | R 的 `r1` |

实验只给端点装到对侧前缀的路由。实际部署中常由 WAN 客户端学习默认路由，而 LAN 主机将 R 作为默认网关。若 WAN 和 LAN 恰好都用同一个 IPv4 子网，主机可能直接在本地寻找远端地址。规划时先消除前缀重叠。

多个 LAN 口需要互通时，可把物理端口接入[第 16 章](../part02-layer2/16-linux-bridge.md)的网桥，将网关地址配置在桥设备上。访客网若要独立管控，按[第 19 章](../part02-layer2/19-vlan-aware-bridge.md)划分虚拟局域网（VLAN），为各网段设置相应的三层接口。同一 VLAN 内经桥交换的帧可能根本不经过 IP 转发规则。

## 3. 给每种流量指定处理位置

| 业务 | R 上的处理 | 首先检查 |
| --- | --- | --- |
| A 向 R 询问域名 | 本机接收请求，本机发送答复 | LAN 监听地址和输入策略 |
| R 缓存未命中，向 B 查询 | R 自己新建上游查询 | R 选的源地址、出口和本机回包策略 |
| A 直接访问 B | R 入站查路，转发，必要时改写地址 | 双向路由、转发开关与转发策略 |
| B 主动访问 A | 也属于转发，但发起方向相反 | 是否明确允许该业务发起新连接 |

例如第一项成功而第三项失败，不能凭 DNS 可用认定转发正常。反过来，给 A 放行到 B 的转发，也不会自动开放 R 的管理服务。

## 4. Linux 上由谁维护状态

- **数据转发**由内核使用路由表、邻居表和 Netfilter 规则执行。接口名 `r0`、`r1` 本身没有信任含义。
- **接入与服务**由用户空间程序维护。WAN 地址到期或重拨时，要同步检查默认路由、解析器上游、源地址转换及下游前缀。
- **配置管理**要给每类对象指定写入者。若手动添加的路由被接入程序覆盖，先按[第 7 章](../part01-fundamentals/07-iproute2-and-network-configuration.md)区分运行时状态与持久配置，再决定从哪里修改。

本篇用 `ip`、`sysctl`、`nft` 和前台服务进程拆开观察。内核收发入口见[第 14 章](../part01-fundamentals/14-packet-path-overview.md)，OpenWrt 的服务编排留到[第 126 章](../part07-embedded-router/126-uci-ubus-netifd-and-procd.md)。

## 5. 基础实验

在[软件路由器实验](../labs/linux-router/README.md)步骤 A 的隔离环境中，先预测 A 访问 `192.0.2.254` 和 `198.51.100.2` 时 R 哪些接口会出现请求，再与双侧抓包比较。额外从 A 访问 R 的右侧 IPv4 地址。

```sh
sudo ip netns exec mln-left ping -4 -n -c 2 198.51.100.254
sudo ip -n mln-router -4 route show table local
```

**预期结果**为右侧地址也属于 R 本机。未加载过滤规则时，R 从左侧收到请求即可回答，右侧无需发出同一请求。目的地址再改成 B 才需要转发。独立练习结束后按实验页清理。

## 6. 本章小结

先画清二层边界和三层下一跳，再逐项说明谁发起业务、谁接收、谁负责回程。后面的防火墙和服务配置都以这张关系表为依据。

## 7. TODO

- [ ] 在相同地址规划下将单个 LAN 口替换成网桥，对照桥内通信与跨网段转发的计数。

## 8. 参考资料

- [RFC 1812](https://www.rfc-editor.org/rfc/rfc1812.html) 第 5 节说明 IPv4 转发，[RFC 7084](https://www.rfc-editor.org/rfc/rfc7084.html) 区分 IPv6 边缘路由器的 WAN 和 LAN 职责。
- [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html) 与 [RFC 3849](https://www.rfc-editor.org/rfc/rfc3849.html) 规定本篇使用的文档地址。iproute2 `v6.1.0` 的 [ip-route(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0) 说明本地表和路由类型。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](../part03-layer3/36-dual-stack-routing-labs-and-troubleshooting.md) · [下一章](38-ip-forwarding-and-return-paths.md)
