# 第 132 章 代理、VPN 与硬件卸载的集成设计

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Linux `v6.1.194` 的 TPROXY、WireGuard 和 Flowtable。
> 实验状态：未验证，未部署组合策略或硬件加速。

## 1. 概述

网关同时承载普通上网、必须经过代理的应用和站点 VPN。若只有一个全局加速开关，工程上最难保证的是每条流在建连、加速、切换出口和服务失效后都遵守同一份访问策略。本章看如何把「可加速范围」按连接和封装边界划清楚。

## 2. 定位与设计目标

集成设计的核心不是「让所有流都跑得快」，而是让「必须走主机的流」（代理、VPN 加解密、管理面）和「可以卸载的流」（普通转发）互不干扰，且在策略切换时旧流能正确撤销。设计目标是先保证授权与失败行为正确，再谈吞吐。

## 3. 软硬件分工与数据路径

| 业务 | 分开跟踪的对象 | 进入加速前要保留的条件 |
| --- | --- | --- |
| 普通放行的转发 | 正向与回程、NAT 映射、出口 | 已通过准入，限速、审计和撤销仍有效 |
| 终止 TCP 的透明代理 | 客户端到代理的连接、代理新建的上游连接 | 本地交付、代理自身出口选择、禁止重复接管 |
| WireGuard 站点 VPN | 隧道内的业务和到对端的外层 UDP | 允许前缀、加密边界、外层路由与路径 MTU |
| 路由器管理与控制 | 发往本机的访问及本机发起的会话 | 故障期间仍可认证和恢复，避免管理流被业务规则截获 |

### 分开看内层选择和外层传输

`wg_xmit()` 用内部目的地址查找允许前缀对应的对端；封装后的发送代码把设备的 `fwmark` 用于外层路由查询。即使外层 UDP 能够快速转发，也无法据此推断加解密已卸载——还要确认隧道对端自身的路由不会再次选入隧道，见[第 97 章](../part06-advanced-networking/97-wireguard-and-cryptokey-routing.md)。

产品可以为强制接管、普通转发和本机外层流量分配不同的标记位，明确写入、掩码与恢复位置；连接标记和包标记的关系见[第 41 章](../part04-linux-router/41-conntrack-and-flow-marks.md)。

## 4. 关键状态与生命周期

最关键的边界是「流表命中会绕过后续钩子」：[第 87 章](../part06-advanced-networking/87-transparent-proxy-tproxy.md)的 TPROXY 在入口查找本地套接字，若已存在的转发流在更早的流表入口命中，后续接管规则可能看不到这些包。对于强制代理业务，应在允许建流前完成分类，并在代理不可用时执行约定的拒绝策略。

### 让策略在切换期间继续生效

假设某目的从普通转发改为必须经过代理：准备阶段应能阻止旧策略继续准入，并撤销仍可能转发的快路径项。在确认旧项失效前，单凭更新入口处的代理规则无法保证已卸载报文进入主机。

## 5. 观测、调试与验证入口

提交后用三种样本验收：普通业务仍可按授权转发，新的代理请求通过本地套接字交付，旧的直连会话结束或被阻断。再暂停专用测试代理，检查新请求失败期间上联无直达请求。在端点、代理与上联同步采样，记录旧路径最后一次交付和新路径首次成功的时刻。

## 6. 边界与失败模式

- **TPROXY 被流表早命中绕过**：强制代理的流必须在下发快路径前完成分类。
- **旧流无法撤销**：若平台无法证实旧流撤销，应从设计上让可能改变授权的业务退出加速。
- **加解密未卸载**：外层 UDP 快速转发不等于 VPN 加解密已卸载。
- **管理面被业务规则截获**：管理流要独立认证与恢复路径。

## 7. 配置变更和基础验证

在[样机实验](../labs/router-validation/README.md)的可选业务组里，先关闭测试组的加速建立基线，再仅允许普通转发参与加速。对照同一目的的旧会话和新连接，在端点、代理与上联同步采样，记录旧路径最后一次交付和新路径首次成功的时刻。

**预期结果**是普通业务可以改变处理位置，强制代理目标仍由代理接收，站点业务在上联只出现预期的外层报文。本实验未验证。

## 8. 本章小结

按连接和封装层规定可加速的范围，把策略切换时的旧流处理纳入设计。先验证授权与失败行为，再比较吞吐。

## 9. TODO

- [ ] 在双 WAN 和双栈组合下补测旧 NAT 映射、代理长连接与 VPN 端点迁移。

## 10. 参考资料

- Linux `v6.1.194` · [`net/netfilter/nft_tproxy.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nft_tproxy.c?h=v6.1.194#n21)、[`drivers/net/wireguard/device.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/wireguard/device.c?h=v6.1.194#n136)、[`drivers/net/wireguard/socket.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/wireguard/socket.c?h=v6.1.194#n27)、[`Documentation/networking/nf_flowtable.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/nf_flowtable.rst?h=v6.1.194#n21)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](131-hostapd-wpa-supplicant-and-wifi.md) · [下一章](133-configuration-state-and-remote-operations.md)
