# 第 92 章 典型代理软件架构与数据流分析

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：NGINX `release-1.26.2`、HAProxy `v3.0.0`、Squid `SQUID_6_10`、Dante 1.4.4（手册为 1.4.x）、redsocks `release-0.5`、sing-box `v1.10.7`、Mihomo `v1.18.10`、Xray-core `v1.8.24`。
> 实验状态：未验证。

## 1. 概述

选代理软件时，与其逐一背参数，不如拿一条具体请求问四件事：流量从哪里进入、目标由谁提供、规则以什么为输入、最后谁建立到上游的连接。本章只比较每个项目的一条代表路径，建立统一的分析框架。

## 2. 为什么需要一个统一比较框架

代理软件在协议支持、入口方式、可见字段上差异很大，直接对参数会造成混乱。统一的四问框架能撇开配置细节，抓住「数据如何流动」的骨架，便于跨软件定位问题。

## 3. 从入口到上游的代表路径

| 软件 | 代表路径 | 排查时优先看 |
| --- | --- | --- |
| NGINX | HTTP 位置匹配后，由代理模块构造上游请求 | URI 改写、上游名称、缓冲和响应头 |
| HAProxy | 前端接收，按 TCP 或 HTTP 模式执行规则，选择后端和服务器 | 连接级条件、请求级条件与服务器健康 |
| Squid | 显式 HTTP 代理先判断访问权限，再按缓存和层级策略服务 | 请求是否可缓存，是否形成 CONNECT 隧道 |
| Dante | SOCKS 服务端区分客户端接入与命令授权，再访问目标 | 认证方法、命令、目标与出接口 |
| redsocks | 接受网关重定向的 TCP 连接，转为上游 SOCKS 或 HTTP CONNECT | 原始目的恢复和上游握手 |

一次缓存命中可以没有新上游连接；一条后端长连接也可服务多个顺序请求。拿监听端口的连接数推算后端请求量时，这两类情况都会引入偏差。

## 4. 组合多类入口与出口

- sing-box 的 TUN 入站先做协议栈适配，路由规则可根据入站、域名和网段选择出站。
- Mihomo 的 `handleTCPConn()` 和 `handleUDPConn()` 分开处理连接与数据报，`preHandleMetadata()` 可恢复域名，`match()` 选择适配器。
- Xray-core 的 `routedDispatch()` 使用指定的出站标签或调用路由选择，再取得处理器执行 `Dispatch()`，协议编码见[第 84 章](84-encrypted-proxy-protocols.md)。

### 同一后端拒绝连接时各阶段怎样退出

令隔离后端 B 的测试端口停止监听，分别经反向 HTTP 代理、SOCKS5 CONNECT 和透明转接访问。在入口本身正常的前提下，各软件首先成功接收自己的会话，再需要独立建立上游。HTTP 代理可能生成网关类状态，SOCKS5 返回代理命令应答，透明接入通常只能在应用流中关闭、超时或由感知应用协议的实现产生响应。

| 观察项 | HTTP 入口 | SOCKS5 或透明入口 |
| --- | --- | --- |
| 目标从哪里取得 | 请求属性与已配置的上游 | 命令中的目标，或接入接口恢复的原目的 |
| 入口是否先认证 | 按监听和请求策略执行 | SOCKS5 在命令前协商，透明网关通常在接管策略处识别来源 |
| 上游失败时记录 | 后端选择、连接耗时、应用响应 | 目标、命令结果或入站和出站的连接状态 |

## 5. 局限

- **连接数不等于请求量**：缓存命中、长连接复用都会引入偏差。
- **状态语义因层而异**：HTTP 层能产生状态码，SOCKS/透明层通常没有等价物，不能要求 SOCKS 层产生 HTTP 状态。
- **比较需固定同一请求**：否则入口语义、可见字段、策略位置、出站状态不可比。

## 6. 基础核验

在自有隔离服务上选两条路径，一条为 HTTP 反向代理，一条为 SOCKS5 CONNECT，让它们访问同一测试后端，给请求附上不含身份信息的测试编号。**预期结果**为前者可在代理处关联 HTTP 路径与后端，后者主要关联目标地址和连接。本实验未运行。

## 7. 本章小结

比较软件时固定同一业务请求，分别看入口语义、能看见的字段、策略执行位置和出站状态。

## 8. TODO

- [ ] 补充相同上游拒绝连接时，各类入口向客户端报告错误的差异。

## 9. 参考资料

- 项目与工具 · [NGINX release-1.26.2 HTTP 上游模块](https://github.com/nginx/nginx/blob/release-1.26.2/src/http/modules/ngx_http_proxy_module.c)、[HAProxy v3.0.0 配置手册](https://github.com/haproxy/haproxy/blob/v3.0.0/doc/configuration.txt)、[Squid SQUID_6_10 配置说明](https://github.com/squid-cache/squid/blob/SQUID_6_10/src/cf.data.pre)、[Dante 1.4.4 发布包索引](https://www.inet.no/dante/download.html)、[Dante 1.4.x 服务端手册](https://www.inet.no/dante/doc/1.4.x/sockd.conf.5.html)、[redsocks release-0.5](https://github.com/darkk/redsocks/blob/release-0.5/README)、[sing-box v1.10.7 的 TUN 入站](https://github.com/SagerNet/sing-box/blob/v1.10.7/docs/configuration/inbound/tun.md)、[sing-box v1.10.7 路由规则](https://github.com/SagerNet/sing-box/blob/v1.10.7/docs/configuration/route/rule.md)、[Mihomo v1.18.10 的流量处理](https://github.com/MetaCubeX/mihomo/blob/v1.18.10/tunnel/tunnel.go)、[Xray-core v1.8.24 分派器](https://github.com/XTLS/Xray-core/blob/v1.8.24/app/dispatcher/default.go)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](91-proxy-routing-chains-and-egress.md) · [下一章](93-transparent-proxy-gateway-engineering.md)
