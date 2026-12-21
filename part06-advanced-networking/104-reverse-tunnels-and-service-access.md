# 第 104 章 反向隧道与内网服务访问：SSH、FRP 与 rathole

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：OpenSSH Portable `V_9_9_P2`，frp `v0.61.0`，rathole `v0.5.0`。
> 实验状态：未验证。

## 1. 概述

只想让授权运维端访问内网站点的一个测试服务，未必需要发布整个子网。反向隧道允许服务所在侧主动建立到受控汇聚端的连接，再由汇聚端接收被允许的应用请求。

## 2. 两次连接的方向

```text
建立阶段    内网站点代理 → 汇聚端
访问阶段    授权客户端 → 汇聚端监听 → 隧道 → 站点代理 → 内部服务
```

这是逻辑方向，传输实现可以复用已有连接，也可以另建工作连接。入口监听、隧道和内部目标各有独立的失败条件。由站点代理另建后端连接时，后端通常看到站点代理的源地址。需用入口身份和请求记录建立关联。

## 3. 三种实现中的责任边界

| 实现 | 谁建立通道 | 如何约束服务 |
| --- | --- | --- |
| SSH 远程端口转发 | SSH 客户端发起会话，请求服务端监听，连接经通道回到客户端侧访问目标 | `AllowTcpForwarding`、`PermitListen` 和 `GatewayPorts` 影响许可及绑定范围 |
| FRP | `frpc` 连接 `frps`，注册代理，访问到来后将流量交给对应服务 | 分开管理控制连接认证、入口监听和业务访问 |
| rathole | 客户端与服务端配置对应的服务名及令牌 | 服务级令牌与通道传输保护分别设置，另核对应用认证 |

端口映射依赖网关转换状态，反向隧道依赖站点代理保持外连。[第 94 章](94-vpn-topologies-identity-and-keys.md)的站点 VPN 则以可路由前缀为主要交付对象。反向隧道中的服务注册成功不能替代访问者身份校验。

### 访问需同时经过三段授权

设 S 为站点代理，H 是自有汇聚机，H 只允许在回环监听测试服务。S 到 H 的控制会话先通过自身认证，H 再按服务配置接受注册。H 上的授权用户访问入口时，隧道将流量交给 S，S 再独立连接目标。目标可能依赖 S 所在站点的解析和本机防火墙。若汇聚端端口可用而站点目标拒绝连接，问题位于隧道后的调用。

SSH 的 `PermitListen` 与 `GatewayPorts` 可分别约束监听许可和绑定范围。请求远程转发成功时仍应以 H 的实际监听输出及另一测试端的拒绝结果复核。在 FRP 和 rathole 中也要核对控制身份、入口访问与最终服务认证。只发布测试所需端口，并让监测能识别连接来自哪个入口和获准用户。

## 4. 基础验证

在已有授权隔离 SSH 远程转发上，只允许汇聚机回环访问测试端口。用 `ss -ltn` 核对实际绑定，在汇聚机本地发起测试请求，再从同网段另一测试端确认不可访问。关闭自己建立的 SSH 测试会话并复查监听。

**预期结果**为仅本地访问成功，专属会话关闭后监听消失。若端口仍存在，检查是否由其他会话持有或启用了连接复用，不结束归属不明的进程。

## 5. 本章小结

先查谁发起隧道，再查谁能连接入口和访问后端。把控制凭据、服务范围和业务认证分别核验。

## 6. TODO

- [ ] 补充控制连接中断后存量请求与新请求的恢复差异。

## 7. 参考资料

- 项目与工具 · [OpenSSH Portable V_9_9_P2 的 ssh(1)](https://github.com/openssh/openssh-portable/blob/V_9_9_P2/ssh.1)、[OpenSSH Portable V_9_9_P2 的 sshd_config(5)](https://github.com/openssh/openssh-portable/blob/V_9_9_P2/sshd_config.5)、[frp v0.61.0](https://github.com/fatedier/frp/blob/v0.61.0/README.md)、[rathole v0.5.0](https://github.com/rapiz1/rathole/blob/v0.5.0/README.md)、[`ss.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ss.8?h=v6.1.0)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](103-mesh-vpn-architectures.md) · [下一章](105-sd-wan-and-multisite-networking.md)
