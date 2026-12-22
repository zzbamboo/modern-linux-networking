# 第 95 章 IPsec、IKEv2、Linux XFRM 与 strongSwan

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：strongSwan `5.9.14`，iproute2 `v6.1.0`。
> 实验状态：未验证。

## 1. 概述

两个站点已通过互联网密钥交换协议第二版（IKEv2）完成身份认证，发送内网流量时，加密字节计数却没有变化。排查时要把 IKE 会话、承载业务的子安全关联、内核策略和实际流量选择器对齐——控制面成功不等于数据面在转发。

## 2. 为什么需要区分控制面与数据面

IPsec 用控制面（IKEv2）协商算法与密钥，用数据面（XFRM 里的 SA 与 Policy）保护报文。两者分离的好处是密钥协商可以重协商而不中断已建立的关联，代价是排查时必须同时看「协商出来的范围」和「实际报文的走向」。

## 3. IPsec 保护什么

认证头（AH）提供完整性与来源认证，不加密内容；封装安全载荷（ESP）可按协商提供机密性、完整性等保护。传输模式保护原 IP 头后的相应载荷，隧道模式把原 IP 包整体放入新的外层，存在地址转换时还可能使用 UDP 封装 ESP。

`IKE_SA_INIT` 协商算法、交换密钥材料和随机数；`IKE_AUTH` 核验身份，通常同时建立首个 CHILD_SA；后续可用 `CREATE_CHILD_SA` 新建或更新关联。IPsec 安全关联（SA）有方向，一对收发状态分别记录安全参数索引（SPI）、序号与寿命，重协商期间新旧状态可能同时存在。

## 4. 用户空间如何交给 XFRM

strongSwan 的 `charon` 处理 IKE，`swanctl` 可经 VICI 接口管理它；Linux 的 `kernel-netlink` 插件用 Netlink 安装 XFRM 所需的对象。

| 对象 | 查什么 | 典型偏差 |
| --- | --- | --- |
| Policy | `in`、`out`、`fwd` 方向，源目的选择器与模板 | 实际源地址在协商前缀之外 |
| State | 端点、协议、SPI、模式、有效期和字节数 | 对端仍在使用另一组 SPI |
| 普通路由与过滤 | 出口、地址转换及回程 | 业务未到达对应网关，或解封装后被拒绝 |

在内核中沿 `xfrm_policy_lookup()` 看选择器、沿 `xfrm_state_find()` 看模板需要的状态；策略项存在不保证已经找到可用 SA。

### 正反方向配对核验

假设 A 为 `10.10.0.0/24`、B 为 `10.20.0.0/24`，已协商 ESP 隧道模式。A 发往 B 的业务须先完成内层选路并命中 `out` 策略，按模板找到出站 SA 后封装并依外层路径送出；B 先按外层参数及 SPI 取得入站 SA，认证与解封装后，再按内层字段检查对应策略并送往服务。对回包单独配对 B 的出站 SPI 和 A 的入站 SPI。

| 改变的条件 | 可观察差异 |
| --- | --- |
| A 改用选择器外的源前缀 | 已有 CHILD_SA 仍显示建立，本次报文不会使用该策略匹配的 SA |
| B 解封装后转发受阻 | 可见外层 ESP 及入站状态活动，B 的内网口无预期请求 |
| B 站点没有回程 | B 内网能收到正向业务，反向 SPI 字节没有相应增加 |
| CHILD_SA 正在换钥 | 可同时看到新旧 SPI，应按方向和时间窗配对 |

## 5. 局限

- **选择器与真实源地址易错位**：协商范围之外的源前缀不会命中策略。
- **方向性**：SA 有方向，单向计数停滞往往是对端 SPI 或回程缺失。
- **换钥窗口**：新旧 SPI 同时存在，需按方向和时间窗配对才能判断。

## 6. 基础验证

在已建立站点隧道的隔离网关上，发送一个明确落在选择器内的双向请求，前后只读比较：

```sh
sudo swanctl --list-sas
sudo ip xfrm policy list
sudo ip -s xfrm state list nokeys
```

**预期结果**为协商的流量范围与内核策略对应，相关双向 SA 字节数增加；只有一侧增加时到对端查同一 SPI 和回程。`nokeys` 抑制密钥输出。本实验未运行。

## 7. 本章小结

先确认 CHILD_SA 的选择范围，再按方向配对策略、SPI 和计数。把控制面成功与业务往返分别验收。

## 8. TODO

- [ ] 记录重协商窗口中新旧 SPI 的交叠，并核对单向计数停滞的原因。

## 9. 参考资料

- 协议规范 · [RFC 4301](https://www.rfc-editor.org/rfc/rfc4301.html)、[RFC 4302](https://www.rfc-editor.org/rfc/rfc4302.html)、[RFC 4303](https://www.rfc-editor.org/rfc/rfc4303.html)、[RFC 7296](https://www.rfc-editor.org/rfc/rfc7296.html)、[RFC 3948](https://www.rfc-editor.org/rfc/rfc3948.html)。
- 项目与工具 · [strongSwan 5.9.14 的 charon](https://github.com/strongswan/strongswan/blob/5.9.14/src/charon/charon.c)、[strongSwan 5.9.14 的 swanctl](https://github.com/strongswan/strongswan/blob/5.9.14/src/swanctl/swanctl.8.in)、[strongSwan 5.9.14 的内核 XFRM 接口](https://github.com/strongswan/strongswan/blob/5.9.14/src/libcharon/plugins/kernel_netlink/kernel_netlink_ipsec.c)、[`ip-xfrm.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-xfrm.8?h=v6.1.0)。
- Linux `v6.1.194` · [`net/xfrm/xfrm_policy.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/xfrm/xfrm_policy.c?h=v6.1.194#n2172)、[`net/xfrm/xfrm_state.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/xfrm/xfrm_state.c?h=v6.1.194#n1100)、[`net/xfrm/xfrm_interface_core.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/xfrm/xfrm_interface_core.c?h=v6.1.194)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](94-vpn-topologies-identity-and-keys.md) · [下一章](96-openvpn-and-tls-vpn.md)
