# 第 43 章 DHCP、DHCPv6 与 IPv6 前缀委派

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：DHCPv6 按 [RFC 9915](https://www.rfc-editor.org/rfc/rfc9915.html)，前缀变更按 [RFC 9096](https://www.rfc-editor.org/rfc/rfc9096.html)。离线计算参考 Python 3.9 的 `ipaddress`。
> 实验状态：2026-12-21 在 macOS 使用 Python 3.9.6 复跑离线计算，断言通过。DHCP 收发和前缀切换未验证。

## 1. 概述

家用路由器的 WAN 已取得一个 IPv6 地址，为什么 LAN 主机仍然没有可用的全球单播地址？先查路由器获得了哪种资源。分配给接口的地址供本机使用，委派给路由器的前缀才能按约定继续划分给下游。

## 2. 同一台路由器的几种身份

| 位置与角色 | 交换的资源 | 怎样确认生效 |
| --- | --- | --- |
| WAN 的动态主机配置协议（DHCPv4）客户端 | IPv4 地址租约、掩码、网关、DNS 等选项 | 查 WAN 地址、路由和实际使用的上游 |
| LAN 的 DHCPv4 服务器 | 从本地地址池对主机发放租约 | 对照租约表与客户端安装的参数，地址池避开网关和保留地址 |
| WAN 的 DHCPv6 客户端 | `IA_NA` 可携带分配给客户端的非临时地址，`IA_PD` 可携带委派前缀 | 在回复中分开查看地址、前缀、状态码和各自寿命 |
| LAN 的 IPv6 路由器 | 用路由器通告（RA）发布默认路由器信息和前缀，按需提供 DHCPv6 服务 | 在客户端分别核对地址、默认路由和解析器 |

IA 表示身份关联（Identity Association）。前缀委派（Prefix Delegation，PD）成功与否要看 `IA_PD` 内实际返回的前缀。即使上游没有分配 `IA_NA` 地址，也可能委派前缀。IPv6 主机通常通过 RA 学习默认路由器，不能从拿到 DHCPv6 租约推断默认路由已存在。

## 3. 逐条读报文

### 3.1 从选择服务器到续租

DHCPv4 客户端尚未取得地址时可从 `0.0.0.0:68` 发 Discover，服务器在 67 端口处理。若多台服务器提供 Offer，处于选择阶段的客户端广播 Request，携带选定的服务器标识与请求地址。选中的服务器用 ACK 确认租约，未被选中的服务器由 Request 得知其提议未被采用。选项 3、6 分别提供路由器和 DNS 服务器列表。后续续租也使用 DHCPREQUEST，不能仅凭消息名认定客户端在首次选服。跨广播域部署中继时，可用中继填写的网关地址识别客户端所在链路。[RFC 2131 的初始地址分配](https://www.rfc-editor.org/rfc/rfc2131.html#section-3.1)

DHCPv6 常见 Solicit、Advertise、Request、Reply 四步，双方采用快速提交时也可由 Solicit 直接得到 Reply。客户端监听 UDP 546，服务器和中继监听 547。用 DHCP 唯一标识（DUID）、身份关联标识（IAID）及 IA 类型区分资源。[RFC 9915](https://www.rfc-editor.org/rfc/rfc9915.html) 已取代 RFC 8415，分析旧实现时还要核对软件支持范围。

一次 Reply 可以同时包含有效的 `IA_NA` 地址和带 `NoPrefixAvail` 的 `IA_PD`。此时应当分别记录配址成功与前缀委派失败。在另一次交换中，`IA_PD` 也可能返回多个具有各自寿命的前缀。除了 Reply 报文类型，还应逐个核对对应 IA 的状态和实际资源。

### 3.2 时间到了会发生什么

T1 提示客户端开始向原服务器续租（Renew），到 T2 仍未成功时进入重新绑定（Rebind），可寻找其他合适的服务器。IPv6 还要看每个地址或前缀自己的首选寿命和有效寿命。首选寿命到期后应避免为新通信优先选用，失效后不能继续当作有效资源使用。

以 IPv4 的 3600 秒租约为例，服务器未指定 T1、T2 时，RFC 2131 的默认计算值为 1800 和 3150 秒。T1 后向原服务器发出 DHCPREQUEST，T2 后可通过广播请求其他服务器。租约到期仍未获确认就须停止使用该地址。DHCPv6 的 T1、T2 属于 IA，地址或前缀的寿命属于 IA 内具体资源。分析倒计时时，以收到回复的时刻和该资源的参数为准。

## 4. 从一个委派前缀规划 LAN

假设取得 `2001:db8:1200:3400::/56`。前 56 位已固定，第四组十六进制数字的低 8 位可作子网编号。按 /64 划分，共有 256 个候选子网。

| 子网号（十六进制） | 用途举例 | 下游前缀 |
| --- | --- | --- |
| `01` | 主 LAN | `2001:db8:1200:3401::/64` |
| `20` | 访客 LAN | `2001:db8:1200:3420::/64` |

R 的用户空间客户端取得委派后，需由配置程序把选定子前缀落实到各三层接口，更新通告和过滤集合。上游还要有到该委派块的回程。若只得到一个 /64，就不能再切出两个互不重叠的 /64。

下游通告的首选和有效寿命分别受上游**剩余**寿命限制。例如初始为 1800 秒和 3600 秒，600 秒后未续期，新通告至多给出 1200 秒和 3000 秒。上游换前缀时，跟踪旧前缀的弃用和撤销，并检查终端实际保留时间。

**为什么旧地址没有马上消失？** 以 Linux `v6.1.194` 主机上通过无状态地址自动配置（SLAAC）获得的既有地址为例。若地址还剩 3 小时有效期，收到首选和有效寿命均为 0 的相应前缀通告，在正常寿命更新分支中，首选寿命可归零，有效寿命却会缩短到 2 小时。若原本只剩 30 分钟，该分支会保留剩余的 30 分钟。地址仍在也不能证明上游还为旧前缀提供回程。

可对照 [RFC 4862](https://www.rfc-editor.org/rfc/rfc4862.html) 第 5.5.3 节、[`addrconf_prefix_rcv_add_addr()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/addrconf.c?h=v6.1.194) 和 [`MIN_VALID_LIFETIME`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/addrconf.h?h=v6.1.194)。首选与弃用状态的观察见[第 34 章](../part03-layer3/34-ipv6-ra-slaac-and-address-selection.md)。

换前缀时要把四个时点对齐。WAN 客户端收到新委派，R 落实新前缀和访问策略，LAN 通告新前缀并弃用旧前缀，终端最终改用新源地址。上游可能已经停止向 R 路由旧前缀，终端却仍把旧地址保留为弃用状态。此时用实际源地址各做一次出站探测，可以区分终端地址选择与上游回程问题。旧前缀已经失效时，RFC 9096 要求按条件用原 A、L 位重新通告零寿命。

### 从上游换前缀到下游连接恢复

设路由器从旧委派 /56 中给 LAN 选了一个 /64。续租后只获准使用一个不同的 /56。LAN 接口的配置、向终端发送的前缀信息、上游返回路径是三份状态。即使路由器已把新的 /64 写入 RA，终端还要收到通告、生成地址并完成适用的地址检查，才能用新源建立连接。通告旧前缀首选寿命为零可使它进入弃用状态，旧地址的有效性还受既有寿命和主机处理规则约束。

若上游不再路由旧委派，已有连接即使还保留旧源地址，也可能收不到应答。面向新连接的恢复与旧连接能否延续应分别判断。用一个新请求确认选中的源前缀，再追一个旧连接的回程，能区分 LAN 的地址选择延迟和上游撤路。相关寿命的主机视角见[第 34 章](../part03-layer3/34-ipv6-ra-slaac-and-address-selection.md)。

## 5. 基础练习

用 Python 3.9 或更新版本离线核对边界。只做内存计算，无需网络权限或清理。

```python
from ipaddress import IPv6Network

delegated = IPv6Network("2001:db8:1200:3400::/56")
links = list(delegated.subnets(new_prefix=64))
assert len(links) == 256
assert str(links[1]) == "2001:db8:1200:3401::/64"
assert str(links[0x20]) == "2001:db8:1200:3420::/64"
assert not links[1].overlaps(links[0x20])
assert str(links[-1]) == "2001:db8:1200:34ff::/64"
```

所有断言均通过。该计算只能核对子网边界。实际抓包要在 WAN 对照 Reply 与续期事件，在 LAN 对照 RA 的前缀信息选项和主机路由。

## 6. 本章小结

地址、前缀、默认路由和 DNS 是四项可分别失败的配置。排查时从服务器回复追到客户端安装结果，再检查下游通告与返回路径。

## 7. TODO

- [ ] 在隔离上游同时记录租约续期、委派前缀变化、LAN 新旧通告与终端地址的时间线。

## 8. 参考资料

- [RFC 2131](https://www.rfc-editor.org/rfc/rfc2131.html) 与 [RFC 2132](https://www.rfc-editor.org/rfc/rfc2132.html) 说明 DHCPv4 流程与选项。[RFC 9915](https://www.rfc-editor.org/rfc/rfc9915.html) 的第 7、21 节覆盖交换参数与选项编码。
- [RFC 7084](https://www.rfc-editor.org/rfc/rfc7084.html)、[RFC 9096](https://www.rfc-editor.org/rfc/rfc9096.html) 和 [RFC 4862](https://www.rfc-editor.org/rfc/rfc4862.html) 分别说明边缘路由器职责、前缀变化和主机自动配址。[Python ipaddress](https://docs.python.org/3.9/library/ipaddress.html) 用于离线计算。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](42-nat-and-hairpin.md) · [下一章](44-dns-and-dnsmasq.md)
