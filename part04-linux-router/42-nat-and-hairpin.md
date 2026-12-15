# 第 42 章 SNAT、DNAT、Masquerade 与 Hairpin NAT

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：nftables `v1.0.6`，conntrack 1.4.7，BIND 9.18.32 的 `dig` 手册。
> 实验状态：未验证。

## 1. 概述

如果 B 只有直连路由，收到 A 的请求后就缺少去往 `192.0.2.1` 的回程。能管理上游时，可以像[第 38 章](38-ip-forwarding-and-return-paths.md)那样添加返回前缀。若上游只接受 R 的出口地址，另一种办法是让 B 看到的源变成 R。

## 2. 在哪里改写

网络地址转换（Network Address Translation，NAT）可改写地址，涉及传输层复用时还可能改写端口。下表讨论普通转发的有状态 IPv4 NAT。

| 类型 | 常用位置 | 用途 |
| --- | --- | --- |
| 源地址转换（SNAT） | `postrouting` | 出口确定后，把内部源改为指定的外部地址 |
| 地址伪装（Masquerade） | `postrouting` | 按出口选取源地址，适合动态接入。重新取得地址后旧会话可能失效 |
| 目的地址转换（DNAT） | `prerouting` | 把对外地址和端口映射到实际服务，再按改写后的目的查路 |

在有状态 NAT 中，首包为相应方向的改写建立绑定。后续报文使用[第 41 章](41-conntrack-and-flow-marks.md)的连接记录，回包自动做相应的逆向转换。更新 NAT 规则后，原有连接可能还在使用之前的绑定。验证时单独发起新流，并比较 NAT 规则计数与普通转发计数。

## 3. 用两侧抓包还原一次 SNAT

设 A 的 UDP 源端口为 `53002`，转换后使用端口 `p`。即使通常能保留原端口，也应从抓包读取 `p`。

| 抓包位置 | 源 | 目的 |
| --- | --- | --- |
| R 左侧收到请求 | `192.0.2.1:53002` | `198.51.100.2:53` |
| R 右侧发出请求 | `198.51.100.254:p` | `198.51.100.2:53` |
| R 右侧收到应答 | `198.51.100.2:53` | `198.51.100.254:p` |
| R 左侧发出应答 | `198.51.100.2:53` | `192.0.2.1:53002` |

B 只需回复直连的 R，代价是 B 仅凭源地址无法区分内部客户端。R 仍要能把逆向转换后的包送到 A。配置 NAT 也没有授予 `forward` 放行权限。

## 4. 为什么从内网访问对外地址会失败

另设 LAN 内有服务器 S，地址 `192.0.2.20`。R 将 `198.51.100.254:8443` 映射到 S 的 TCP 443。外部客户端访问时，转发链通常看到 S 和 443，可结合原始目的、入接口和 `ct status dnat` 限定授权。

当 A 使用同一个对外地址时，流量从 LAN 进入又从 LAN 发出，称为回流 NAT（Hairpin NAT）。依次检查以下条件。

1. **映射是否匹配 LAN 入口？** 若 DNAT 只匹配 WAN，A 的请求可能仍被交给 R 本机。
2. **转发是否允许同侧进出？** 仅允许 LAN 到 WAN 的规则不会放行去 S 的包。
3. **S 怎样返回？** 只做 DNAT 时 S 看到 A 的真实地址，可能在同一网段直接回复。A 等的是对外地址的应答，却收到 S 的地址，R 也失去了反向改写机会。

可只对这组回流连接额外做 SNAT，源改为 R 的 LAN 地址，让 S 经 R 返回。若能控制内部解析，也可让 A 直接访问 S，前提是内部服务端口、证书和访问策略都匹配。仅更改 DNS 地址不会把 8443 自动改成 443。

## 5. 内核源码索引

Linux `v6.1.194` 的 [`nf_nat_core.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_nat_core.c?h=v6.1.194) 中，`nf_nat_inet_fn()` 检查对应改写是否已初始化，`nf_nat_setup_info()` 建立映射信息，`nf_nat_packet()` 处理报文改写。[`nf_nat_masquerade.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_nat_masquerade.c?h=v6.1.194) 的 `nf_nat_masquerade_ipv4()` 可核对出口地址选择。

## 6. 基础实验

执行[软件路由器实验](../labs/linux-router/README.md)步骤 C、D。先保留 B 的静态回程观察原地址，再撤销回程，最后让新查询命中限定范围的 Masquerade。**预期结果**为未转换时缺路导致超时，转换后 B 可以直连应答。恢复路由、撤销实验 NAT 表并更换源端口复查。按实验页清理。回流案例只作路径推演。

## 7. 本章小结

解释 NAT 时应能逐侧写出请求和答复的地址、端口。回程必须经过持有对应绑定的节点，服务授权还要单独检查。

## 8. TODO

- [ ] 增加同段服务器，分别记录只做 DNAT、补充回流 SNAT 和内部直连时的服务器日志与返回路径。

## 9. 参考资料

- [RFC 3022](https://www.rfc-editor.org/rfc/rfc3022.html) 介绍传统 NAT，[RFC 4787](https://www.rfc-editor.org/rfc/rfc4787.html) 第 6 节定义 UDP 回流行为。上面的 TCP 端口映射是独立的拓扑示例。
- nftables `v1.0.6` [NAT 语句](https://git.netfilter.org/nftables/tree/doc/statements.txt?h=v1.0.6) 和 [BIND 9.18.32 的 dig 手册](https://bind9.readthedocs.io/en/v9.18.32/manpages.html)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](41-conntrack-and-flow-marks.md) · [下一章](43-dhcp-and-prefix-delegation.md)
