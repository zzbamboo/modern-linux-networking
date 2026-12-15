# 第 84 章 加密代理协议：Shadowsocks、Trojan 与 VMess/VLESS

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：shadowsocks-rust `v1.21.2`，Trojan `v1.16.0`，Xray-core `v1.8.24`。
> 实验状态：未验证。

## 1. 概述

“支持加密代理”还不足以判断互通性。客户端和服务端必须对请求格式、身份材料、外层传输和数据保护达成一致。这里取三个项目的特定版本作比较，协议名称相同也要核对代际。

## 2. 谁提供机密性与完整性

| 协议与范围 | 代理如何理解请求 | 保护边界 |
| --- | --- | --- |
| Shadowsocks 2022 | 客户端与服务端共享预置密钥，按规范解释请求头与目标 | 使用带关联数据的认证加密（AEAD），TCP 流分块，UDP 有独立报文与会话处理 |
| Trojan | 先建立 TLS，再传认证字段、命令、地址与负载 | 依赖外层 TLS，服务端依据协议字段判断客户端请求 |
| VMess | 所查客户端构造命令头，载荷按选定安全类型编码 | 头部保护与正文处理分开，须核对实际选项 |
| VLESS | 所查版本写入版本、用户标识、附加信息、命令和适用的目标地址 | 这一基础请求格式本身不提供通用载荷加密，需单独核实承载层保护 |

SIP022 要求相应长度的随机预共享密钥，与旧版口令派生模型有区别。shadowsocks-rust 还把 2022 支持列为构建特性。一个二进制能否使用某方法，要查实际构建信息。

## 3. 沿一条请求区分三段

本地应用可用[第 83 章](83-http-connect-and-socks.md)的 SOCKS 把目标交给客户端。客户端重新编码并发送给远端代理，后者解析目标并创建出站连接。若应用自身使用 HTTPS，应用到源站的 TLS 可以继续贯穿这三段。代理间的保护到远端代理为止。

Xray-core 中可比较 VMess 客户端的 `SealVMessAEADHeader` 与 VLESS 的 `EncodeRequestHeader()`。同一核心程序可以装载不同协议处理器，不能从进程名推断线上格式。

## 4. 基础核验

在隔离测试配置的脱敏副本中，按两端分别填写版本、协议代际、凭据类型、传输层、证书身份和 TCP/UDP 能力。再用一个已知目标核对代理认证与上游建连的先后。**预期结果**为能区分外层握手失败、请求未获接受和远端无法连接目标。结束测试后删除本次脱敏副本，不记录密钥、口令摘要或用户标识原文。

## 5. 本章小结

协议请求、传输保护和应用加密各有端点。判断能否互通时要把版本、构建特性和实际协商放在一起。

## 6. TODO

- [ ] 按所选版本补充 TCP 分块与 UDP 会话过期的互通测试记录。

## 7. 参考资料

- 项目与工具 · [Shadowsocks SIP022](https://shadowsocks.org/doc/sip022.html)、[shadowsocks-rust v1.21.2](https://github.com/shadowsocks/shadowsocks-rust/blob/v1.21.2/README.md)、[Trojan v1.16.0 协议](https://github.com/trojan-gfw/trojan/blob/v1.16.0/docs/protocol.md)、[Xray-core v1.8.24 的 VMess 客户端](https://github.com/XTLS/Xray-core/blob/v1.8.24/proxy/vmess/encoding/client.go)、[Xray-core v1.8.24 的 VLESS 编码](https://github.com/XTLS/Xray-core/blob/v1.8.24/proxy/vless/encoding/encoding.go)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](83-http-connect-and-socks.md) · [下一章](85-http2-http3-quic-and-masque.md)
