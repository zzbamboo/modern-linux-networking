# 第 97 章 WireGuard 协议、Cryptokey Routing 与组网

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Linux 内置 WireGuard，wireguard-tools `v1.0.20210914`。
> 实验状态：未验证。

## 1. 概述

同一块 `wg0` 可以连接多个对端。普通路由只选到这块接口，接下来由哪个公钥对应的对端接收？WireGuard 用密码密钥路由（Cryptokey Routing）把公钥与允许的内层地址前缀关联起来，让「对端是谁」和「它能代表哪些地址」绑定在同一张表里。

## 2. 为什么需要 Cryptokey Routing

传统 VPN 把「路由」和「身份」分开管理，容易出现「路由指向了错误对端」或「对端声明了它不该代表的地址」。WireGuard 把两者合并：每个对端有一个公钥和一组允许前缀，出站按目的地址最长前缀选对端，入站则校验「包内层源地址」必须来自声明该前缀的那个公钥。这让「谁能发什么」内建在数据面，而非依赖外部策略。

## 3. 一张前缀表的两个方向

假设 A 的站点为 `10.10.0.0/24`，B 为 `10.20.0.0/24`。在 A 上将 B 的网段归给 B 的公钥，在 B 上做对称配置，外层端点保存实际可达的 UDP 地址与端口。

| 阶段 | 检查的字段 | 选择 |
| --- | --- | --- |
| A 的 Linux 路由 | 内层目的 `10.20.0.7` | 将包交给 `wg0` |
| A 的 `AllowedIPs` | 内层目的地址的最长前缀 | 选择 B，使用会话密钥保护并发送 |
| B 解密验证后 | 内层源 `10.10.0.8` | 反查该地址应归属的对端，要求与实际发送者一致 |
| B 的 Linux 转发 | 内层目的、接口与过滤策略 | 送入 B 的局域网，另需回程 |

若 A 又把 `10.20.0.7/32` 归给 C，更具体的条目会改变发送选择，也影响从 B 收到以该地址为源的包。`wg` 配置对端与系统路由是两个操作，其他管理工具可以代为安装路由。

## 4. 握手与漫游

协议基于 Noise 握手建立临时会话密钥，数据由 UDP 承载。经认证的报文可更新对端端点信息，适合外层地址变化；持续保活用于维持必要的 NAT 路径，不能补齐缺失的内层路由。

### 端点地址更新不会改写允许前缀

假设 A 从有线切到另一条受控承载网，A 的外层源端点变化。B 收到并认证来自 A 的报文后，可以更新发往 A 的外层端点；但 A 的内层站点前缀仍由已配置的公钥关系约束。Linux `v6.1.194` 接收端在更新端点后还会检查内层来源，所以端点更新和是否接受本次内层来源需要分别观察。

- **最近握手更新，应用无回应**：检查发送路由、接收端源前缀、转发、服务监听与回程。
- **允许前缀正确，握手一直没有出现**：检查外层端点、承载网路由、监听、对端公钥和防火墙。
- **需要全隧道**：可将默认前缀关联到一个对端，同时确保实际 UDP 外层走独立的底层路由，以免递归。

## 5. 局限

- **无内置动态路由**：前缀关系是静态配置，跨站点组网需管理工具代为维护。
- **允许前缀冲突会改变行为**：更具体条目会抢占发送选择，也影响入站校验。
- **保活不补内层路由**：只维持 NAT 路径，缺内层路由仍需单独处理。

## 6. 基础验证

按[双端隧道实验](../labs/site-tunnel/README.md)的 WireGuard 分支建立两端，比较 `wg show wg0 allowed-ips`、`latest-handshakes`、`transfer` 和系统路由。**预期结果**为双向请求触发握手和数据计数；将 B 的接收前缀换成不匹配的地址后，A 仍能选中 B，但请求无法交付。本实验未运行。

## 7. 本章小结

外层端点说明怎样到达对端，公钥说明对端是谁，允许前缀约束它能代表的地址，Linux 路由再决定怎样转交。

## 8. TODO

- [ ] 把两端本地测试地址扩展成两个真实下游命名空间，验证转发过滤和回程。

## 9. 参考资料

- 项目与工具 · [WireGuard 协议](https://www.wireguard.com/protocol/)、[WireGuard 的 Cryptokey Routing](https://www.wireguard.com/)、[WireGuard 工具 v1.0.20210914 的 wg(8)](https://github.com/WireGuard/wireguard-tools/blob/v1.0.20210914/src/man/wg.8)。
- Linux `v6.1.194` · [`drivers/net/wireguard/device.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/wireguard/device.c?h=v6.1.194#n136)、[`drivers/net/wireguard/allowedips.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/wireguard/allowedips.c?h=v6.1.194#n356)、[`drivers/net/wireguard/receive.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/wireguard/receive.c?h=v6.1.194#n404)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](96-openvpn-and-tls-vpn.md) · [下一章](98-nat-behaviors-and-cgnat.md)
