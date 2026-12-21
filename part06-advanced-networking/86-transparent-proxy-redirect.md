# 第 86 章 REDIRECT 透明代理与原始目的地址

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：nftables `v1.0.6`，iproute2 `v6.1.0`。
> 实验状态：未验证。

## 1. 概述

客户端 A 连接服务器 B 的 `198.51.100.2:8080`，中间网关 R 希望由本机程序接收。REDIRECT 把连接的目的改为本机地址和监听端口。此时要同时保留两份信息，分别说明客户端请求了谁、内核实际交给了谁。

## 2. 第一包建立转换关系

沿[第 42 章](../part04-linux-router/42-nat-and-hairpin.md)的有状态目的地址转换（DNAT）理解。来自 A 的首包在 `prerouting` 的 NAT 链命中 `redirect to :18080` 后进入路由查找。若 R 入接口为 `192.0.2.254`，本例交给本机 `192.0.2.254:18080`，还需通过输入过滤并匹配监听。

| 观察点 | 本例看到的目的或对端 |
| --- | --- |
| A 发起连接，R 入接口收到包 | `198.51.100.2:8080` |
| R 接受连接后的 `getsockname()` | `192.0.2.254:18080` |
| 原方向连接跟踪元组 | 仍可关联最初请求的 B 地址和端口 |
| R 代理另行连接 B | 独立的本机输出连接，单独选路和授权 |

连接跟踪保存转换关系，回复按反向关系处理。NAT 规则计数主要反映建立绑定时的匹配，改变规则后要新建连接做对照。

## 3. 恢复目标的限制

`nf_nat_redirect_ipv4()` 在本机输出路径选择回环地址，入站路径取入接口 IPv4 地址列表的首项。入接口没有可供选取的 IPv4 地址时会直接丢弃。IPv6 版本另有地址可用性和作用域检查。

对已接受的 IPv4 TCP 套接字可用 `getsockopt()` 查询 `SO_ORIGINAL_DST`。`getorigdst()` 通过元组查询连接跟踪，限定 TCP 或 SCTP，查询可能因状态消失而失败。IPv6 对应 `IP6T_SO_ORIGINAL_DST`。不能依此接口恢复同一个 UDP 监听器上每个报文的转换前目的，参见[第 87 章](87-transparent-proxy-tproxy.md)。

### 配置变更时比较旧连接和新连接

设 A 的 TCP 连接先命中 REDIRECT，到达 R 的端口 18080。保留这条连接，再修改接管端口。旧连接仍使用原来的 NAT 绑定，直到连接跟踪状态失效。新的五元组会重新走 NAT 规则并选择新的监听。若只在原来的 HTTP 持久连接内刷新，可能看不到本轮配置变化。

在入接口缺少 IPv4 地址的特殊情况下，`nf_nat_redirect_ipv4()` 无法挑出本机目的地址，会直接丢弃。若地址选取成功而此地址上没有监听，连接仍会在输入过滤或 TCP 交付阶段失败。对照入口抓包、连接跟踪和 `ss` 的监听地址，能区分这两类问题。

在实验的单地址接口上，通配 IPv4 监听可接收重定向后的目的。仅绑定 `127.0.0.1:18080` 的监听通常只适合本机输出的回环目的，请按规则的钩子与实际地址分别判断。

## 4. 基础验证

按[透明接入对照实验](../labs/proxy-ingress/README.md)先做直达，再做 REDIRECT。**预期结果**为 A 仍请求 B，R 打印本地地址和原始目的两组不同值，B 没有收到该连接。实验监听器只返回固定文本。移除本轮 NAT 表并关闭监听器。

## 5. 本章小结

在转换前抓包、接受连接后读本地地址、从连接跟踪恢复请求目标。只有明确三处各自的地址语义，才能解释代理看到的差异。

## 6. TODO

- [ ] 加入已建立连接与规则替换的对照，观察新旧连接的 NAT 绑定寿命。

## 7. 参考资料

- 项目与工具 · [nftables v1.0.6 语句手册](https://git.netfilter.org/nftables/tree/doc/statements.txt?h=v1.0.6)、[Python 3.9 socket](https://docs.python.org/3.9/library/socket.html)。
- Linux `v6.1.194` · [`net/netfilter/nf_nat_redirect.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_nat_redirect.c?h=v6.1.194#n50)、[`net/netfilter/nf_conntrack_proto.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_conntrack_proto.c?h=v6.1.194#n258)、[`Documentation/networking/tproxy.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/tproxy.rst?h=v6.1.194)、[`include/uapi/linux/netfilter_ipv4.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/netfilter_ipv4.h?h=v6.1.194#n52)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](85-http2-http3-quic-and-masque.md) · [下一章](87-transparent-proxy-tproxy.md)
