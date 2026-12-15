# 第 49 章 IPv6 路由器与双栈过渡机制

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`，nftables `v1.0.6`，过渡机制按本章所列 RFC。
> 实验状态：2026-12-15 在 macOS 使用 Python 3.9.6 运行离线计算，断言通过。双栈过滤、RA 和跨族业务未验证。

## 1. 概述

路由器可以从 WAN 访问 IPv6 网站，LAN 客户端却只能用 IPv4。先沿原生 IPv6 的控制报文和数据路径排查，再确认业务是否确实需要跨地址族通信。一次域名访问成功可能只验证了其中一个地址族。

## 2. 原生 IPv6 路由器要维护哪些状态

| 检查点 | 应有的证据 | 容易混淆的现象 |
| --- | --- | --- |
| WAN 下一跳 | 有效的默认路由及可解析的下一跳，链路本地下一跳带正确接口 | 有全球地址却没有远端路由 |
| 上游返回 LAN | 上游把下游前缀路由到 R | R 自己可达，LAN 源地址收不到回复 |
| LAN 配址 | 从委派块划分独立 /64，通告与实际接口前缀一致 | 获得 WAN 的单地址，LAN 仍缺前缀 |
| LAN 默认路由 | 终端把通告源的链路本地地址作为候选网关，路由器寿命有效 | 前缀仍有效，默认路由器已经超时 |
| 解析与访问 | 解析器可达，目标地址族可转发，差错可返回 | 有 AAAA 记录，访问仍卡在连接或大包阶段 |

按[第 38 章](38-ip-forwarding-and-return-paths.md)检查 IPv6 转发与 WAN 接收 RA 的条件。LAN 的路由器通告（RA）由通告服务生成。前缀信息选项的 L 位控制链上判断，A 位控制无状态自动配置。RA 还可用 RDNSS 选项通告递归 DNS 服务器。各项的失效时间应分别记录，尤其是[第 43 章](43-dhcp-and-prefix-delegation.md)的前缀切换期间。

## 3. 保留可达性并限制入站

原生路由下，LAN 主机可使用全球单播地址，R 仍能通过[第 40 章](40-nftables.md)的状态过滤限制 WAN 侧未经授权的新连接。不要依赖“没有端口映射”推断 IPv6 已受保护。

- 本链路上的邻居请求、邻居通告和所需的路由器发现报文由相应接口参与。限制 RA 来源与方向，不能把 WAN 的链路本地报文简单转发到 LAN。
- 允许必要的 ICMPv6 差错，尤其是 Packet Too Big。若小包能通、大包失败，检查差错是否能关联到原流并送达发送端。
- 对外服务逐项核对 IPv6 监听地址、访问策略和 DNS 记录。换前缀后复核旧地址及地址集合。

## 4. 双栈、翻译和封装

| 场景 | 典型机制 | 沿途发生什么 |
| --- | --- | --- |
| 两端都有 IPv4、IPv6 | 原生双栈 | 两套地址族各自路由，分别测试 |
| IPv6 客户端按名称访问仅有 IPv4 的服务 | DNS64 与有状态 NAT64 | DNS64 在满足条件时由 A 合成 AAAA，NAT64 翻译报文并维护返回映射 |
| IPv6 接入仍需兼容仅使用 IPv4 的应用 | 464XLAT | 客户侧翻译器（CLAT）把 IPv4 无状态翻译到 IPv6，运营侧翻译器（PLAT）再做有状态翻译 |
| IPv6 接入承载 IPv4 服务 | 双栈精简（DS-Lite） | 用户侧 B4 将 IPv4 包封装在 IPv6 中，运营侧 AFTR 解封装并做 IPv4 地址转换 |

以 [RFC 6052](https://www.rfc-editor.org/rfc/rfc6052.html) 的 /96 示例为例，IPv4 文档地址 `192.0.2.33` 对应的低 32 位为 `c000:0221`。使用知名前缀 `64:ff9b::/96` 可写成 `64:ff9b::c000:221`。这只是编码演示，真实部署要满足前缀适用范围，DNS64 使用的前缀必须能路由到对应翻译器。

应用直接使用 IPv4 字面量时，没有 DNS 查询可供合成。另一个常见误判是把 DNS64 当成数据转换设备。即便成功合成了 AAAA，还需要翻译路径和 IPv4 侧的返回状态。上述机制各需相应组件，打开 Linux 转发开关不会自动部署它们。

## 5. Linux 源码与验证

Linux `v6.1.194` 的 [`ndisc.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ndisc.c?h=v6.1.194) 中，`ndisc_router_discovery()` 分别处理默认路由器和前缀信息，[`addrconf.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/addrconf.c?h=v6.1.194) 中可查 `addrconf_prefix_rcv()`。这是接收侧入口。协议翻译未在此处作内核实现假定。

先在[软件路由器实验](../labs/linux-router/README.md)步骤 B、C 对照 IPv6 发起方向，再用 Python 3.9 或更新版本离线核对上述 /96 的编码。

```python
from ipaddress import IPv4Address, IPv6Address, IPv6Network

prefix = IPv6Network("64:ff9b::/96")
v4 = IPv4Address("192.0.2.33")
v6 = IPv6Address(int(prefix.network_address) | int(v4))
assert str(v6) == "64:ff9b::c000:221"
assert IPv4Address(int(v6) & 0xffffffff) == v4
```

**预期结果**为 A 主动访问 B 的 IPv6 Echo 可往返，B 主动访问 A 被阻止。离线断言已通过，只核对 /96 地址换算，不能外推到其他长度。实验使用静态路由，结束后按实验页清理，离线计算不产生配置。

## 6. 本章小结

先分别验证原生地址、路由和入站策略。遇到跨族业务，再问谁合成地址、谁改写或封装报文、谁保存回程状态。

## 7. TODO

- [ ] 在独立的 IPv6 单栈接入环境中对照原生 AAAA、合成 AAAA 和 IPv4 字面量访问，记录翻译点两侧报文。

## 8. 参考资料

- [RFC 4861](https://www.rfc-editor.org/rfc/rfc4861.html)、[RFC 4862](https://www.rfc-editor.org/rfc/rfc4862.html) 和 [RFC 8106](https://www.rfc-editor.org/rfc/rfc8106.html) 说明路由器发现、自动配址与 DNS 通告。[RFC 4890](https://www.rfc-editor.org/rfc/rfc4890.html) 与 [RFC 6092](https://www.rfc-editor.org/rfc/rfc6092.html) 讨论入站控制。
- [RFC 6052](https://www.rfc-editor.org/rfc/rfc6052.html)、[RFC 6146](https://www.rfc-editor.org/rfc/rfc6146.html) 和 [RFC 6147](https://www.rfc-editor.org/rfc/rfc6147.html) 说明翻译地址、NAT64 和 DNS64。[RFC 6877](https://www.rfc-editor.org/rfc/rfc6877.html) 与 [RFC 6333](https://www.rfc-editor.org/rfc/rfc6333.html) 分别说明 464XLAT 和 DS-Lite。
- [Python ipaddress](https://docs.python.org/3.9/library/ipaddress.html) 的整数和地址转换接口。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](48-gateway-ha-and-vrrp.md) · [下一章](50-flowtable.md)
