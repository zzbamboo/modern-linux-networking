# 第 102 章 Tailscale 与 Headscale：协调服务、DERP 与子网路由

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Tailscale `v1.78.1`，Headscale `v0.25.1`，在线功能说明另列。
> 实验状态：未验证。

## 1. 概述

客户端能登录，也能访问对端的虚拟地址，却访问不了对端后方的打印机。因为「能登录」解决的是身份，「能访问虚拟地址」解决的是节点互达，而「访问后方打印机」还涉及子网路由与回程。三者的状态由不同组件维护。

## 2. 为什么需要协调服务与数据路径分离

Tailscale 用协调服务（控制平面）登记节点、分发公钥/地址/策略，用 WireGuard 数据平面承载节点间流量，再用 DERP 中继在直连失败时代送数据。分离让控制逻辑集中、数据路径可直连，代价是排查时要逐层确认：控制面登录成功不代表数据面能直连，更不代表后方子网可达。

## 3. 协调服务与数据路径

Tailscale 节点向控制平面登记，取得允许通信的对端、公钥、地址和策略信息；Headscale 提供可自托管的兼容控制服务。部署时逐项核对客户端版本、登录方式、路由审批和中继配置，不能由接口兼容推断所有托管功能等同。

数据侧使用 WireGuard 保护节点间流量。客户端的 `magicsock` 管理 UDP 端点与 DERP 中继路径，双方可经中继交换加密数据，再尝试直接可达的路径。DERP 负责代送，不承担站点内最终路由。

## 4. 节点可达后还差哪一步

| 目标 | 所需额外条件 |
| --- | --- |
| 对端自身服务 | 节点间策略允许，服务监听正确地址，本地防火墙放行 |
| 对端后方的特定网段 | 子网路由器发布，控制面批准，客户端接受路由，网关允许转发并具备回程 |
| 经远端访问默认目的 | 发布并授权出口节点（Exit Node），客户端显式选择，核对双栈默认路由与 DNS |

子网路由常使用源地址转换（SNAT），站点主机看到网关地址，返回简单；保留原地址时要让站点网络知道怎样返回客户端前缀。

### 子网可达性的五个关口

设 A 已能探测子网路由器 B 的虚拟地址。访问 `10.20.0.7` 还会依次经过路由发布、批准、A 接收前缀、访问规则、B 转发与后端回复。单看 `tailscale ping` 的直连或 DERP 输出，只能判断 A 到 B 的节点探测路径。

| 可见证据 | 继续检查 |
| --- | --- |
| A 的系统路由没有目标前缀 | B 的发布、控制端批准以及 Linux A 是否接受 |
| A 已选对应路径，B 的站点接口无请求 | 访问策略、B 的转发设置与防火墙 |
| B 的站点侧能收到请求，无返回 | 后端监听与网关回程，尤其是关闭子网 SNAT 时 |
| 经 DERP 能访问服务而直连失败 | 分别记录已知端点、实际 UDP 可达性和中继状态 |

## 5. 局限

- **直连只描述节点间这一段**：后方服务还需路由、策略与回程。
- **Headscale 只替换协调服务**：中继部署、路由批准、客户端能力取决于版本配置。
- **接口兼容 ≠ 功能等同**：托管与自托管、不同版本的行为差异需用实际状态输出判断。

## 6. 基础验证

在已有隔离网络中令 `peer-b` 为已授权的子网路由器，`10.20.0.7` 为它后方的测试主机。在接受该路由的 Linux 客户端执行：

```sh
tailscale ping --until-direct=false -c 5 peer-b
ip route get 10.20.0.7
```

**预期结果**为第一项可看到节点探测经由的路径，第二项给出系统对业务地址的选路。再访问允许的测试服务并查网关两侧的源地址。探测成功不代表后方服务已授权。本实验未运行。

## 7. 本章小结

把协调登录、节点互达、路由安装和后方主机回程逐段验收。直连与否只描述节点间这一段。

## 8. TODO

- [ ] 对照启用与关闭子网 SNAT 时后端看到的来源和必需的回程路由。

## 9. 参考资料

- 项目与工具 · [Tailscale v1.78.1 的路径管理](https://github.com/tailscale/tailscale/blob/v1.78.1/wgengine/magicsock/magicsock.go)、[Tailscale v1.78.1 的 ping](https://github.com/tailscale/tailscale/blob/v1.78.1/cmd/tailscale/cli/ping.go)、[Tailscale v1.78.1 路由偏好](https://github.com/tailscale/tailscale/blob/v1.78.1/ipn/prefs.go)、[Headscale v0.25.1 项目说明](https://github.com/juanfont/headscale/blob/v0.25.1/README.md)、[Tailscale 连接类型](https://tailscale.com/docs/reference/connection-types)、[Tailscale 子网路由](https://tailscale.com/docs/features/subnet-routers)、[`ip-route.8.in`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0)、[Tailscale v1.78.1 的 DERP 连接管理](https://github.com/tailscale/tailscale/blob/v1.78.1/wgengine/magicsock/derp.go)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](101-p2p-overlay-control-plane.md) · [下一章](103-mesh-vpn-architectures.md)
