# 第 96 章 OpenVPN 与 TLS VPN 架构

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：OpenVPN `v2.6.12` 与 2.6 系列手册。
> 实验状态：未验证。

## 1. 概述

看到 TLS 握手成功后，为什么仍要单独检查数据通道算法、虚拟网卡和路由？因为 OpenVPN 的 TLS 模式把身份与密钥协商放在控制通道，随后用独立的数据通道格式承载业务——控制通道成功只解决「你是谁」，不保证业务能转发。

## 2. 为什么需要控制通道与数据通道分离

基于 TLS 的 VPN 复用成熟的证书体系做身份认证和密钥协商，业务报文则用一套更精简的数据通道格式承载，以降低逐包开销。分离的好处是认证逻辑与转发逻辑解耦，代价是排查时必须把两者分别核对。

## 3. 从控制通道到内网访问

1. 客户端先按物理网络路由连接服务端。双方按配置核验证书链、服务端角色和预期身份，也可叠加用户认证。
2. 控制通道协商数据保护参数并传递配置。客户端检查哪些地址、路由与解析设置获准采用；`data-ciphers` 的兼容性要和 TLS 自身密码套件分开核对。
3. 业务包按路由进入虚拟网卡，经数据通道保护后送往对端。解密后的包还需进入对端转发或本机服务，反向要有回到客户端地址池的路径。

## 4. Linux 上的几条分支

| 选择 | 可见数据与影响 |
| --- | --- |
| TUN 与 TAP | TUN 提供 IP 包，TAP 提供以太网帧；桥接时还要考虑广播和环路 |
| 外层 UDP 与 TCP | UDP 保留报文边界，TCP 有序交付；内外均为 TCP 时，外层缺口会推迟多个内层流的交付 |
| 常规用户空间与数据通道卸载（DCO） | 常规路径由进程读写虚拟接口并处理数据；符合条件时 DCO 可把数据处理交给内核模块 |

OpenVPN 2.6.12 的 DCO 说明涉及额外的 `ovpn-dco` 模块和功能限制；本书 Linux 6.1.194 基线不预设安装该模块，应以已加载模块、实际日志和接口为依据。

### 两个路由所有者

设服务端的 TUN 接口连接一组客户端，其中客户端 B 后方还有 `10.20.0.0/24`。在常规用户空间多客户端模式，服务端内核需要知道这个前缀指向 VPN 接口，OpenVPN 自己也要用客户端专属的 `iroute` 将前缀指到 B；其他客户端还需要接受到该前缀的路由，B 的 LAN 主机则要能把回包送回 B 或由 B 进行约定的源转换。

| 现象 | 继续观察 |
| --- | --- |
| 能访问服务端虚拟地址，B 的 LAN 仍不通 | 客户端已接受的路由、服务端内部前缀关联、B 的转发和回程 |
| 只有少量控制字节 | TLS 后的数据算法、数据通道是否启用，以及业务是否到达设备 |
| UDP 外层切为 TCP 后，丢包时多个业务流一起停顿 | 外层 TCP 的有序交付缺口与应用端等待时间 |

## 5. 局限

- **内外 TCP 队头阻塞**：外层 TCP 的一个缺口会推迟所有内层流。
- **DCO 依赖额外模块**：不预设安装，CPU 归属与抓包位置随模式变化。
- **前缀归属分散**：内核路由与 `iroute` 是两处，多客户端场景需同时正确。

## 6. 基础验证

已有隔离客户端时，取一个允许的站点地址和当前服务端外层地址，用 `ip route get` 分别查询，结合 `ip -d link show`、协商日志与 `ip -s link`，发送一次站点请求。**预期结果**为业务路由进入 VPN，外层端点仍可经承载网到达。若只有控制流量，先查客户端是否接受路由、服务端是否知道该客户端后方子网。本实验未运行。

## 7. 本章小结

依次核实 TLS 身份、数据算法、虚拟接口和双向路由。数据通道实际运行位置决定应当在哪里测量成本。

## 8. TODO

- [ ] 在相同外层协议和报文尺寸下，记录可用 DCO 环境与常规路径的 CPU 分布。

## 9. 参考资料

- 项目与工具 · [OpenVPN v2.6.12 的 TLS 选项](https://github.com/OpenVPN/openvpn/blob/v2.6.12/doc/man-sections/tls-options.rst)、[OpenVPN v2.6.12 数据通道](https://github.com/OpenVPN/openvpn/blob/v2.6.12/doc/man-sections/protocol-options.rst)、[OpenVPN v2.6.12 的 DCO 说明](https://github.com/OpenVPN/openvpn/blob/v2.6.12/README.dco.md)、[OpenVPN 2.6 手册](https://openvpn.net/community-docs/community-articles/openvpn-2-6-manual/)、[`ip-route.8.in`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0)。
- Linux `v6.1.194` · [`Documentation/networking/tuntap.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/tuntap.rst?h=v6.1.194)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](95-ipsec-ikev2-xfrm-and-strongswan.md) · [下一章](97-wireguard-and-cryptokey-routing.md)
