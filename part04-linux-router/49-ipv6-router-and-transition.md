# 第 49 章 IPv6 路由器与双栈过渡机制

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`，nftables `v1.0.6`，过渡机制按本章所列 RFC。
> 实验状态：2026-12-21 在 macOS 使用 Python 3.9.6 复跑离线计算，断言通过。双栈过滤、RA 和跨族业务未验证。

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

### 2.1 只有同网段能通时，先查哪个计时器

假设 R 在 LAN 发出的 RA 带有有效的 /64 前缀信息，A、L 位均为 1，但 Router Lifetime 为 0。A 可以保留或生成该前缀下的地址，也能解析同链路对端。不过 A 不会把这次 RA 的发送者保留在默认路由器列表中。若另无默认路由或更具体路由，发往远端的包在 A 就无法正确选路，R 的 WAN 抓包也看不到它。

如果补齐默认路由后请求能从 R 的 WAN 发出，下一步看上游是否按委派前缀把答复送回 R。最后从 A 检查递归 DNS 可达性。RDNSS 寿命、Router Lifetime、前缀首选寿命和有效寿命需要分别回读，任一项的更新时间都无法替其他项作证。

## 3. 保留可达性并限制入站

原生路由下，LAN 主机可使用全球单播地址，R 仍能通过[第 40 章](40-nftables.md)的状态过滤限制 WAN 侧未经授权的新连接。不要依赖“没有端口映射”推断 IPv6 已受保护。

- 本链路上的邻居请求、邻居通告和所需的路由器发现报文由相应接口参与。限制 RA 来源与方向，不能把 WAN 的链路本地报文简单转发到 LAN。
- 允许必要的 ICMPv6 差错，尤其是 Packet Too Big。若小包能通、大包失败，检查差错是否能关联到原流并送达发送端。
- 对外服务逐项核对 IPv6 监听地址、访问策略和 DNS 记录。换前缀后复核旧地址及地址集合。

## 4. 双栈、翻译和封装

| 场景 | 典型机制 | 沿途发生什么 |
| --- | --- | --- |
| 两端都有 IPv4、IPv6 | 原生双栈 | 两套地址族各自路由，分别测试 |
| IPv6 客户端按名称访问仅有 IPv4 的服务 | DNS64 与有状态 NAT64 | DNS64 把可达的 IPv4 目标编码成翻译前缀中的 IPv6 地址，路由须将该前缀送到 NAT64。翻译器为传输元组建立映射后，IPv4 回复才能还原为面向客户端的 IPv6 回复 |
| IPv6 接入仍需兼容仅使用 IPv4 的应用 | 464XLAT | 客户侧翻译器（CLAT）把 IPv4 无状态翻译到 IPv6，运营侧翻译器（PLAT）再做有状态翻译 |
| IPv6 接入承载 IPv4 服务 | 双栈精简（DS-Lite） | 用户侧 B4 将 IPv4 包封装在 IPv6 中，运营侧 AFTR 解封装并做 IPv4 地址转换 |

用 [RFC 6052](https://www.rfc-editor.org/rfc/rfc6052.html) 的 /96 规则离线编码时，IPv4 文档地址 `192.0.2.33` 对应的低 32 位为 `c000:0221`。使用示例网络专用前缀 `2001:db8:64::/96` 可写成 `2001:db8:64::c000:221`。知名前缀 `64:ff9b::/96` 受第 3.1 节限制，只能表示全球 IPv4 地址。DNS64 使用的前缀必须能路由到对应翻译器。

应用直接使用 IPv4 字面量时，没有 DNS 查询可供合成。另一个常见误判是把 DNS64 当成数据转换设备。即便成功合成了 AAAA，还需要翻译路径和 IPv4 侧的返回状态。上述机制各需相应组件，打开 Linux 转发开关不会自动部署它们。

### 4.1 从一条合成 AAAA 追到回包

假设 IPv6 客户端查询某个仅配置 A 记录的服务。DNS64 在符合合成条件时返回该服务的 IPv6 表示地址。客户端以该地址为目的发包，路由把流量送到 NAT64。翻译器取出嵌入的 IPv4 目的并分配对外 IPv4 源地址和端口，使服务端能够回复到翻译器。随后由映射恢复 IPv6 客户端的地址和端口。

若查到合成记录，但翻译器 IPv6 侧无包，先确认客户端的源地址与翻译前缀的路由。若 IPv4 请求已发出但没有应答，核对 IPv4 侧监听、过滤和回程。DS-Lite 可在 B4 至 AFTR 的承载段看到外层 IPv6 和内层 IPv4，解封之后仍是 IPv4，运营侧再做 IPv4 地址转换。对照包头可区分封装与翻译。

### 4.2 DNS64 触发在哪一类请求上

考虑只具备 IPv6 接入的普通客户端。若名称已有可用的原生 AAAA，它可以直接访问该 IPv6 服务，无需为本次连接建立 NAT64 状态。若名称仅有 A，在相应 DNS64 配置和合成条件成立时，解析器将 IPv4 地址嵌入翻译前缀，客户端才得到一个可当作 IPv6 目的的地址；网络还要把此前缀路由到翻译器。

若应用直接使用 IPv4 字面地址并创建 IPv4 Socket，就没有触发上述 AAAA 查询，也不会由 DNS64 单独产生可发送的 IPv6 包。运营方可另行提供客户端侧翻译等机制，方案边界不同。观察时先记录应用实际使用的地址族和目标，再核对合成应答、前缀路由以及翻译器双侧的元组。一次访问成功不能推断所有地址表示都受到支持。

## 5. Linux 源码与验证

Linux `v6.1.194` 的 [`ndisc.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ndisc.c?h=v6.1.194) 中，`ndisc_router_discovery()` 分别处理默认路由器和前缀信息，[`addrconf.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/addrconf.c?h=v6.1.194) 中可查 `addrconf_prefix_rcv()`。这是接收侧入口。协议翻译未在此处作内核实现假定。

先在[软件路由器实验](../labs/linux-router/README.md)步骤 B、C 对照 IPv6 发起方向，再用 Python 3.9 或更新版本离线核对上述 /96 的编码。

```python
from ipaddress import IPv4Address, IPv6Address, IPv6Network

prefix = IPv6Network("2001:db8:64::/96")
v4 = IPv4Address("192.0.2.33")
v6 = IPv6Address(int(prefix.network_address) | int(v4))
assert str(v6) == "2001:db8:64::c000:221"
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
