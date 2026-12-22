# 第 45 章 PPP、PPPoE 与 WAN 接入

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：pppd 2.4.9 手册，iproute2 `v6.1.0`，iputils `ping`。
> 实验状态：未验证。

## 1. 概述

WAN 网口已有载波，拨号程序也找到了接入设备，仍然可能没有可用的 IP 路由。以太网上的点对点协议（PPP over Ethernet，PPPoE）先在以太网上建立会话，再在会话内协商点对点协议（PPP）。查故障要先确定最后成功的是哪一步。

## 2. 从以太网到 IP

| 阶段 | 双方交换什么 | 这一阶段能证明什么 |
| --- | --- | --- |
| 发现（Discovery） | 客户端广播 PADI，可收到多个 PADO；PADR 只发给它选中的接入集中器（AC）。成功的 PADS 返回会话 ID | 后续会话由端点 MAC 与会话 ID 识别，此时 PPP 链路参数和 IP 参数尚待协商 |
| 链路建立 | 链路控制协议（LCP）协商最大接收单元（MRU）、是否认证等 | 双方接受了相应的 PPP 链路选项 |
| 认证（如协商需要） | 按选定协议完成身份认证 | 已通过该阶段的接入检查 |
| 网络层配置 | IPv4 控制协议（IPCP）与 IPv6 控制协议（IPv6CP）分别协商 | 分别核对 IPv4 地址、IPv6 接口标识及后续地址配置 |
| 运行与断开 | 传送网络层报文，可由 PPP 终止链路或由 PADT 结束 PPPoE 会话 | 断开后需重新确认地址、路由和上游服务 |

发现帧的 EtherType 为 `0x8863`，会话帧为 `0x8864`。排查时还要记录底层接口、VLAN 和对端 MAC，只看会话 ID 无法区分所有链路。IPv6CP 的接口标识协商没有替 LAN 取得前缀，后续仍要看[第 43 章](43-dhcp-and-prefix-delegation.md)的 PD。

## 3. 1492 从哪里来

按标准以太网可承载 1500 字节负载、PPPoE 头 6 字节和 PPP 协议字段 2 字节计算，IP 包可用 `1500 - 6 - 2 = 1492` 字节。发送方向的最大传输单元（MTU）还要满足对端 MRU 及整条承载路径的限制。

若希望保留 1500 字节 IP MTU，按 [RFC 4638](https://www.rfc-editor.org/rfc/rfc4638.html) 需要双方在发现阶段支持相应的 PPP-Max-Payload 协商，底层还要能承载增加的开销。不能单靠修改 `ppp0` 的 MTU 推断链路满足条件。TCP 最大报文段长度调整也无法修复 UDP 的路径 MTU 问题。

### 3.1 把协商值和实际路径容量分开

若客户端请求 1500，在 PADI 和 PADR 中携带 PPP-Max-Payload。接入集中器支持相应值时，在 PADO 和 PADS 中回显，接着双方按链路能力进行 LCP MRU 协商。1500 字节 IP 包要求以太网承载至少 `1500 + 8 = 1508` 字节负载，沿途若还使用 VLAN，要按承载设备实际允许的带标签帧长核对。

MRU 约束接收方向。客户端发给集中器的数据受集中器的 MRU 限制，反向则受客户端的 MRU 限制。若集中器接收上限为 1492，未分片的 1493 字节 IPv4 包在客户端这一发送方向就超限。转发侧需检查是否产生需要分片的差错以及差错能否返回。IPv6 方向的对应证据是 Packet Too Big。链路两端协商成功后，远端路径仍可能存在更小的 MTU。

### 3.2 为什么重拨后旧的数据帧不能归入新会话

发现阶段先在以太网上寻找接入集中器，客户端选定一个应答者，成功建立后获得会话标识。进入会话阶段，两端按链路上的端点 MAC 和会话标识区分 PPPoE 会话，再按 PPP 协议字段区分链路控制、网络层控制和实际业务。即便同一客户端始终接在同一根线上，重拨也是新的协商过程，需要重新核对地址、对端及 MRU。

因此，重拨后看到发现报文往返只能确定二层发现工作。若随后的链路协商失败，看会话帧有没有抵达选定集中器；若网络层协商已成而 LAN 用户仍失败，再核对新路由及 NAT 所使用的地址。旧连接若依赖旧公网地址，不会随新拨号自动恢复。分层记录会话标识与 IP 元组，才能区分接入已恢复和上层业务已恢复。

## 4. Linux 上分两层观察

`pppd` 和 PPPoE 插件负责用户空间接入与协商。内核的 PPP 通用层提供网络设备，PPPoE 通道处理会话封装。`ppp0` 只是示例名，底层可能是[第 18 章](../part02-layer2/18-vlan-and-qinq.md)的 VLAN 接口。

- 无 PADO 时，先查承载端口、VLAN 和服务选择。已收到 PADS 后反复断开，再分开查 LCP、认证、网络控制协议日志。避免保存明文凭据。
- 协商成功后，查看逻辑接口地址、对端、MTU、默认路由和实际出接口。IP 转发规则若只匹配底层以太网设备，可能匹配不到 `ppp0`。
- 重拨后对比新旧源地址和委派前缀，检查旧 NAT 绑定、策略表与 DNS 上游。LCP 对端应答只能证明相应链路，不能代表远端业务正常。

例如 IPCP 已打开、IPv6CP 尚未打开时，拨号进程可能已经安装 IPv4 默认路由。此时 IPv4 通信成功，IPv6 仍要继续核对 IPv6CP、链路本地通信以及 RA 和 DHCPv6 客户端。若两种网络控制协议都已打开，但只访问大对象时失败，应优先对照实际包长、差错回包和所选出口。

## 5. 内核源码索引

Linux `v6.1.194` 的 [`pppoe.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ppp/pppoe.c?h=v6.1.194) 中，`pppoe_connect()` 设置通道并扣除封装开销，`pppoe_rcv()` 按会话号、源 MAC 和接口索引查找。通用层的发送与通道输入可看 [`ppp_generic.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ppp/ppp_generic.c?h=v6.1.194) 的 `ppp_start_xmit()`、`ppp_input()`。

## 6. 基础实验

在全新[双栈转发实验](../labs/dual-stack-routing/README.md)步骤 A、B 后模拟 1492 的出口限制。确认 `r1` 原 MTU 为 1500，在 R 两侧保留抓包。逐条执行，第二次探测可能返回非零，仍需恢复 MTU。

```sh
sudo ip -n mln-router link set dev r1 mtu 1492
sudo ip netns exec mln-left ping -4 -n -M do -c 1 -W 2 -s 1464 198.51.100.2
sudo ip netns exec mln-left ping -4 -n -M do -c 1 -W 2 -s 1465 198.51.100.2
sudo ip -n mln-router link set dev r1 mtu 1500
sudo ip -n mln-router link show dev r1
```

**预期结果**为无选项的 IPv4 头和 Echo 头共占 28 字节，1464 字节数据恰好通过，多 1 字节时首次可见需要分片的差错。路径缓存会影响重试，见[第 28 章](../part03-layer3/28-fragmentation-pmtu-and-mss.md)。按实验页清理。此处只模拟长度限制，未建立 PPPoE 会话。

## 7. 本章小结

从底层帧确认会话，从 PPP 协商确认网络层参数，最后用实际出口和长度边界验证业务。每一层都可能独立失败。

## 8. TODO

- [ ] 在自有接入集中器上记录发现、双栈协商和重拨过程，核对 MTU 与前缀更新。

## 9. 参考资料

- [RFC 1661](https://www.rfc-editor.org/rfc/rfc1661.html) 说明 PPP 阶段，[RFC 2516](https://www.rfc-editor.org/rfc/rfc2516.html) 与 [RFC 4638](https://www.rfc-editor.org/rfc/rfc4638.html) 说明 PPPoE 发现和负载协商。
- [RFC 1332](https://www.rfc-editor.org/rfc/rfc1332.html)、[RFC 5072](https://www.rfc-editor.org/rfc/rfc5072.html) 分别说明 IPCP 与 IPv6CP。Linux 用户空间选项见 [pppd(8)](https://manpages.debian.org/bookworm/ppp/pppd.8.en.html)，探测见 [ping(8)](https://man7.org/linux/man-pages/man8/ping.8.html)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](44-dns-and-dnsmasq.md) · [下一章](46-multi-wan-and-failover.md)
