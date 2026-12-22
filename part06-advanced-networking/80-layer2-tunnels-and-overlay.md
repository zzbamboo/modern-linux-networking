# 第 80 章 二层隧道与 Overlay：GRETAP、L2TP、VXLAN 与 Geneve

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`，L2TP 以第三版以太网伪线为例。
> 实验状态：未验证。

## 1. 概述

把两个机房接到同一个广播域，远端主机的 MAC 地址就必须能映射到某个承载网端点。与[第 79 章](79-ip-tunnels-and-udp-encapsulation.md)的三层隧道相比，二层隧道还要回答三个额外问题：广播发给谁、未知单播如何处理、主机迁移后谁更新映射。

## 2. 为什么需要二层 Overlay

三层隧道只解决「IP 到 IP」，但很多场景需要把远端的二层域拉平：让远端主机像接在同一台交换机上，参与同一广播域，二层协议（ARP、DHCP、组播）能原样工作。为此要把以太网帧封进 IP 承载，并建立「远端 MAC ↔ 承载网端点」的映射。

## 3. 四种承载方式如何区分业务

| 方式 | 隧道怎样区分业务 | 部署时需要的状态 |
| --- | --- | --- |
| GRETAP | GRE 承载以太网帧，可使用键 | 对端和键匹配，桥端口归属明确 |
| 二层隧道协议（L2TPv3） | 用会话标识区别伪线 | 对端会话号、可选 Cookie 以及以太网会话接口 |
| 虚拟扩展局域网（VXLAN） | UDP 上的 24 位虚拟网络标识（VNI） | 隧道端点（VTEP）、远端 MAC 映射及泛洪集合 |
| 通用网络虚拟封装（Geneve） | VNI、协议类型和可变长选项 | 端点对关键选项的理解，逐包预算选项空间 |

Linux `ip l2tp` 可以静态建立不经控制协议协商的隧道和会话，双方参数须配对。Geneve 可承载多种协议，此处只讨论以太网。

## 4. 一次已知单播如何转发

以普通 Linux Bridge 和固定 VNI 的 VXLAN 设备为例。桥的转发表（FDB）用目的 MAC 和 VLAN 确定出端口；选中 VXLAN 端口后，还要获得远端 VTEP 地址；底层路由与邻居表再给出外层出口和下一跳 MAC。三层选择环环相扣。

学习模式下，接收端可把内层源 MAC 与外层源端点关联。静态配置或控制平面下发时，检查表项所有者与更新时机。广播、未知单播、组播（BUM）可使用组播树或向指定端点复制；少一个复制目标，可能先表现为 ARP 失败。桥环路风险见[第 20 章](../part02-layer2/20-spanning-tree-and-loop-prevention.md)。

### 第一次 ARP 和跨站迁移

设 A 的主机 a 发起 ARP，B 的主机 b 回答。每站有一座桥与一个 VNI 100 的 VXLAN 端口，端口允许转发，VXLAN 使用入口学习与首端复制。

1. A 的桥将 a 的源 MAC 学为接入口，并把广播交给 VXLAN。后者按复制集合发送外层单播。
2. B 解封装时学习 a 的源 MAC 对应 A 的 VTEP。帧进入桥后，桥将同一个 MAC 学在本地 VXLAN 端口上。
3. b 的单播应答先通过桥表选中 VXLAN 端口，再通过设备表选出 A 的 VTEP。A 收到后也可学到 b 的位置。
4. b 迁往 C 后，A 的桥仍可能显示同一个 VXLAN 端口。A 的 VXLAN 表必须学习或收到新的远端 VTEP，否则已知单播继续送往 B。

Linux `v6.1.194` 的 `vxlan_snoop()` 负责按接收信息学习关联。Geneve 一端能收到 UDP 也要继续核对 VNI、内层协议和关键选项。L2TPv3 静态伪线先匹配会话，跨多端广播由所接的桥决定。

## 5. 局限

- **映射会陈旧**：主机迁移后旧 VTEP 映射不自动失效，已知单播可能继续发往旧端点。
- **BUM 复制成本**：广播/未知单播靠复制，复制集合配置不全时先表现为 ARP 失败。
- **环路风险**：桥接叠加网本身可能成环，需 STP 或控制平面防环。
- **封装开销与选项空间**：Geneve 可变长选项逐包占用预算，端点须理解关键选项。

## 6. Linux 实现与基础验证

从 `vxlan_xmit_one()` 和 `geneve_xmit_skb()` 查看发送端如何准备外层。已有隔离桥 `br0` 和 VXLAN 端口 `vx100` 时只读检查，名称按实际替换：

```sh
ip -d link show dev vx100
bridge fdb show br br0
bridge fdb show dev vx100
ip route get 198.51.100.2
```

以远端 VTEP 为 `198.51.100.2`、已有双向流量为前提。**预期结果**为能够分别指出桥端口、远端 `dst` 和底层出口。显示时区分 `master` 与设备自身的 `self` 条目。本实验未运行，只读查询无需清理。

## 7. 本章小结

沿目的 MAC、VTEP 地址、物理下一跳逐层定位。单播映射与泛洪集合需要分开验收。

## 8. TODO

- [ ] 记录主机迁移前后桥表与隧道表的变化，补充静态映射过期案例。

## 9. 参考资料

- 协议规范 · [RFC 3931](https://www.rfc-editor.org/rfc/rfc3931.html)、[RFC 4719](https://www.rfc-editor.org/rfc/rfc4719.html)、[RFC 7348](https://www.rfc-editor.org/rfc/rfc7348.html)、[RFC 8926](https://www.rfc-editor.org/rfc/rfc8926.html)。
- 项目与工具 · [`ip-l2tp.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-l2tp.8?h=v6.1.0)、[`ip-link.8.in`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0)、[`bridge.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/bridge.8?h=v6.1.0)。
- Linux `v6.1.194` · [`drivers/net/vxlan/vxlan_core.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/vxlan/vxlan_core.c?h=v6.1.194#n2544)、[`drivers/net/geneve.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/geneve.c?h=v6.1.194#n919)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](79-ip-tunnels-and-udp-encapsulation.md) · [下一章](81-mpls-and-srv6.md)
