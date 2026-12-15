# 第 103 章 Mesh VPN 架构比较：ZeroTier、Nebula、NetBird 与 EasyTier

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：ZeroTier One `1.14.2`，Nebula `v1.9.5`，NetBird `v0.35.0`，EasyTier `v2.2.4`。
> 实验状态：未验证。

## 1. 概述

网状 VPN（Mesh VPN）描述的是节点间可形成多条连接。管理可以集中，数据仍可直连。选择方案时，先问应用需要以太网语义还是 IP 可达，再问谁能批准成员、谁协助发现，以及直连失败后由谁承担带宽。

## 2. 对齐同一组问题

| 项目 | 身份与组织 | 发现、数据路径与路由 |
| --- | --- | --- |
| ZeroTier | 节点地址与虚拟网络 ID 分开，控制器管理网络成员和配置 | 底层点对点网络 VL1 上模拟以太网 VL2，可直连或中继。要评估广播和桥接边界 |
| Nebula | 证书绑定节点名称、虚拟 IP 和组，节点按证书组实施防火墙规则 | Lighthouse 协助查找端点，IP 流量可直达，按配置使用 relay。发现节点和转发节点职责可分开 |
| NetBird | 管理服务维护节点、地址与策略 | 信令服务交换候选，客户端管理 WireGuard 隧道。该版项目说明列出 ICE 与中继回退 |
| EasyTier | 可通过已知节点加入，所查版本的共享节点模式使用网络名和网络密钥区分网络 | 节点间发现、UDP 穿越和多路径选择，可由子网代理发布可达网段 |

这些项目的虚拟地址都可能稳定于一次物理切网，但对用户、设备和前缀的授权粒度不同。使用共享网络凭据时，要单独设计丢失一台设备后的轮换范围。不能把[第 97 章](97-wireguard-and-cryptokey-routing.md)的 `AllowedIPs` 配置模型直接套给每个项目。

## 3. 把选型落到一条业务

若应用依赖同一广播域里的以太网发现，先验收虚拟二层是否真正转发所需帧。只访问几个站点的 HTTPS 服务时，可优先验证三层路由、分域 DNS 和资源授权。中继占比高的环境还要核算中继带宽、地域、连接数和故障域。

## 4. 基础核验

在候选产品各自独立的授权测试网中，用同一对节点和一个后端。依次记录新节点获准后的首次访问、切换接入链路后的恢复、撤销成员后的新连接。**预期结果**为每轮都能指出身份依据、实际数据路径和执行拒绝的位置。撤销测试成员并清理其前缀和测试凭据。没有实测数据时不做性能排名。

## 5. 本章小结

按网络语义、身份模型、发现依赖和回退成本比较 Mesh。控制面集中程度无法单独预测业务经过哪台机器。

## 6. TODO

- [ ] 为四个版本补齐相同负载下的中继占用、首次建连和撤销生效记录。

## 7. 参考资料

- 项目与工具 · [ZeroTier One 1.14.2](https://github.com/zerotier/ZeroTierOne/blob/1.14.2/README.md)、[ZeroTier 协议说明](https://docs.zerotier.com/protocol/)、[Nebula v1.9.5](https://github.com/slackhq/nebula/blob/v1.9.5/README.md)、[Nebula v1.9.5 示例说明](https://github.com/slackhq/nebula/blob/v1.9.5/examples/config.yml)、[NetBird v0.35.0](https://github.com/netbirdio/netbird/blob/v0.35.0/README.md)、[EasyTier v2.2.4](https://github.com/EasyTier/EasyTier/blob/v2.2.4/README.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](102-tailscale-and-headscale.md) · [下一章](104-reverse-tunnels-and-service-access.md)
