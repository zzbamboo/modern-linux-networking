# 双栈转发与故障定位实验

> 状态：步骤已编写，未验证。
> 对应章节：[第 24 章](../../part03-layer3/24-ipv4-addressing-and-packet-processing.md)至[第 30 章](../../part03-layer3/30-longest-prefix-match-and-nexthops.md)、[第 34 章](../../part03-layer3/34-ipv6-ra-slaac-and-address-selection.md)、[第 36 章](../../part03-layer3/36-dual-stack-routing-labs-and-troubleshooting.md)。

## 目标

在同一对端和两条链路上分别验证 IPv4 与 IPv6。先记录一次成功往返，再只改变一个条件。通过 R 左右两侧的报文，区分下一跳解析、跳数耗尽、回程缺路和出口 MTU 过小。

## 环境与前置条件

| 项目 | 要求或实际记录 |
| --- | --- |
| 环境与权限 | 自有或授权的隔离 Linux 虚拟机，保留控制台，使用 `sudo` 管理实验命名空间、调整其参数并抓包 |
| 内核 | 目标 Linux 6.1.194，需网络命名空间、Veth、IPv4、IPv6 和包套接字。双栈均启用，允许修改转发参数 |
| 工具 | POSIX Shell、iproute2（参考 `v6.1.0`）、iputils ping、tcpdump、sysctl。使用支持 `-4`、`-6`、`-M do` 的 ping |
| 实际环境 | 未验证。按[第 5 章](../../part01-fundamentals/05-network-lab-environment.md)记录日期、发行版、架构、内核配置及工具版本 |

## 拓扑与资源归属

复用[IPv4 本地交付与单跳转发实验](../ipv4-forwarding/README.md)的两个端点 A、B 和中间路由器 R。两条 Veth 链路为 `a0 ↔ r0` 和 `r1 ↔ b0`。初始 MTU 均为 1500。只配到对侧前缀的静态路由，不接外网，不运行路由通告服务。

| 节点 | 接口 | IPv4 | 本次增加的 IPv6 |
| --- | --- | --- | --- |
| A（`mln-left`） | `a0` | `192.0.2.1/24` | `2001:db8:1::1/64` |
| R（`mln-router`） | `r0` | `192.0.2.254/24` | `2001:db8:1::fe/64` |
| R（`mln-router`） | `r1` | `198.51.100.254/24` | `2001:db8:2::fe/64` |
| B（`mln-right`） | `b0` | `198.51.100.2/24` | `2001:db8:2::2/64` |

## 搭建与操作

### A. 建立双栈路由

先执行[IPv4 实验](../ipv4-forwarding/README.md)搭建部分的步骤 1、2，创建全新拓扑并核对 IPv4 状态。若同名空间已存在或创建失败，停止。以下命令只用于本次成功创建的三个节点。搭建中途失败时按本文末尾的清理办法释放整套拓扑，再从头开始。

```sh
sudo sh -eu <<'DUAL'
ip netns exec mln-router sysctl -w net.ipv6.conf.all.forwarding=1
ip -n mln-left -6 address add 2001:db8:1::1/64 dev a0
ip -n mln-router -6 address add 2001:db8:1::fe/64 dev r0
ip -n mln-router -6 address add 2001:db8:2::fe/64 dev r1
ip -n mln-right -6 address add 2001:db8:2::2/64 dev b0
ip -n mln-left -6 route add 2001:db8:2::/64 via 2001:db8:1::fe dev a0
ip -n mln-right -6 route add 2001:db8:1::/64 via 2001:db8:2::fe dev b0
DUAL
```

在管理终端核对地址。等待重复地址检测完成，四个实验地址都应存在且没有 `tentative`、`dadfailed`。若仍在检测，重复查看。若检测失败，查地址冲突，不继续发包。

```sh
for ns in mln-left mln-router mln-right; do
    sudo ip -n "$ns" -6 address show
    sudo ip -n "$ns" -6 route show
done
sudo ip netns exec mln-router sysctl net.ipv4.ip_forward net.ipv6.conf.all.forwarding
sudo ip netns exec mln-router sysctl net.ipv4.conf.r0.forwarding net.ipv4.conf.r1.forwarding
sudo ip -n mln-router -4 route get 192.0.2.1 from 198.51.100.2 iif r1
sudo ip -n mln-left -6 route get 2001:db8:2::2
sudo ip -n mln-router -6 route get 2001:db8:2::2 from 2001:db8:1::1 iif r0
sudo ip -n mln-right -6 route get 2001:db8:1::1
sudo ip -n mln-router -6 route get 2001:db8:1::1 from 2001:db8:2::2 iif r1
```

**预期结果**为显示的转发参数均为 1。A 的 IPv6 下一跳为左侧的 `::fe`，B 的回程下一跳为右侧的 `::fe`。R 正向选 `r1`、反向选 `r0`。两处 `::fe` 所在前缀不同。查表成功后还要验证数据包能否通过。

### B. 对照新解析与正常往返

分别在两个观察终端启动以下两条命令，等待开始监听。过滤器保留全部 IPv6 包，便于区分邻居发现和 Echo。

```sh
sudo ip netns exec mln-router tcpdump -ni r0 -e -vv -s 0 'arp or icmp or ip6'
```

```sh
sudo ip netns exec mln-router tcpdump -ni r1 -e -vv -s 0 'arp or icmp or ip6'
```

在管理终端定点清除 A 到 R、R 到 B 的动态邻居项，让两段链路都重新解析下一跳。先询问直连的 R，再访问远端 B。保留抓包供后面各步使用。

```sh
sudo ip -n mln-left -4 neigh flush to 192.0.2.254 dev a0
sudo ip -n mln-left -6 neigh flush to 2001:db8:1::fe dev a0
sudo ip -n mln-router -4 neigh flush to 198.51.100.2 dev r1
sudo ip -n mln-router -6 neigh flush to 2001:db8:2::2 dev r1
sudo ip netns exec mln-left ping -4 -n -c 2 -W 2 -t 8 192.0.2.254
sudo ip netns exec mln-left ping -6 -n -c 2 -W 2 -t 8 2001:db8:1::fe
sudo ip netns exec mln-left ping -4 -n -c 2 -W 2 -t 8 198.51.100.2
sudo ip netns exec mln-left ping -6 -n -c 2 -W 2 -t 8 2001:db8:2::2
sudo ip -n mln-left neigh show dev a0
sudo ip -n mln-router neigh show dev r1
```

**预期结果**为左侧首次解析针对 R 的 `r0`，直连请求由 R 回答。A 访问 B 时可以沿用左侧映射，R 在右侧解析 B。发给 B 的同一请求在 `r0` 和 `r1` 上的 IP 地址对相同，二层地址改变，TTL 或 Hop Limit 从 8 降到 7。按地址族、方向、Echo 标识符和序号配对，单独记录回包。若基线不通，先按[第 36 章](../../part03-layer3/36-dual-stack-routing-labs-and-troubleshooting.md)定位。

### C. 让请求在 R 耗尽跳数

以下及后续故障步骤中，部分命令预期返回非零值。逐条执行并保留错误信息，确保继续执行恢复命令。

```sh
sudo ip netns exec mln-left ping -4 -n -c 1 -W 2 -t 1 198.51.100.2
sudo ip netns exec mln-left ping -6 -n -c 1 -W 2 -t 1 2001:db8:2::2
```

**预期结果**为 `r0` 有请求和 R 返回的超时报文，`r1` 没有对应的转发请求。核对差错内引用的原始目的地址。下一步使用正常跳数。

### D. 只撤掉 B 的 IPv6 回程

```sh
sudo ip -n mln-right -6 route del 2001:db8:1::/64 via 2001:db8:2::fe dev b0
sudo ip -n mln-right -6 route get 2001:db8:1::1
sudo ip netns exec mln-left ping -6 -n -c 2 -W 2 2001:db8:2::2
sudo ip netns exec mln-left ping -4 -n -c 2 -W 2 198.51.100.2
```

**预期结果**为 B 查不到返回 A 的 IPv6 路由。R 两侧仍有 IPv6 请求，右侧没有对应的 Echo Reply。需要区分右侧发出与 B 实际收到时，可在另一个终端运行 `sudo ip netns exec mln-right tcpdump -ni b0 -e -vv -s 0 'ip6'`，再发一次 IPv6 请求，得到记录后用 Ctrl+C 停止。IPv4 仍可往返。再在 B 恢复原路由并复测，确认应答重新出现。

```sh
sudo ip -n mln-right -6 route add 2001:db8:1::/64 via 2001:db8:2::fe dev b0
sudo ip -n mln-right -6 route get 2001:db8:1::1
sudo ip netns exec mln-left ping -6 -n -c 2 -W 2 2001:db8:2::2
```

### E. 只把 R 右侧出口降到 1400

先检查 `r1` 原值确为 1500。以下数字均为 Echo 数据字节数。每个地址族先发恰好装下的包，再增加 1 字节。IPv4 使用 `-M do` 设置 DF，两种地址族的 `-M do` 都会遵守发送端已有的路径 MTU 限制。

```sh
sudo ip -n mln-router link show dev r1
sudo ip -n mln-router link set dev r1 mtu 1400
sudo ip netns exec mln-left ping -4 -n -M do -s 1372 -c 1 -W 2 198.51.100.2
sudo ip netns exec mln-left ping -4 -n -M do -s 1373 -c 1 -W 2 198.51.100.2
sudo ip netns exec mln-left ping -6 -n -M do -s 1352 -c 1 -W 2 2001:db8:2::2
sudo ip netns exec mln-left ping -6 -n -M do -s 1353 -c 1 -W 2 2001:db8:2::2
sudo ip -n mln-left -4 route get 198.51.100.2
sudo ip -n mln-left -6 route get 2001:db8:2::2
```

**预期结果**为 1400 字节的 IP 包能通过。首次发送 1401 字节的包时，若 A 尚未得知瓶颈，`r0` 应收到请求并发回 IPv4 需要分片或 ICMPv6 Packet Too Big，报告 MTU 1400。`r1` 不应有该请求。记录 A 查找结果中是否出现 MTU 和有效期。重复测试时，A 可能直接报本地长度错误，此时 `r0` 看不到该请求。

保留两侧抓包，在恢复 MTU 前用相同参数重发一次超限请求。若看到本地长度错误，检查这次是否有新的原请求抵达 R。若仍有线上差错，对照两次差错的引用部分，并核对发送端是否已经学习到较小的路径 MTU。

```sh
sudo ip netns exec mln-left ping -4 -n -M do -s 1373 -c 1 -W 2 198.51.100.2
sudo ip netns exec mln-left ping -6 -n -M do -s 1353 -c 1 -W 2 2001:db8:2::2
```

恢复链路并用小包确认双栈仍可用。恢复接口 MTU 后，A 学到的路径 MTU 可能暂时保留。若需重做首次探测，清理后重建实验。

```sh
sudo ip -n mln-router link set dev r1 mtu 1500
sudo ip -n mln-router link show dev r1
sudo ip netns exec mln-left ping -4 -n -c 2 -W 2 198.51.100.2
sudo ip netns exec mln-left ping -6 -n -c 2 -W 2 2001:db8:2::2
```

## 验证与预期结果

每次只填同一个请求的观察结果。表中是推演，实际抓包另记。若 R 右侧看到请求但看不到应答，可再在 B 的 `b0` 抓包确认送达。

| 条件 | R 左侧收到请求 | R 右侧发出请求 | R 右侧收到应答 | A 收到什么 |
| --- | --- | --- | --- | --- |
| 正常访问 B | 是 | 是 | 是 | B 的 Echo Reply |
| 跳数为 1 | 是 | 否 | 否 | R 的 Time Exceeded |
| B 缺 IPv6 回程，仅看 IPv6 | 是 | 是 | 否 | 等待超时 |
| 首次超过出口 MTU，禁止途中分片 | 是 | 否 | 否 | R 报告长度限制 |
| A 已按路径 MTU 拒绝发送 | 否 | 否 | 否 | 本机错误，无线上应答 |

## 实际结果

未验证。尚无 Linux 运行记录或抓包文件。步骤 A、B 也供[第 34 章](../../part03-layer3/34-ipv6-ra-slaac-and-address-selection.md)的源地址选择对照使用。

## 清理

停止所有观察终端的抓包和其他实验进程。按[IPv4 实验的清理步骤](../ipv4-forwarding/README.md#清理)核实 PID 和归属，删除本次创建的三个命名空间，复查名称消失。IPv6 地址、路由、邻居和转发参数随命名空间释放。

## 参考资料

- [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html)、[RFC 3849](https://www.rfc-editor.org/rfc/rfc3849.html) 的示例地址，[RFC 792](https://www.rfc-editor.org/rfc/rfc792.html)、[RFC 4443](https://www.rfc-editor.org/rfc/rfc4443.html) 的差错报文，[RFC 1191](https://www.rfc-editor.org/rfc/rfc1191.html)、[RFC 8201](https://www.rfc-editor.org/rfc/rfc8201.html) 的路径 MTU 发现。
- iputils Tag `20250605` 的 [ping6_common.c](https://raw.githubusercontent.com/iputils/iputils/20250605/ping/ping6_common.c) 可核对 IPv6 单播跳数和路径 MTU 发现选项。IPv6 首部没有 IPv4 的 DF 位。
- Linux `v6.1.194` 的[IP 参数说明](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/ip-sysctl.rst?h=v6.1.194)，iproute2 `v6.1.0` 的 [ip-route(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0)、[ip-neighbour(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-neighbour.8?h=v6.1.0)，iputils [ping(8)](https://man7.org/linux/man-pages/man8/ping.8.html) 和 [tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html)。

[实验索引](../README.md) · [版本基线](../../docs/version-baseline.md)
