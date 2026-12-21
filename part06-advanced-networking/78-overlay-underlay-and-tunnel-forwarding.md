# 第 78 章 Overlay、Underlay 与隧道转发模型

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`，封装算例按 RFC 7348。
> 实验状态：未验证。

## 1. 概述

站点 A 发给站点 B 的业务包，可能经过一张只认识两端网关地址的网络。承载网（Underlay）负责送达隧道端点，叠加网（Overlay）在其上提供业务地址之间的连通性。两边可以有不同的地址族、路由域和故障边界。

## 2. 从一次发送看两次选择

下面是三层隧道的概念模型。实际实现可复用路由缓存，图中箭头表示依赖关系。

```mermaid
flowchart LR
    A[内层目的地址] --> B[业务路由选择隧道]
    B --> C[确定远端并封装]
    C --> D[外层路由选择物理出口]
    D --> E[对端解封装]
    E --> F[内层交付或再次转发]
```

假设业务目的为 `10.20.0.7`，远端网关为 `198.51.100.2`。业务前缀可指向隧道，端点仍需经底层下一跳到达。如果覆盖默认路由后端点也指回自身，就形成递归。检查时带上真实的源地址、标记和路由域，见[第 31 章](../part03-layer3/31-policy-routing-and-fwmark.md)。

## 3. 从哪层扣除首部

以外层 IPv4 无选项、底层 IP MTU 为 1500 的 VXLAN 为例，内层以太网帧不带 VLAN 与帧校验序列。内层 IP 包可用 `1500 − 20 − 8 − 8 − 14 = 1450` 字节。底层 MTU 已从外层 IP 开始计算，不再扣外层以太网头。改用无扩展头的外层 IPv6，还要少 20 字节。

内层 TCP 最大报文段长度（MSS）调整只影响相关 TCP 协商。UDP、额外隧道层以及过大的控制报文仍要按[第 28 章](../part03-layer3/28-fragmentation-pmtu-and-mss.md)处理。分段卸载还能让发送端抓包看见超出线上 MTU 的逻辑包。

### 承载网切换后小包通、大包卡住

若原先承载网路径 IP MTU 为 1500，切换后变成 1400，沿用 IPv4 VXLAN 算例，内层 IP 预算由 1450 变为 1350。几十字节的探测仍可成功，较大的数据报可能遇到分片、丢弃或差错，结果取决于外层分片与两层 MTU 处理。

| 观察点 | 记录什么 | 可以确认什么 |
| --- | --- | --- |
| A 的隧道接口 | 内层源、目的、长度 | 业务是否选中叠加网 |
| A 与 B 的承载网接口 | 外层端点、协议与长度 | 封装包是否跨过承载网 |
| B 的解封装后路径 | 内层目的、入设备和下一跳 | 本地交付、站点转发或策略拒绝 |
| B 的返回方向 | 反向业务前缀、外层路由 | 回包能否独立选择正确路径 |

两次查路可能使用不同的表和邻居项。更换远端地址还需要确认现有业务前缀仍指向能交付它的设备或对端。对带独立对端选择的 VPN，继续查[第 97 章](97-wireguard-and-cryptokey-routing.md)。

## 4. Linux 实现与基础验证

IPv4 通用路径 `ip_tunnel_xmit()` 构造外层查找条件，缓存未命中时查询路由。结果设备就是当前隧道时会进入错误处理。这个检查只覆盖直接回指，不能排除跨设备或跨节点环路。

按[双端隧道实验](../labs/site-tunnel/README.md)比较 A 到内层地址和 B 底层地址的查询，在隧道与物理侧分别观察。**预期结果**为内层地址走隧道，外层端点经 R 到达。按实验说明清理。

## 5. 本章小结

业务目的、隧道对端和物理下一跳分别记录。先确认承载网能独立到达端点，再验证叠加网的路由与长度预算。

## 6. TODO

- [ ] 补充双层封装时内外两处 MTU 受限的差错返回对照。

## 7. 参考资料

- 协议规范 · [RFC 2003](https://www.rfc-editor.org/rfc/rfc2003.html)、[RFC 7348](https://www.rfc-editor.org/rfc/rfc7348.html)、[RFC 8201](https://www.rfc-editor.org/rfc/rfc8201.html)。
- 项目与工具 · [`ip-route.8.in`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0)。
- Linux `v6.1.194` · [`net/ipv4/ip_tunnel.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_tunnel.c?h=v6.1.194#n667)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](77-dscp-ecn-cake-and-sqm.md) · [下一章](79-ip-tunnels-and-udp-encapsulation.md)
