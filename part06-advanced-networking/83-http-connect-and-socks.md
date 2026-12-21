# 第 83 章 HTTP Proxy、CONNECT 与 SOCKS4/5

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：HTTP 按 RFC 9110、9112，SOCKS4/4a 按历史规范，SOCKS5 按 RFC 1928。
> 实验状态：未验证。

## 1. 概述

显式代理必须知道要去哪里。一次 HTTP 请求可以在请求目标中携带完整 URI，一条隧道可在建立时指定主机与端口，数据报中继还可能逐包携带地址。三者的成功条件不同。

## 2. HTTP 中目标的两种写法

以下为两次独立的 HTTP/1.1 请求示意，省略末尾空行。

```http
GET http://app.example.test/info HTTP/1.1
Host: app.example.test
```

```http
CONNECT app.example.test:443 HTTP/1.1
Host: app.example.test:443
```

第一种由代理解析请求并转发，可执行缓存与访问策略。第二种使用主机和显式端口。CONNECT 收到成功的 2xx 响应后，连接切换为双向隧道。此后客户端可与源站开始 TLS。407 表示代理要求认证，目标证书校验失败则发生在另一个阶段。

## 3. SOCKS 协商到哪一步

| 版本 | 目标表达 | 会话能力 |
| --- | --- | --- |
| 4 | IPv4 地址和端口 | TCP CONNECT、BIND |
| 4a | 用约定的 IPv4 字段指示后附域名 | 交给代理端解析 |
| 5 | 地址类型区分 IPv4、域名和 IPv6 | 先选择认证方法，再请求 CONNECT、BIND 或 UDP ASSOCIATE |

SOCKS5 协商成功只确定认证方法，还要完成该方法所需步骤，再读命令应答。对 UDP ASSOCIATE，客户端通过 TCP 控制连接取得中继端点，把带 SOCKS 头的数据报发到该端点。应答中的绑定地址与最终业务目标含义不同。控制连接结束时，相应 UDP 关联也结束。

### 目标相同，失败发生在哪一步

设 `app.example.test` 只由代理侧解析。CONNECT 或使用域名地址类型的 SOCKS5 请求能让代理看到这个名字。若客户端在本机先解析，本地查询失败时代理不会收到目标请求。若本地解析成功且只提交地址，依赖域名的授权规则还需检查目标元数据来源。

| 阶段 | 可见结果 | 接下来查什么 |
| --- | --- | --- |
| 代理认证 | HTTP 407，或 SOCKS5 无可接受的方法 | 双方允许的认证方法与客户端身份 |
| 代理到目标 | CONNECT 非 2xx，或 SOCKS5 `REP` 报错 | 代理看到的目标、解析结果、访问策略及上游建连 |
| 目标应用握手 | CONNECT 已成功，应用 TLS 仍失败 | 客户端实际验证的名称和源站凭据 |
| SOCKS5 数据报路径 | TCP 控制会话已建立，UDP 回显无应答 | 中继绑定地址、数据报目标、客户端源地址和关联寿命 |

SOCKS5 的认证方法选择和数据保密是两个层次，后者取决于实际采用的方法或外层保护。HTTP 代理可把目标主机与端口纳入服务授权。

## 4. 基础验证

在自有隔离 SOCKS5 测试服务上，先让测试客户端用已知 IPv4 地址连接，再改用仅由代理侧解析的测试域名。记录请求的地址类型、代理侧解析和命令应答。**预期结果**为前者携带数值地址，后者携带域名并依赖代理侧解析。若客户端在发出命令前就解析失败，检查其解析模式，见[第 90 章](90-proxy-dns-and-fake-ip.md)。关闭控制连接并停止本次记录，不保存认证字段。

## 5. 本章小结

分开记录代理协商、目标连接与目标应用握手。确认域名在哪里变为地址，并分辨中继端点与业务目标。

## 6. TODO

- [ ] 对照关闭控制连接前后 UDP 关联的生命周期，记录客户端看到的超时和服务端释放事件。

## 7. 参考资料

- 协议规范 · [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.6)、[RFC 9112](https://www.rfc-editor.org/rfc/rfc9112.html#section-3.2)、[RFC 1928](https://www.rfc-editor.org/rfc/rfc1928.html)。
- 项目与工具 · [SOCKS4 协议草案存档](https://www.openssh.com/txt/socks4.protocol)、[SOCKS4a 扩展存档](https://www.openssh.com/txt/socks4a.protocol)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](82-proxy-architecture-and-tls.md) · [下一章](84-encrypted-proxy-protocols.md)
