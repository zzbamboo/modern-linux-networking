# 第 33 章 VRF 与路由域隔离

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已核对 VRF 规则、接口迁移、查表回退及套接字绑定。
> 软件与文档版本：iproute2 `v6.1.0`，Linux `v6.1.194` 的 VRF 文档。
> 实验状态：未验证。

## 1. 概述

两个租户都使用 `192.0.2.0/24`，主机分别通过 `lan0`、`lan1` 接入。仅给出 `192.0.2.9`，无法说明要访问哪一个租户。虚拟路由与转发（Virtual Routing and Forwarding，VRF）让这次查找带上路由域信息。

## 2. 基本概念

Linux 的 VRF 设备是三层主设备（L3 master device，`l3mdev`），与一张路由表关联。成员接口给入流提供路由域线索，本地程序也可把 Socket 绑定到相应 VRF。两个域可以共用同一网络命名空间的进程环境，但解释重叠目的地址时必须知道用了哪个域。下图表示配置归属，实际报文不一定逐层经过图中的每个逻辑设备。

```mermaid
flowchart LR
    A[lan0] --> B[blue]
    B --> C[表 100]
    C --> D[同一前缀经 lan0]
    E[lan1] --> F[red]
    F --> G[表 200]
    G --> H[同一前缀经 lan1]
```

| 隔离手段 | 主要划分对象 | 本例中的边界 |
| --- | --- | --- |
| [VLAN](../part02-layer2/19-vlan-aware-bridge.md) | 二层广播域 | 避免两个租户在二层互相接收广播 |
| VRF | 三层路由域 | 同一网络命名空间中，为重叠前缀提供不同查找上下文 |
| [网络命名空间](../part01-fundamentals/08-network-namespaces.md) | 网络设备、协议栈资源、路由与套接字等 | 可进一步分开两套网络环境，每个环境内仍可有多个 VRF |

## 3. 工作原理

### 3.1 从成员接口找到表号

在新的双栈命名空间中创建第一个 VRF 时，内核通常为 IPv4 和 IPv6 各安装一条优先级为 1000 的 `l3mdev` 规则。同一地址族的多个 VRF 可以共用这条规则。规则根据查找关联的三层主设备取表号。

1. 从 `lan0` 收到包时，查找可以关联到 `blue`。本机程序也可显式指定 `blue`。
2. 按[第 31 章](31-policy-routing-and-fwmark.md)的顺序检查规则。更早的规则若已经给出结果，就不会走到 `l3mdev`。
3. 若走到该规则，`blue` 查表 100，`red` 查表 200。两表都能安装自己的 `192.0.2.0/24`。

接口加入 VRF 时，其本地与直连路由会随接口调整。依赖该接口的其他路由可能被删除，需要在对应表中重建。实验先建立从属关系，再配置地址，避免依赖旧路由。

### 3.2 未命中时会发生什么

若表 100 没有匹配的路由，查询可能继续到后面的规则。例如 `main` 有一条默认路由，原本希望留在 `blue` 内的流量就可能落到公共出口。可在每个域内安装高 `metric` 的 `unreachable default`，让缺少具体路径的目标得到明确失败。真正的默认出口可用更小的度量覆盖它。

这里利用了 `unreachable` 与 `throw` 的不同语义。前者结束查找，后者允许继续。完整隔离还需核对更早的策略规则、二层连接及本机服务的绑定范围。

### 3.3 地址相同的服务如何区分

两个域都可以有 TCP 端口 8080 的监听套接字。若分别绑定 `blue` 和 `red`，来自 `lan0` 的连接可以匹配 `blue` 内的监听，来自 `lan1` 的连接匹配 `red` 内的监听。Linux 默认将未绑定到某个 VRF 的 TCP、UDP 监听限制在默认路由域。若启用相应的 `l3mdev_accept`，默认域的监听可以接受来自其他域的流量。TCP 同时存在匹配的域内监听和默认域监听时，不能依赖某一个监听一定被选中。

程序可逐个为套接字设置 `SO_BINDTODEVICE`。对普通应用，也可使用 iproute2 的 `ip vrf exec blue 命令`，由命令通过 cgroup v2 和 BPF 为后续创建的 IP 套接字关联 VRF。这个操作仍在同一个网络命名空间内，配置失败时要分别检查命令依赖和 VRF 设备本身。

### 3.4 转发到正确租户，为何本机探测却去了别处

设蓝、红两个 VRF 内都有 `192.0.2.9`。从蓝色成员口进来的包已经带有接口上下文，可以在相应路由域查找。运维程序在默认域新建一个未指定 VRF 的 Socket，虽然请求文本写的也是 `192.0.2.9`，它没有继承先前那个转发包的入口身份。默认域可能无路，也可能碰巧有一条通往另一个网段的路由。

判断服务是否正常，应分别给出被测路径的路由域、目的和源地址。在蓝色域发起探测并观察蓝色成员口，再保持目的不变切换到红色域；若远端服务返回不同的应用标识，就能核实同名地址实际抵达了谁。只核对两张表各自有一条 /24，还不足以说明本机发起端与监听端选择了同一隔离域。

## 4. Linux 实现概览

| 要确认的对象 | 检查入口 |
| --- | --- |
| VRF 与表的对应关系 | `ip -d link show type vrf`。再用 `ip link show master blue` 看成员 |
| 哪个规则生效 | 分别看 `ip -4 rule show`、`ip -6 rule show` |
| 已安装的路由与一次查找 | `ip -4 route show vrf blue` 列表，`ip -4 route get 192.0.2.9 vrf blue` 指定此次查询的域 |
| 本地程序使用哪个域 | 程序可用 `SO_BINDTODEVICE` 绑定 VRF 设备。另查 `tcp_l3mdev_accept`、`udp_l3mdev_accept` 对未绑定监听套接字的影响 |

同一命名空间内的 VRF 共享其他网络资源，路由分开不等于服务访问权限分开。抓取转发流量时优先观察实际入、出成员接口。该基线的 VRF 文档特别提醒，仅在 VRF 主设备抓包可能看不到转发包。

## 5. 内核源码索引

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`drivers/net/vrf.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/vrf.c?h=v6.1.194) | `vrf_newlink()`、`vrf_add_fib_rules()` 与 `FIB_RULE_PREF` 说明建域和规则优先级，`do_vrf_add_slave()` 处理成员加入 |
| [`net/core/fib_rules.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/fib_rules.c?h=v6.1.194)、[`net/l3mdev/l3mdev.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/l3mdev/l3mdev.c?h=v6.1.194) | `fib_rule_match()` 的 `l3mdev` 条件，`l3mdev_fib_rule_match()` 按三层主设备取得关联表 |
| [`drivers/net/Kconfig`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/Kconfig?h=v6.1.194) | `CONFIG_NET_VRF` 与三层主设备、多路由表支持的依赖关系 |

## 6. 基础实验

在自有或授权的隔离 Linux 虚拟机中整块运行。目标 Linux 6.1.194，需网络命名空间、VRF、Dummy、IPv4 多路由表、iproute2 与 `sudo` 权限。实验只在临时空间查表，不依赖两个租户实际在线。

```sh
sudo sh -eu <<'VRF'
ns="mln-vrf-$$"
ip netns add "$ns"
trap 'ip netns del "$ns"' EXIT
printf '实验空间 %s\n' "$ns"
in_vrf_lab() { ip -n "$ns" "$@"; }
in_vrf_lab link set lo up
make_domain() {
    in_vrf_lab link add "$1" type vrf table "$2"
    in_vrf_lab link set "$1" up
    in_vrf_lab link add "$3" type dummy
    in_vrf_lab link set "$3" master "$1"
    in_vrf_lab link set "$3" up
    in_vrf_lab -4 address add "$4" dev "$3"
}
make_domain blue 100 lan0 192.0.2.1/24
make_domain red 200 lan1 192.0.2.2/24
in_vrf_lab -4 rule show
for domain in blue red; do
    in_vrf_lab -4 route show vrf "$domain"
    in_vrf_lab -4 route get 192.0.2.9 vrf "$domain"
done

in_vrf_lab link add uplink type dummy
in_vrf_lab link set uplink up
in_vrf_lab -4 address add 198.51.100.1/24 dev uplink
in_vrf_lab -4 route get fibmatch 198.51.100.9 vrf blue

for table in 100 200; do
    in_vrf_lab -4 route add unreachable default metric 4278198272 table "$table"
done
in_vrf_lab -4 route show table 100
if result=$(LC_ALL=C in_vrf_lab -4 route get 198.51.100.9 vrf blue 2>&1); then
    printf '意外查到路由 %s\n' "$result" >&2
    exit 1
fi
printf '%s\n' "$result"
case "$result" in
    *"No route to host"*) ;;
    *) exit 1 ;;
esac
in_vrf_lab -4 route get 192.0.2.9 vrf blue
VRF
```

**预期结果**为两个域各有同样的直连前缀，指定 `blue` 选 `lan0`，指定 `red` 选 `lan1`。域内没有覆盖 `198.51.100.9` 的路由时，查询应回退至 `main`，命中 `198.51.100.0/24 dev uplink`。添加不可达默认路由后，相同的查询应报告不可达，对 `192.0.2.9` 的查询仍命中更具体的域内 `/24`。度量值沿用内核文档示例。

**清理**由退出钩子删除本次成功创建的空间。用 `sudo ip netns list` 确认打印的名称已消失。若被强制中断，先核实残留名称与进程归属，再用 `sudo ip netns del 名称` 仅删除本次资源。验证状态为**未验证**，实际环境和版本待记录。

## 7. 本章小结

判断重叠地址的去向，要同时知道查找所属的 VRF、规则顺序、域内路由以及未命中时的处理办法。

## 8. TODO

- [ ] 在两个有对端的路由域上分别验证监听套接字的绑定范围和成员接口抓包结果。

## 9. 参考资料

- Linux `v6.1.194` [VRF 文档](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/vrf.rst?h=v6.1.194)说明规则、接口迁移、默认路由、应用绑定与抓包限制。
- `ip vrf exec` 的套接字关联方式见 iproute2 `v6.1.0` 的 [ip-vrf(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-vrf.8?h=v6.1.0) 和 [`ip/ipvrf.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/ipvrf.c?h=v6.1.0)。
- iproute2 `v6.1.0` 的 [ip-link(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0)、[`ip/iplink_vrf.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iplink_vrf.c?h=v6.1.0) 和 [ip-route(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0) 说明建域与指定域查找。

2026-12-14 初查，2026-12-21 复核。核对范围见[内核资料](../references/kernel.md)、[协议资料](../references/rfcs.md)和[项目资料](../references/projects.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](32-ecmp-and-path-symmetry.md) · [下一章](34-ipv6-ra-slaac-and-address-selection.md)
