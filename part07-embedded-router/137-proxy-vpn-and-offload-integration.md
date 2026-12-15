# 第 137 章 代理、VPN 与硬件卸载的集成设计

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Linux `v6.1.194` 的 TPROXY、WireGuard 和 Flowtable，OpenWrt `v24.10.0` 的 firewall4 模板另作对照。
> 实验状态：未验证，未部署组合策略或硬件加速。

## 1. 概述

网关同时承载普通上网、必须经过代理的应用和站点 VPN。若只有一个全局加速开关，工程上最难保证的是每条流在建连、加速、切换出口和服务失效后都遵守同一份访问策略。

## 2. 先画出连接和封装边界

| 业务 | 分开跟踪的对象 | 进入加速前要保留的条件 |
| --- | --- | --- |
| 普通放行的转发 | 正向与回程、NAT 映射、出口 | 已通过准入，限速、审计和撤销仍有效 |
| 终止 TCP 的透明代理 | 客户端到代理的连接、代理新建的上游连接 | 本地交付、代理自身出口选择、禁止重复接管 |
| WireGuard 站点 VPN | 隧道内的业务和到对端的外层 UDP | 允许前缀、加密边界、外层路由与路径 MTU |
| 路由器管理与控制 | 发往本机的访问及本机发起的会话 | 故障期间仍可认证和恢复，避免管理流被业务规则截获 |

[第 87 章](../part06-advanced-networking/87-transparent-proxy-tproxy.md)的 TPROXY 在入口查找本地套接字，配合标记和策略路由交付。若已存在的转发流在更早的流表入口命中，后续接管规则可能看不到这些包。对于强制代理业务，应在允许建流前完成分类，并在代理不可用时执行约定的拒绝策略。

## 3. 分开看内层选择和外层传输

`wg_xmit()` 用内部目的地址查找允许前缀对应的对端。封装后的发送代码把设备的 `fwmark` 用于外层路由查询。即使外层 UDP 能够快速转发，也无法据此推断加解密已卸载。还要确认隧道对端自身的路由不会再次选入隧道，见[第 97 章](../part06-advanced-networking/97-wireguard-and-cryptokey-routing.md)。

产品可以为强制接管、普通转发和本机外层流量分配不同的标记位，明确写入、掩码与恢复位置。连接标记和包标记的关系见[第 41 章](../part04-linux-router/41-conntrack-and-flow-marks.md)。检查实际生成的 `fw4` 模板和规则，不能假定启用流表后会自动理解产品自定义标记。

## 4. 配置变更和基础验证

在[样机实验](../labs/router-validation/README.md)的可选业务组里，先关闭测试组的加速建立基线，再仅允许普通转发参与加速。保留一条旧连接，同时用新连接检查策略变化。将测试目的从允许直达切换到必须接管时，要阻止旧策略继续建流，按实现撤销受影响的流和会话，确认旧路径停止后再开放新路径。

**预期结果**是普通业务可以改变处理位置，强制代理目标仍由代理接收，站点业务在上联只暴露预期的外层流。按预案暂停测试代理时，新请求应失败且没有直达流量。恢复服务、规则和卸载选择，重新验证两类连接。缺少可验证的撤销能力时，该类业务不纳入加速。

## 5. 本章小结

按连接和封装层规定可加速的范围，把策略切换时的旧流处理纳入设计。先验证授权与失败行为，再比较吞吐。

## 6. TODO

- [ ] 在双 WAN 和双栈组合下补测旧 NAT 映射、代理长连接与 VPN 端点迁移。

## 7. 参考资料

- Linux `v6.1.194` · [`net/netfilter/nft_tproxy.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nft_tproxy.c?h=v6.1.194#n21)、[`drivers/net/wireguard/device.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/wireguard/device.c?h=v6.1.194#n136)、[`drivers/net/wireguard/socket.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/wireguard/socket.c?h=v6.1.194#n27)、[`Documentation/networking/nf_flowtable.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/nf_flowtable.rst?h=v6.1.194#n21)。
- firewall4 `18fc0ead` · [规则模板](https://raw.githubusercontent.com/openwrt/firewall4/18fc0ead19faf06b8ce7ec5be84957278e942dfa/root/usr/share/firewall4/templates/ruleset.uc)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](136-hostapd-wpa-supplicant-and-wifi.md) · [下一章](138-configuration-state-and-remote-operations.md)
