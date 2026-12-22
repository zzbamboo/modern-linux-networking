# 第 9 章 Veth、Dummy 与 Loopback 虚拟设备

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已核对 Veth、Dummy、回环和 IPv4 邻居路径。
> 软件与文档版本：iproute2 `v6.1.0`，在线 veth(4) 手册。
> 实验状态：未验证。

## 1. 概述

给 Dummy 设备配上地址后，本机能够 `ping` 通这个地址。既然 Dummy 会丢弃发给它的包，谁回答了这次请求？

要解释这个现象，先沿用[第 8 章](08-network-namespaces.md)的视角，确定目的地址属于哪个节点，再看路由选了哪个设备。**地址配置在哪个接口上，与本次发送实际使用哪个接口，是两个问题。**

## 2. 基本概念

| 虚拟设备 | 普通发送成功交给设备后，数据去哪里？ | 适用场景 |
| --- | --- | --- |
| 虚拟以太网（Virtual Ethernet，Veth） | 一端成功送出的帧进入另一端的设备接收路径；对端接下来在自己的网络上下文中桥接、本地交付或转发 | 将两个网络节点接成一条链路，也可把一端作为网桥端口 |
| 虚拟占位设备（Dummy） | 驱动记账后释放数据包，没有接收对端 | 承载本机地址、模拟路由出口 |
| 回环设备（Loopback，`lo`） | 送回同一网络命名空间的接收路径 | 本地进程通信、访问本机地址 |

Veth 两端可以放在同一个空间，也可以分别放入不同空间。Dummy 是独立设备。每个网络命名空间各有自己的 `lo`，实验中要显式启用它。

## 3. 工作原理

### 3.1 Veth 的发送端和接收端

在直连实验中，A 经 `mln-a0` 发往 B 的帧，交给 `mln-b0` 后从 B 的接收路径继续处理。A 的发送（TX）对应 B 的接收（RX）。反向通信时，两个端点的角色交换。

两端刚启动时，若 A 没有 B 的 IPv4 邻居项，A 可先发送 ARP 广播。B 从自己的 Veth 端点接收并应答后，A 才能使用 B 的 MAC 发出 IPv4 单播帧。Veth 提供帧的交接，ARP 处理仍由各自空间的协议栈完成。如果把 B 的端点接入网桥，帧到达该端点后还可继续由网桥处理。参见[第 16 章](../part02-layer2/16-linux-bridge.md)与[第 26 章](../part03-layer3/26-arp-ndp-and-neighbors.md)。

| 对 B 端执行的操作 | A 端的预期变化 |
| --- | --- |
| 关闭 `mln-b0` | `mln-a0` 仍存在，管理状态可保持启用，但载波消失 |
| 重新启用 `mln-b0` | 若 A 端也启用，正常情况下双方恢复载波 |
| 删除 `mln-b0` | 成对设备一起注销，A 端也消失 |

状态与删除是两种不同的操作。需要临时模拟断链时用 `down`，不要删掉一端再尝试用 `up` 恢复。基本关系见 [veth(4)](https://man7.org/linux/man-pages/man4/veth.4.html)。

### 3.2 Dummy 的地址与回环路径

假设独立节点只有已启用的 `lo` 和 `d0`，给 Dummy 设备 `d0` 配置 `192.0.2.9/24`。使用默认 IPv4 规则，不绑定发送接口。

```mermaid
flowchart TD
    S["本机发起 IPv4 查找"] --> A["目的 192.0.2.9"]
    S --> B["目的 192.0.2.10"]
    A --> L["命中本地路由"] --> O["经 lo 回到本机协议栈"]
    B --> P["命中直连前缀"] --> D["经 d0 发送，没有对端"]
```

这是普通本机发送的概念图。查 `local` 表时，地址路由关联的设备可以是 `d0`。再用 `route get` 查询本机如何发往该地址，结果却可以是 `local ... dev lo`。前者记录地址归属，后者给出这次输出路径。

发往未配置的 `.10` 时，自动前缀路由仍会选出 `d0`。Dummy 设置了 `IFF_NOARP`，在这个普通 IPv4 场景下，邻居项可以使用 `NUD_NOARP`，发送无需等待外部节点回复 ARP。驱动随后在发送入口记账并释放包。因此，预期看到 Dummy 的发送计数增长，同时 `ping` 等不到应答。对于需要解析邻居的普通 Ethernet 接口，请求还可能在交给驱动之前就因为解析失败而结束。

如果只给 `d0` 配置 `192.0.2.9/32`，在相同的独立命名空间中，仍会为 `.9` 建立本地路由，但不会创建 `192.0.2.0/24` 的直连前缀。此时对 `.10` 的查找预期直接失败，包也不会进入 Dummy 的发送入口。这个对照可区分“选不到出口”和“出口没有接收对端”。

### 3.3 选择虚拟设备决定了能观察到哪种成功

要验证“选路将包交给指定出口”，可让远端前缀指向 Dummy。选择不需要等待邻居解析的测试条件后，出口统计可用来观察本机的发送动作；Dummy 没有接收这份帧的远端协议栈。若目标是验证对端如何根据目的端口分派，必须再提供独立的接收端，Veth 的对端正好提供这一边界。

把测试目标改为验证服务进程的消息定界时，回环就够用，数据可在同一命名空间内经过传输层交付。此时得到的应用响应不能回答物理链路 MTU、外部 VLAN 或相邻节点转发是否正常。三个设备都能出现在路由结果里，决定实验解释力的是数据在设备发送之后由谁接手。

## 4. Linux 实现概览

- 看 Veth 的关联时，先用 `ip -d link show` 确认类型。若显示 `@ifN`，结合对端所在空间的接口索引核对。不同空间可能复用同一数字。
- 看 Dummy 上的本机地址时，同时查 `ip -4 route show table local` 和 `ip -4 route get`。只在 Dummy 抓包可能错过经回环完成的通信。
- 看 `lo` 时，区分回环设备与回环地址。即使目的地址不属于 `127.0.0.0/8`，也可能走 `lo`。在 `lo` 上看到的链路头不能用来推断物理网卡的封装。

若实验要让用户程序直接读取 IP 包或以太网帧，可以改用[第 10 章](10-tun-tap.md)的 TUN/TAP。要把多个 Veth 端点组成交换网络，见[第 16 章](../part02-layer2/16-linux-bridge.md)。

## 5. 内核源码索引

以下均按 Linux 稳定树 `v6.1.194` 核对，限普通虚拟设备路径。

| 入口 | 核对点 |
| --- | --- |
| [`drivers/net/veth.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/veth.c?h=v6.1.194) | `veth_xmit()` 取对端并尝试交付，`veth_open()`、`veth_close()` 处理载波，`veth_dellink()` 处理成对注销 |
| [`drivers/net/dummy.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/dummy.c?h=v6.1.194) | `dummy_xmit()` 更新统计并释放包，设备设置 `IFF_NOARP` |
| [`drivers/net/loopback.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/loopback.c?h=v6.1.194) | `loopback_net_init()` 为命名空间注册回环设备，`loopback_xmit()` 经 `__netif_rx()` 回送 |
| [`net/ipv4/route.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/route.c?h=v6.1.194) | 普通 IPv4 本机输出命中 `RTN_LOCAL` 时选择回环设备，三层主设备场景另有处理 |
| [`net/ipv4/arp.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/arp.c?h=v6.1.194#n223) | `arp_constructor()` 对设置 `IFF_NOARP` 的设备初始化相应邻居状态 |

## 6. 基础实验

Veth 部分复用[基础网络隔离实验的接口状态观察](../labs/network-basics/README.md)。下面单独对比 Dummy 和回环。在自有或授权的 Linux 6.1.194 虚拟机中使用 `sudo`、iproute2 和 iputils，需网络命名空间、IPv4 与 `CONFIG_DUMMY` 支持。整块执行。

```sh
sudo sh -eu <<'DEVICES'
ns="mln-dev-$$"
ip netns add "$ns"
trap 'ip netns del "$ns"' EXIT
printf '实验命名空间 %s\n' "$ns"
ip -n "$ns" link set lo up
ip -n "$ns" link add d0 type dummy
ip -n "$ns" link set d0 up
ip -n "$ns" address add 192.0.2.9/24 dev d0
ip -n "$ns" -4 route show table local
ip -n "$ns" -4 route get 192.0.2.9
ip -n "$ns" -4 route get 192.0.2.10
ip -n "$ns" -s link show dev d0
ip netns exec "$ns" ping -4 -n -c 1 -W 1 192.0.2.9
ip -n "$ns" -s link show dev d0
if ip netns exec "$ns" ping -4 -n -c 1 -W 1 192.0.2.10; then
    echo '出现意外应答，请核对地址与路由。' >&2
    exit 1
fi
ip -n "$ns" -s link show dev d0
DEVICES
```

**预期结果**是 `.9` 由本机回应，无需经 `d0` 发送。对 `.10` 的请求走 `d0`，其 TX 计数预期增加，但没有 Echo 应答。比较三次统计时应考虑后台报文。若 `ping` 报权限或参数错误，这次失败不能用来判断包的去向。

**未验证**。创建成功才登记退出清理，正常退出时自动删除临时空间。用 `sudo ip netns list` 复查，若强制中断，只清理已确认属于本次的残留名称。

## 7. 本章小结

Veth 把包交给对端，Dummy 终止设备发送，Loopback 把包送回本机。能访问 Dummy 的本机地址，验证的是本地交付。要判断流量是否真的经过某个设备，应同时看查找结果和该处的收发证据。

## 8. TODO

- [ ] 在基线环境分别抓取 `lo` 和 `d0` 的 Echo 流量，对照两次查询与发送计数。

## 9. 参考资料

- iproute2 `v6.1.0` 的 [ip-link(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0)、[ip-route(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0)，iputils 的 [ping(8)](https://man7.org/linux/man-pages/man8/ping.8.html)。
- 2026-12-18 补核 Dummy 的邻居与设备发送。源码和手册版本见[内核与系统接口资料](../references/kernel.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](08-network-namespaces.md) · [下一章](10-tun-tap.md)
