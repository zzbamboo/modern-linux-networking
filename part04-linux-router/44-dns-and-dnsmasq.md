# 第 44 章 DNS 服务、缓存与 dnsmasq

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：dnsmasq 2.90，BIND 9.18.32 的 `dig` 手册。
> 实验状态：未验证。

## 1. 概述

A 向 R 查询 `node.test.`，R 转问 B。几秒后再查，A 仍能得到地址，R 的 WAN 口却可能看不到新查询。要判断缓存是否生效，需把客户端、路由器与上游的证据对齐。

## 2. 谁在回答问题

域名系统（DNS）用名称、类型和类标识所问的数据。A 记录保存 IPv4 地址，AAAA 记录保存 IPv6 地址。**承载查询的地址族与记录类型相互独立**，可以通过 IPv6 连接询问 A 记录。

| 角色 | 负责的工作 |
| --- | --- |
| 终端的存根解析器（Stub Resolver） | 按本机策略选择解析服务，应用或系统可能已有缓存 |
| R 上的转发缓存 | 查本地数据和缓存，必要时把问题交给指定上游 |
| 递归解析器 | 可从委派关系逐步找到负责该名称的服务器，也可能再按配置转发 |
| 权威服务器 | 对自己负责的区域提供权威数据 |

本篇用两个 dnsmasq 进程模拟前两段网络交互。B 只按本地配置回答示例名称，实验不搭建完整的公网递归或权威委派体系。

## 3. 冷查询、缓存命中与负缓存

1. **首次查询。** R 没有可用条目，向 B 发起独立查询。将两侧的名称、类型、时刻和 R 的日志对应起来。两段 UDP 源端口和 DNS 事务 ID 不必相等。
2. **重复查询。** 资源记录的生存时间（TTL）限制可缓存时间。在本实验参数下，R 可以直接返回剩余 TTL。查同名的另一种记录时，可能还需要上游查询。
3. **失效后再查。** 若没有预取或提供过期数据等策略，且没有新数据进入缓存，下一次查询需要重新取得记录。客户端自己也可能命中缓存，先确认请求确实到达 R。

名称不存在（NXDOMAIN）与名称存在但没有所问类型（NODATA）含义不同。后者通常返回 `NOERROR` 且没有相应答案。对带区域起始授权记录（SOA）的可缓存否定回答，负缓存时间受 SOA 自身 TTL 与 MINIMUM 字段较小值约束。超时只说明这一次未得到及时答复。

## 4. dnsmasq 的四处配置

| 选项 | 在实验中控制什么 |
| --- | --- |
| `--listen-address` 与 `--bind-interfaces` | 指定本地服务地址并绑定，另由输入策略限制从哪个入口访问 |
| `--no-resolv` 与 `--server` | 避免从宿主解析配置读入上游，只把 R 的请求交给 B |
| `--no-hosts` 与 `--host-record` | 排除共享 hosts 文件的影响，由 B 明确提供 A、AAAA 及正 TTL |
| `--cache-size` 与 `--log-queries` | 控制 R 的缓存容量，记录本地回答、缓存和转发来源 |

网络命名空间仍可能共享配置文件。若 R 的上游配置最终又指向 R 自己，服务即使在监听也无法完成查询。还要允许 DNS 使用 TCP，尤其要检查 UDP 回答截断后的重试。端口 53 只按 UDP 放行会留下缺口。

## 5. 基础实验

执行[软件路由器实验](../labs/linux-router/README.md)步骤 B、C。在 A 上显式指定 R，比较同名同类型的两次 UDP 查询，再切换记录类型和传输协议。先从 R 两侧确认请求是否出现，再核对 TTL 与日志。

**预期结果**为 R 首次转发，正 TTL 内的第二次相同查询可由缓存回答。B 主动访问 R 的 LAN 监听地址应被输入链丢弃，即使该服务仍能正常回答 A。结束后停止两个前台进程，再清理命名空间。

| 现象 | 优先检查 |
| --- | --- |
| R 的左侧没有第二次查询 | 客户端或应用缓存、解析器选择、抓包接口 |
| R 的右侧每次都有同名请求 | 是否同一类型、TTL 是否为零、缓存是否禁用、进程是否重启 |
| UDP 可用而 TCP 失败 | TCP 监听、输入规则、客户端是否真的使用 TCP |
| 域名可解析但服务不可达 | 对返回的具体地址查路由和服务端口，分别验证 IPv4 与 IPv6 |

## 6. 本章小结

用直接指定服务器的查询排除终端解析策略，再用两侧抓包区分本地数据、缓存和转发。解析答案与业务可达性应分别验收。

## 7. TODO

- [ ] 加入带 SOA 的否定回答，对比 NXDOMAIN 与 NODATA 的缓存范围和失效时间。

## 8. 参考资料

- [RFC 9499](https://www.rfc-editor.org/rfc/rfc9499.html)、[RFC 1034](https://www.rfc-editor.org/rfc/rfc1034.html)、[RFC 1035](https://www.rfc-editor.org/rfc/rfc1035.html) 说明角色、缓存和资源记录。[RFC 2308](https://www.rfc-editor.org/rfc/rfc2308.html) 说明负缓存，[RFC 7766](https://www.rfc-editor.org/rfc/rfc7766.html) 说明 DNS 的 TCP 支持。
- [dnsmasq 2.90 手册](https://manpages.debian.org/bookworm/dnsmasq-base/dnsmasq.8.en.html)、[项目在线手册](https://thekelleys.org.uk/dnsmasq/docs/dnsmasq-man.html)与 [BIND 9.18.32 工具手册](https://bind9.readthedocs.io/en/v9.18.32/manpages.html)。测试域名见 [RFC 6761](https://www.rfc-editor.org/rfc/rfc6761.html)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](43-dhcp-and-prefix-delegation.md) · [下一章](45-ppp-and-pppoe.md)
