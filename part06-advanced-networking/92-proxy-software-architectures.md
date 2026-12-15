# 第 92 章 典型代理软件架构与数据流分析

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：NGINX `release-1.26.2`、HAProxy `v3.0.0`、Squid `SQUID_6_10`、Dante 1.4.4（手册为 1.4.x）、redsocks `release-0.5`、sing-box `v1.10.7`、Mihomo `v1.18.10`、Xray-core `v1.8.24`。
> 实验状态：未验证。

## 1. 概述

选代理软件时，先拿一条具体请求问四件事。流量从哪里进入，目标由谁提供，规则以什么为输入，最后谁建立到上游的连接？下面只比较每个项目的一条代表路径。

## 2. 从入口到上游

| 软件 | 代表路径 | 排查时优先看 |
| --- | --- | --- |
| NGINX | HTTP 位置匹配后，由代理模块构造上游请求 | URI 改写、上游名称、缓冲和响应头 |
| HAProxy | 前端接收，按 TCP 或 HTTP 模式执行规则，选择后端和服务器 | 连接级条件、请求级条件与服务器健康 |
| Squid | 显式 HTTP 代理先判断访问权限，再按缓存和层级策略服务 | 请求是否可缓存，是否形成 CONNECT 隧道 |
| Dante | SOCKS 服务端区分客户端接入与命令授权，再访问目标 | 认证方法、命令、目标与出接口 |
| redsocks | 接受网关重定向的 TCP 连接，转为上游 SOCKS 或 HTTP CONNECT | 原始目的恢复和上游握手 |

一次缓存命中可以没有新上游连接。一条后端长连接也可服务多个顺序请求。拿监听端口的连接数推算后端请求量时，这两类情况都会引入偏差。

## 3. 组合多类入口与出口

- sing-box 的 TUN 入站先做协议栈适配，路由规则可根据入站、域名和网段选择出站。先查目标元数据，再看策略。
- Mihomo 的 `handleTCPConn()` 和 `handleUDPConn()` 分开处理连接与数据报，`preHandleMetadata()` 可恢复域名，`match()` 选择适配器。先确认运行模式是否进入规则分支。
- Xray-core 的 `routedDispatch()` 可以使用指定的出站标签或调用路由选择，再取得处理器执行 `Dispatch()`。先查标签对应关系，再看[第 84 章](84-encrypted-proxy-protocols.md)的协议编码。

## 4. 基础核验

在自有隔离服务上选两条路径，一条为 HTTP 反向代理，一条为 SOCKS5 CONNECT。让它们访问同一测试后端，给请求附上不含身份信息的测试编号。**预期结果**为前者可在代理处关联 HTTP 路径与后端，后者主要关联目标地址和连接，不能要求 SOCKS 层产生 HTTP 状态。结束连接，只清理本次测试记录。

## 5. 本章小结

比较软件时固定同一业务请求，分别看入口语义、能看见的字段、策略执行位置和出站状态。

## 6. TODO

- [ ] 补充相同上游拒绝连接时，各类入口向客户端报告错误的差异。

## 7. 参考资料

- 项目与工具 · [NGINX release-1.26.2 HTTP 上游模块](https://github.com/nginx/nginx/blob/release-1.26.2/src/http/modules/ngx_http_proxy_module.c)、[HAProxy v3.0.0 配置手册](https://github.com/haproxy/haproxy/blob/v3.0.0/doc/configuration.txt)、[Squid SQUID_6_10 配置说明](https://github.com/squid-cache/squid/blob/SQUID_6_10/src/cf.data.pre)、[Dante 1.4.4 发布包索引](https://www.inet.no/dante/download.html)、[Dante 1.4.x 服务端手册](https://www.inet.no/dante/doc/1.4.x/sockd.conf.5.html)、[redsocks release-0.5](https://github.com/darkk/redsocks/blob/release-0.5/README)、[sing-box v1.10.7 的 TUN 入站](https://github.com/SagerNet/sing-box/blob/v1.10.7/docs/configuration/inbound/tun.md)、[sing-box v1.10.7 路由规则](https://github.com/SagerNet/sing-box/blob/v1.10.7/docs/configuration/route/rule.md)、[Mihomo v1.18.10 的流量处理](https://github.com/MetaCubeX/mihomo/blob/v1.18.10/tunnel/tunnel.go)、[Xray-core v1.8.24 分派器](https://github.com/XTLS/Xray-core/blob/v1.8.24/app/dispatcher/default.go)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](91-proxy-routing-chains-and-egress.md) · [下一章](93-transparent-proxy-gateway-engineering.md)
