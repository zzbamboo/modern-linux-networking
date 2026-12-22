# 第 81 章 MPLS 与 SRv6 转发基础

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`，SRv6 按 RFC 8754、8986。
> 实验状态：未验证。

## 1. 概述

如果要让一组业务经过指定节点（例如绕开拥塞链路、强制经某防火墙），普通 IP 逐跳选路不够灵活。有两种思路：让每跳按本地标签操作（MPLS），或把若干段的指令编码进 IPv6 地址和扩展头（SRv6）。读包时先找当前有效的转发依据，再判断哪个节点有权改变它。

## 2. 为什么需要源路由与标签转发

- **MPLS**：入口把业务映射到转发等价类（FEC）后压入标签，中间节点只看栈顶标签做交换/弹出/压入。它把「复杂选路」变成「沿途查一张本地表」，适合承载网的流量工程与 VPN。
- **SRv6**：把路径表示为一段段 IPv6 段标识符（SID）列表，源端或控制器决定路径，中间节点只按当前目的地址转发。它复用 IPv6 数据面，无需额外的标签转发协议。

两者共同点是：转发状态必须提前由控制平面建立，数据包只按本地状态处理。

## 3. MPLS 如何实现

每层标签栈项占 4 字节，含 20 位标签、3 位流量类别、1 位栈底标志和 8 位 TTL。入口压入标签，中间节点查栈顶，可交换、弹出或压入多个标签。弹掉一层后要看栈底标志，下面可能还有业务标签。

例如入口压入外层 100、内层 200，下一跳把 100 换成 300，再下一跳弹掉 300 后露出的是 200。标签通常有本地意义，沿途不能仅凭相同数字关联业务。标签分配与路径计算属于控制平面。

## 4. SRv6 如何实现

段标识符（SID）表示端点处要执行的行为，普通 IPv6 中间节点按当前目的地址转发。以带完整段路由头（SRH）的两段路径 S1、S2 为例，源端目的为 S1，段列表下标 1 是 S1、下标 0 是 S2，`Segments Left` 为 1。

S1 执行常规 `End` 行为时，剩余段数减一，用新下标取 S2 写入目的地址，再查下一跳。`End.X` 关联指定邻接，`End.DT6` 在满足终段和载荷条件时解封装并按指定表处理内层 IPv6。路由域边界需要限制哪些报文可以调用本地 SID。

## 5. 条件改变：在中间节点查什么

| 情形 | 当时应查的状态 | 缺项的表现 |
| --- | --- | --- |
| MPLS 入口 | 业务路由如何选标签和下一跳 | 业务没有进入预期标签路径 |
| MPLS 中间节点 | 本机入标签项、栈顶操作及下一跳 | IP 邻接可以正常，指定标签的包仍无处理项 |
| SRv6 中间节点 | 当前外层 IPv6 目的的路由 | 缺少到 S1 的路由时，包还未执行 S1 的行为 |
| SRv6 段端点 | 本地 SID 的行为、参数及头部条件 | S1 可达但未进入预期下一段，需要核对本地行为 |

无 TLV 的 SRH 为 `8 + 2 × 16 = 40` 字节，连同外层 IPv6 基本头共 80 字节。S1 执行 `End` 后，目的和 `Segments Left` 改变，完整 SRH 的长度保留。S2 若为 `End.DT6`，外层可达与指定表中内层 IPv6 可达是两个独立条件。

## 6. 局限

- **依赖控制平面**：标签与 SID 行为都要提前下发，控制平面缺席则数据包无处理项。
- **标签本地意义**：不能仅凭数字跨节点关联业务。
- **编译与配置门槛**：MPLS 需按接口启用标签输入，`net.mpls.platform_labels` 控制平台标签表大小；SRv6 需查 `seg6_enabled` 等接收配置及管理域边界的 SID 访问策略。
- **封装开销**：SRH 与标签栈都逐包占用预算。

## 7. Linux 实现与基础验证

`mpls_forward()` 检查设备是否开放标签输入、解码栈顶并查询标签路由；`seg6_local.c` 分别实现本地 SID 行为。用支持相应功能的隔离节点检查已有状态：

```sh
ip -f mpls route show
ip -6 -d route show table all
```

**预期结果**为标签交换条目能读出入标签与下一步操作，IPv6 输出中区分封装路由 `seg6` 和本地行为 `seg6local`。没有预装条目时只记录缺失，不能据此判断编译选项。本实验未运行。

## 8. 本章小结

MPLS 从栈顶逐跳解释，SRv6 从当前目的与端点行为解释。两者都依赖提前建立的转发状态。

## 9. TODO

- [ ] 为两段路径补一组逐跳抓包，核对栈底、剩余段数和 TTL 或跳数限制。

## 10. 参考资料

- 协议规范 · [RFC 3031](https://www.rfc-editor.org/rfc/rfc3031.html)、[RFC 3032](https://www.rfc-editor.org/rfc/rfc3032.html)、[RFC 5462](https://www.rfc-editor.org/rfc/rfc5462.html)、[RFC 8754](https://www.rfc-editor.org/rfc/rfc8754.html)、[RFC 8986](https://www.rfc-editor.org/rfc/rfc8986.html)。
- 项目与工具 · [`ip-route.8.in`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0)。
- Linux `v6.1.194` · [`net/mpls/af_mpls.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/mpls/af_mpls.c?h=v6.1.194#n358)、[`net/ipv6/seg6_local.c` 的 `End.DT6`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/seg6_local.c?h=v6.1.194#n966)、[`Documentation/networking/mpls-sysctl.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/mpls-sysctl.rst?h=v6.1.194)、[`Documentation/networking/seg6-sysctl.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/seg6-sysctl.rst?h=v6.1.194)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](80-layer2-tunnels-and-overlay.md) · [下一章](82-proxy-architecture-and-tls.md)
