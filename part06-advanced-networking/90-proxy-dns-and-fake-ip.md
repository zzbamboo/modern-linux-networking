# 第 90 章 代理 DNS、加密解析与 Fake-IP

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：sing-box `v1.10.7`，Mihomo `v1.18.10`，BIND 9.18.32 的 `dig`。
> 实验状态：未验证。

## 1. 概述

同一个名称在办公室返回内网地址，在外部解析器返回另一个地址。连接走了预期出口，解析却使用了另一个站点的视图，仍可能访问错误的服务。把查询路径和业务路径画成两条独立的线。

## 2. 先确定由谁解析

显式代理收到域名时可交给远端解析。客户端若先解析再提交数字地址，代理只有地址信息。分域解析（Split DNS）按命名空间选择上游，例如 `corp.example.test` 交给站点解析器，其他名称按公共策略处理。缓存键也要尊重视图边界。

| 加密解析 | 承载方式 | 设计时要核对 |
| --- | --- | --- |
| DoT | DNS over TLS，通常走 TCP | 解析器身份和长连接复用 |
| DoH | DNS over HTTPS | 请求 URI、HTTP 代理关系与缓存语义 |
| DoQ | DNS over QUIC | UDP 可达性、QUIC 连接和流 |

加密保护的是客户端到所选解析器这一段。若解析器名称本身需要经尚未建立的代理解析，会形成启动依赖。检查引导地址、证书名称和失败时是否允许改用其他解析器。

## 3. Fake-IP 让地址成为查表线索

真实地址模式返回实际 A 或 AAAA 记录，多域名共用地址时难以唯一反查。合成地址（Fake-IP）模式先分配占位地址并保存与名称的映射。客户端访问占位地址时，流量必须回到能读取同一映射的入口，代理才能按名称选路并取得实际目标。

sing-box 在所查版本提供两族地址池配置。Mihomo 的 `preHandleMetadata()` 尝试从目的地址恢复名称，地址属于合成池却找不到记录时可报错。分配前检查与站点前缀是否重叠。客户端 DNS 缓存、代理映射和既有连接各有寿命。

## 4. 基础验证

在隔离测试域用 `dig app.example.test A` 和 `dig app.example.test AAAA` 记录回答与 TTL。保留客户端缓存，使用新连接检查代理记录中的名称、实际解析上游和出口。**预期结果**为启用合成回答的地址族能通过映射恢复名称，出站不会把占位地址直接交给公网。结束连接，待测试记录过期，保留共享缓存。

## 5. 本章小结

排查时记录查询者、解析视图、客户端得到的地址和代理实际连接的目标。单看其中一处无法证明分流正确。

## 6. TODO

- [ ] 对照映射持久化开关，验证代理重启后客户端仍持有旧回答时的行为。

## 7. 参考资料

- 协议规范 · [RFC 7858](https://www.rfc-editor.org/rfc/rfc7858.html)、[RFC 8484](https://www.rfc-editor.org/rfc/rfc8484.html)、[RFC 9250](https://www.rfc-editor.org/rfc/rfc9250.html)。
- 项目与工具 · [sing-box v1.10.7 的 FakeIP](https://github.com/SagerNet/sing-box/blob/v1.10.7/docs/configuration/dns/fakeip.md)、[Mihomo v1.18.10 的流量处理](https://github.com/MetaCubeX/mihomo/blob/v1.18.10/tunnel/tunnel.go)、[BIND 9.18.32 工具手册](https://bind9.readthedocs.io/en/v9.18.32/manpages.html)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](89-tun-proxy-and-userspace-stacks.md) · [下一章](91-proxy-routing-chains-and-egress.md)
