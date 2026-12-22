# 第 38 章 IP 转发、回程路径与基础系统配置

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`，sysctl 在线手册。
> 实验状态：未验证。

## 1. 概述

A 能访问 R，R 能访问 B，这两次成功仍缺少一个条件。B 收到源为 A 的请求时，要知道怎样把答复送回 A。以下沿用[第 37 章](37-linux-router-architecture.md)的拓扑，先保留请求的原始源地址。

## 2. 把往返拆成四次查找

| 节点与方向 | 查找的目的 | 预期结果 |
| --- | --- | --- |
| A 发请求 | `198.51.100.2` | 经 `192.0.2.254` |
| R 从 `r0` 收到请求 | `198.51.100.2` | 从 `r1` 直接交付 B |
| B 发应答 | `192.0.2.1` | 经 `198.51.100.254` |
| R 从 `r1` 收到应答 | `192.0.2.1` | 从 `r0` 直接交付 A |

R 自己访问 B 时一般会选右侧地址为源，B 可在直连网段回包。这个测试绕过了第三行真正要验证的远端前缀。真实网络的回程可以经其他路由器，但必须满足沿途的源校验、状态过滤和地址转换约束。

在同一静态拓扑中，可以分别模拟 R 的入站查找和 B 的本机应答查找。以下均为只读命令，需要先建立双栈实验的地址和路由。

```sh
sudo ip -n mln-router -4 route get 198.51.100.2 from 192.0.2.1 iif r0
sudo ip -n mln-right -4 route get 192.0.2.1 from 198.51.100.2
sudo ip -n mln-router -4 route get 192.0.2.1 from 198.51.100.2 iif r1
```

**预期结果**为第一条出 `r1`，第二条经 R 的右侧地址，第三条出 `r0`。去掉 `iif` 会改变 R 上的查询场景。路由查询给出选路结果。防火墙裁决、邻居解析和对端收包需要另查计数与抓包。

## 3. 设置路由器角色

在实验命名空间内先确定转发角色，再设接口例外，最后回读。运行中的 `sysctl` 值与系统启动时加载的配置需分别核对。

| 参数 | 基线下的含义 |
| --- | --- |
| `net.ipv4.ip_forward` | 切换全局 IPv4 转发会联动默认和现有接口的转发设置，还会影响重定向接收设置。改变角色后重新核对接口参数 |
| `net.ipv4.conf.r0.forwarding` | IPv4 单播入站时检查接收接口。应答方向还要看 `r1` |
| `net.ipv6.conf.all.forwarding` | 控制全局 IPv6 转发，并影响接口的主机或路由器行为 |
| `net.ipv6.conf.r1.accept_ra` | 接口启用转发时，值 1 通常不接受路由器通告（RA）。确需从可信上游学习时可在 WAN 设为 2，再查 `accept_ra_defrtr`、通告寿命与实际默认路由 |

实验用静态路由，不依赖 RA。启用 IPv6 转发也不会替 LAN 生成通告，见[第 49 章](49-ipv6-router-and-transition.md)。

## 4. 反向路径检查

IPv4 反向路径过滤（Reverse Path Filtering，RPF）以收到的源地址为目标反查。`rp_filter=1` 在普通单一路径情形要求最佳返回路径的出口与来向相符，`2` 只要求源可经某个接口到达，`0` 关闭该检查。有效设置取 `conf.all` 与接收接口的**较大数值**，所以配置 2 可能把原先的严格检查变成宽松检查。该判断通过以后，仍须单独决定原包去向。

以单路径为例，包从 WAN2 进入，回查源地址时最优路径经 WAN1。严格模式可能拒绝该包。宽松模式只要求存在可用的反向路径，有默认路由时辨别能力有限。先核对[第 31 章](../part03-layer3/31-policy-routing-and-fwmark.md)的选表条件，再制定各入口的源前缀约束。

`src_valid_mark` 决定反查是否带入包标记，也是取全局与接口两值中的较大者。只有当标记已经在查找前设置且反向策略也需要它时，带入才有意义。它不会自动从连接中恢复标记。

对同一个从 WAN2 到达的 IPv4 包，假定普通反查命中 WAN1，且标记 2 所选的表具有经 WAN2 到源地址的单播路由。严格模式下，未带标记的反查会因接口不符而失败。如果在入站查路前设置了标记 2，同时有效 `src_valid_mark` 为 1，反查才可能命中 WAN2 并通过这项检查。真正的目的路由还须能到达 LAN。IPv4 的这组参数只适用于 IPv4，双栈部署还应分别确认 IPv6 入口的源前缀策略。

### 严格源校验与回程路由为什么可能给出不同结果

R 从 wan1 收到源为 S、目的为 LAN 主机的请求。设按本次反查条件去 S 的最佳路由经 wan0，且没有等价路径。严格反向路径检查会发现实际入接口与预期来向不同，包可能在到达转发过滤之前就被丢弃。此时在 wan1 能抓到请求，LAN 侧没有包，放宽转发链中的业务规则也不能修正源校验。

若设计允许非对称路由，要先核对按源地址、标记和表号得到的反查结果，以及接口使用的源校验模式。更改反查条件使来向可接受，只解决了入口这一关；LAN 主机产生应答之后，它自己的默认网关、R 的回程查找和上游状态仍各自决定交付。正向缺包和反向走错出口由不同节点作出决定。

## 5. 内核源码索引

Linux `v6.1.194` 的相关判断分布在不同文件。

- [`devinet.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/devinet.c?h=v6.1.194) 的 `devinet_sysctl_forward()`、`inet_forward_change()` 处理 IPv4 参数变化。[`route.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/route.c?h=v6.1.194) 可查 `IN_DEV_FORWARD`。
- [`fib_frontend.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_frontend.c?h=v6.1.194) 的 `fib_validate_source()` 与 `__fib_validate_source()` 可查源校验模式和反查标记。
- [`ip6_output.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ip6_output.c?h=v6.1.194) 的 `ip6_forward()` 检查全局开关。[`ipv6.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/net/ipv6.h?h=v6.1.194) 的 `ipv6_accept_ra()` 检查接口角色。

## 6. 基础实验

执行[双栈转发实验](../labs/dual-stack-routing/README.md)的 A、B，在 R 回读参数。

```sh
sudo ip netns exec mln-router sysctl net.ipv4.ip_forward net.ipv6.conf.all.forwarding
for scope in all r0 r1; do
    sudo ip netns exec mln-router sysctl "net.ipv4.conf.$scope.forwarding" \
        "net.ipv4.conf.$scope.rp_filter" "net.ipv4.conf.$scope.src_valid_mark"
done
sudo ip netns exec mln-router sysctl net.ipv6.conf.r1.accept_ra
```

再执行该实验步骤 D，只撤销并恢复 B 的 IPv6 回程。**预期结果**为 R 仍能向 B 发出请求，B 无法向 A 发出对应应答，IPv4 仍能往返。若请求在 R 就消失，先查入站条件。恢复后复测并按实验页清理。

## 7. 本章小结

对每个地址族分别确认转发角色、正反向查表与源校验。缺回程时，先定位负责返回该前缀的节点，再决定是否需要[第 42 章](42-nat-and-hairpin.md)的地址转换。

## 8. TODO

- [ ] 在双出口环境记录同一源地址从不同接口进入时，严格校验与带标记反查的差异。

## 9. 参考资料

- Linux `v6.1.194` [IP 参数说明](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/ip-sysctl.rst?h=v6.1.194) 和 [sysctl(8)](https://man7.org/linux/man-pages/man8/sysctl.8.html)。
- [RFC 3704](https://www.rfc-editor.org/rfc/rfc3704.html) 讨论多宿主网络中的入口过滤。[RFC 4861](https://www.rfc-editor.org/rfc/rfc4861.html) 说明 IPv6 默认路由器发现。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](37-linux-router-architecture.md) · [下一章](39-netfilter-packet-path.md)
