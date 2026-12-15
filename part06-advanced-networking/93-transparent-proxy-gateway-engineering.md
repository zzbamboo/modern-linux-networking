# 第 93 章 透明代理网关的安全、性能与故障排查

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`，nftables `v1.0.6`，HAProxy `v3.0.0`。
> 实验状态：未验证。

## 1. 概述

网关升级后，局域网还能浏览网页，部分视频请求却超时。浏览器可能从 HTTP/3 回退到 TCP，也可能复用旧连接。验收必须包含明确的拒绝用例和分协议的成功条件。

## 2. 先列出业务边界

| 用例 | 期望策略 | 最少证据 |
| --- | --- | --- |
| 授权客户端访问测试站点 | 经指定代理 | 接管计数、代理目标与后端来源一致 |
| 访客访问管理服务 | 拒绝 | 有拒绝记录，后端无对应会话 |
| UDP 目的端口 443 | 按产品能力明确代理、直达或拒绝 | 独立 UDP 测试，不能用 TCP 成功代证 |
| 上游或本地监听故障 | 按业务约定拒绝请求或显式降级 | 停机前后对照代理日志与出口抓包 |

限制监听地址和来源，校验实际解析出的目标，避免向不可信来源提供任意转接。控制接口和业务入口分离。日志保留关联编号、阶段和错误类别，过滤认证头、查询参数与私钥。

## 3. 容量从连接生命周期估算

若每条下游 TCP 都独占一条上游 TCP，N 条并发会话约需 `2N` 个连接描述符，另算监听、解析和日志。连接池、复用和 UDP 共享套接字会改变估算。还要检查进程描述符上限、出站源端口、连接跟踪容量、每方向缓冲与慢客户端占用。

在同一时间窗比较 `ss -s`、`ss -tin`、`nft list ruleset` 和接口增量。入口命中而无监听会话，先查[第 87 章](87-transparent-proxy-tproxy.md)的本地路由与输入策略。已有上游会话却迟迟无响应，比较解析、握手、首字节及待写队列。[第 50 章](../part04-linux-router/50-flowtable.md)的快速转发路径会改变部分钩子的可见性，接管策略和卸载资格要一起检查。

## 4. 基础验证

按[透明接入对照实验](../labs/proxy-ingress/README.md)做成功与停止监听两轮。**预期结果**为成功时由 R 回答，停止透明监听后匹配后续拒绝规则，B 的测试服务没有接到该请求。对照入口、成功和拒绝计数后按实验清理。这里验证接管边界，性能基准另见[第 119 章](119-network-benchmarks-and-netem.md)。

## 5. 本章小结

用允许、拒绝和故障三类请求同时验证代理。把连接数、缓冲、握手和应用时延放在同一时间窗内解释。

## 6. TODO

- [ ] 补充双栈负载下的描述符高水位、上游端口占用和旧连接排空时间。

## 7. 参考资料

- 项目与工具 · [`ss.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ss.8?h=v6.1.0)、[nftables v1.0.6 语句手册](https://git.netfilter.org/nftables/tree/doc/statements.txt?h=v1.0.6)、[HAProxy v3.0.0 配置手册](https://github.com/haproxy/haproxy/blob/v3.0.0/doc/configuration.txt)。
- Linux `v6.1.194` · [`Documentation/networking/tproxy.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/tproxy.rst?h=v6.1.194)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](92-proxy-software-architectures.md) · [下一章](94-vpn-topologies-identity-and-keys.md)
