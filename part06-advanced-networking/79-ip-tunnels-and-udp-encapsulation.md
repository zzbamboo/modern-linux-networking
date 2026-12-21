# 第 79 章 Linux IP 隧道与 UDP 封装

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`。
> 实验状态：未验证。

## 1. 概述

两端都能互相发送普通 IPv4 包，启用隧道后为何收不到内层请求？接收方还要知道交给哪个解封装处理器，以及如何用外层地址、可选键等信息找到对应的隧道。

## 2. 外层如何指认载荷

| 方式 | 典型外层 IPv4 协议号 | 载荷与识别条件 |
| --- | --- | --- |
| IPIP | 4 | 直接携带 IPv4，基本形式只增加一个 IP 头 |
| 简单过渡机制（SIT） | 41 | 典型用途是在 IPv4 上携带 IPv6 |
| 通用路由封装（GRE） | 47 | GRE 协议类型说明内层，按需加校验和、键或序号 |
| UDP 封装 | 17 | 先按 UDP 接收端口等信息分派，再解释内部协议 |

GRE 的键可帮助区分逻辑隧道，不能提供身份认证或机密性。需要对数据提供密码保护时，另看[第 95 章](95-ipsec-ikev2-xfrm-and-strongswan.md)和[第 97 章](97-wireguard-and-cryptokey-routing.md)。

## 3. UDP 端口与隧道设备分工

Foo-over-UDP（FOU）把原协议载荷直接放进 UDP。接收端预先将端口与协议号关联，例如 47 表示按 GRE 解释。通用 UDP 封装（GUE）的常规头可携带协议标识与附加信息。UDP 源端口可以为等价多路径散列提供变化，效果取决于中间设备使用哪些字段。

Linux 的 `ip fou` 管理接收端口，隧道的发送封装参数由设备配置。只配置一端的发送参数无法建立反向接收状态。查看 `fou_udp_recv()` 和 `gue_udp_recv()` 时可比较协议号从哪里取得。后续的隧道设备匹配可依赖本地与远端地址，并考虑绑定的底层设备。

### 外层到达后的两次分派

在固定端点 IPIP 中，B 收到发往本地的外层 IPv4，协议号 4 将包交给对应处理器。若 B 的 `remote` 误填为 B 自己，包仍可到达物理口，却不会进入预期的固定端点设备。Linux `v6.1.194` 的 `ip_tunnel_lookup()` 还包含通配与回退，因此要查实际接收设备。

若改为 GRE over FOU，承载网先交付 UDP，接收端依照预设端口的协议号交给 GRE，再按内层协议类型及端点、可选键选择设备。收到 UDP 后 GRE 键仍可能不匹配。用 `ip fou show` 核对接收端口及其命名空间，用 `ip -d link show` 核对端点、键、底层绑定和发送封装。两端收发设置都要查，得到内层抓包才说明该方向的链条走完。

## 4. 基础验证

先用[双端隧道实验](../labs/site-tunnel/README.md)的 IPIP 分支。检查 `ip -d link` 显示的端点，在 R 上按协议号 4 观察外层，并与 A 的隧道接口对照。**预期结果**为 R 只按外层地址转发，内层 Echo 请求在 B 解封装后本地交付。

若 R 看见请求而 B 的隧道接收计数不增加，依次查 B 的底层接收、协议许可、端点方向和隧道状态。完成后清理实验拓扑。这个对照未覆盖 FOU 和 GUE。

## 5. 本章小结

先识别外层分派条件，再看隧道匹配和内层路由。UDP 端口配置与逻辑隧道配置各有独立状态。

## 6. TODO

- [ ] 在同一承载网比较直接 GRE 与 GRE over FOU 的首部长度和接收计数。

## 7. 参考资料

- 协议规范 · [RFC 2003](https://www.rfc-editor.org/rfc/rfc2003.html)、[RFC 2784](https://www.rfc-editor.org/rfc/rfc2784.html)、[RFC 2890](https://www.rfc-editor.org/rfc/rfc2890.html)、[RFC 4213](https://www.rfc-editor.org/rfc/rfc4213.html)。
- 项目与工具 · [`ip-tunnel.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-tunnel.8?h=v6.1.0)、[`ip-fou.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-fou.8?h=v6.1.0)、[`ip-link.8.in`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0)。
- Linux `v6.1.194` · [`net/ipv4/ip_tunnel.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_tunnel.c?h=v6.1.194#n84)、[`net/ipv4/fou_core.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fou_core.c?h=v6.1.194#n73)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](78-overlay-underlay-and-tunnel-forwarding.md) · [下一章](80-layer2-tunnels-and-overlay.md)
