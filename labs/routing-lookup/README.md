# IPv4 路由查找实验

> 状态：步骤已编写，未验证。
> 对应章节：[第 29 章](../../part03-layer3/29-linux-routing-model-and-fib.md)、[第 30 章](../../part03-layer3/30-longest-prefix-match-and-nexthops.md)、[第 31 章](../../part03-layer3/31-policy-routing-and-fwmark.md)、[第 32 章](../../part03-layer3/32-ecmp-and-path-symmetry.md)。

## 目标

步骤 A 比较 `wan0` 的本机地址与直连前缀。保持地址和掩码不变，观察 `noprefixroute` 和一条手工主机路由分别改变了什么。步骤 B、C 固定目的地址 `203.0.113.70`，依次改变前缀、同前缀的度量值和查找时的标记。每次先预测出口，再用 `ip route get fibmatch` 确认命中的前缀。全部操作只验证路由查找，网关没有真实对端。

步骤 D 另用 `203.0.113.200` 对比多路径散列策略。它需要 `CONFIG_IP_ROUTE_MULTIPATH`、`sysctl` 和可写的实验命名空间参数。缺少相应参数或工具时跳过，A—C 的条件不变。

## 环境与前置条件

| 项目 | 要求或实际记录 |
| --- | --- |
| 运行环境 | 自有或授权的隔离 Linux 虚拟机，发行版、架构和日期待记录 |
| 内核 | 目标 Linux 6.1.194，需网络命名空间、Dummy 设备、IPv4 和多路由表支持 |
| 工具 | 按 iproute2 `v6.1.0` 编写，需完整的 `ip` 命令和 POSIX Shell。实际版本待记录 |
| 权限 | 在专用虚拟机内使用 `sudo`，允许创建命名空间、配置设备和路由 |
| 验证状态 | 未验证，无实测输出 |

按[第 5 章](../../part01-fundamentals/05-network-lab-environment.md)记录环境。检查 `uname -r` 和 `ip -V`，确认使用的内核与工具版本。实验无需启用 IP 转发、安装防火墙规则或访问公网。

## 拓扑与资源归属

| 临时命名空间内的设备 | 本机地址 | 用于查表的网关 |
| --- | --- | --- |
| `wan0`（Dummy） | `192.0.2.2/24` | `192.0.2.1` |
| `wan1`（Dummy） | `198.51.100.2/24` | `198.51.100.1` |

地址取自 [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html)。两个虚拟出口都不连接外部网络。不要用 `ping` 能否成功判断这组查询，也不要把示例路由加在虚拟机的管理接口上。

## 搭建与操作

在同一终端**整块执行**。Shell 以自身进程号生成名称，创建失败就退出。只有创建成功后才登记清理操作。`ip4` 将 IPv4 命令限定在这个命名空间中。`expect_no_route` 用于预期网络不可达的查询，意外查到路由或遇到其他错误时停止。

```sh
sudo sh -eu <<'ROUTES'
ns="mln-fib-$$"
ip netns add "$ns"
trap 'ip netns del "$ns"' EXIT
printf '实验命名空间 %s\n' "$ns"
ip4() { ip -n "$ns" -4 "$@"; }
expect_no_route() {
    if reply=$(LC_ALL=C ip4 route get "$1" 2>&1); then
        printf '意外查到路由 %s\n' "$reply" >&2
        exit 1
    fi
    printf '%s  %s\n' "$1" "$reply"
    case "$reply" in
        *"Network is unreachable"*) ;;
        *) exit 1 ;;
    esac
}

ip -n "$ns" link set lo up
for dev in wan0 wan1; do
    ip -n "$ns" link add "$dev" type dummy
    ip -n "$ns" link set "$dev" up
done
ip4 address add 192.0.2.2/24 dev wan0
ip4 address add 198.51.100.2/24 dev wan1

echo 'A1  普通配址，比较表项与本机输出'
ip4 address show dev wan0
ip4 rule show
ip4 route show table local
ip4 route show table main
ip4 route get 192.0.2.2
ip4 route get fibmatch 192.0.2.2
ip4 route get 192.0.2.9
ip4 route get fibmatch 192.0.2.9
ip4 route get 192.0.2.10
expect_no_route 203.0.113.200

echo 'A2  重新配址，抑制自动前缀路由'
ip4 address del 192.0.2.2/24 dev wan0
ip4 address add 192.0.2.2/24 dev wan0 noprefixroute
ip4 address show dev wan0
ip4 route show table local
ip4 route show table main
ip4 route get 192.0.2.2
expect_no_route 192.0.2.9
expect_no_route 192.0.2.10

echo 'A3  只为 .9 增加直连主机路由'
ip4 route add 192.0.2.9/32 dev wan0 scope link
ip4 route show table main
ip4 route get 192.0.2.2
ip4 route get 192.0.2.9
ip4 route get fibmatch 192.0.2.9
expect_no_route 192.0.2.10

echo '恢复普通配址，确认 .9 再次命中 /24'
ip4 route del 192.0.2.9/32 dev wan0
ip4 address del 192.0.2.2/24 dev wan0
ip4 address add 192.0.2.2/24 dev wan0
ip4 route get fibmatch 192.0.2.9

echo 'B  逐步增加前缀和同前缀候选'
ip4 route add default via 192.0.2.1 dev wan0 metric 10
ip4 route add 203.0.113.0/25 via 198.51.100.1 dev wan1 metric 100
ip4 route get fibmatch 203.0.113.70
ip4 route add 203.0.113.64/26 via 192.0.2.1 dev wan0 metric 500
ip4 route get fibmatch 203.0.113.70
ip4 route add 203.0.113.64/26 via 198.51.100.1 dev wan1 metric 700
ip4 route show table main
ip4 route get fibmatch 203.0.113.70
ip4 route get fibmatch 203.0.113.42
ip4 route get fibmatch 203.0.113.200

echo 'C  同一条规则，依次观察表内未命中、默认路由和 throw'
ip4 route add 198.51.100.0/24 dev wan1 scope link table 100
ip4 rule add priority 1000 fwmark 0x1/0xff lookup 100
ip4 rule show
ip4 route get fibmatch 203.0.113.70 mark 0x1
ip4 route add default via 198.51.100.1 dev wan1 table 100
ip4 route show table 100
for mark in 0x0 0x1 0x101 0x2; do
    printf 'mark=%s\n' "$mark"
    ip4 route get fibmatch 203.0.113.70 mark "$mark"
done
ip4 route get 192.0.2.2 mark 0x1
ip4 route add throw 203.0.113.70/32 table 100
ip4 route get fibmatch 203.0.113.70 mark 0x1
ip4 route get fibmatch 203.0.113.71 mark 0x1

echo 'D  固定地址对，只改变 TCP 源端口'
if command -v sysctl >/dev/null &&
    ip netns exec "$ns" test -w /proc/sys/net/ipv4/fib_multipath_hash_policy; then
    ip4 route add 203.0.113.192/27 \
        nexthop via 192.0.2.1 dev wan0 weight 1 \
        nexthop via 198.51.100.1 dev wan1 weight 1
    ip4 route show 203.0.113.192/27
    for policy in 0 1; do
        ip netns exec "$ns" sysctl -w "net.ipv4.fib_multipath_hash_policy=$policy"
        for port in 41000 41000 41001 41002 41003 41004 41005 41006 41007; do
            printf 'sport=%s\n' "$port"
            ip4 route get 203.0.113.200 from 192.0.2.2 ipproto tcp sport "$port" dport 443
        done
    done
else
    echo '缺少多路径参数、写权限或 sysctl，跳过 D'
fi
ROUTES
```

## 验证与预期结果

以路由类型、匹配前缀、网关和设备为准。工具可能省略表名 `main`，也可能把表号显示为本机定义的别名。

| 步骤 | 观察点 | 预期结果 |
| --- | --- | --- |
| A1 | `192.0.2.2` 的两次查询 | 类型均为 `local`。普通 `get` 的设备为 `lo`，`fibmatch` 的设备为 `wan0`，与 `local` 表中的本机路由一致 |
| A1 | `192.0.2.9` 的两次查询 | 普通 `get` 选 `wan0` 和源地址 `192.0.2.2`，`fibmatch` 显示 `192.0.2.0/24` |
| A1 | `192.0.2.10` 与 `203.0.113.200` | 前者也经 `wan0` 直连，后者在步骤 B 添加默认路由前网络不可达 |
| A2 | 同一地址带 `noprefixroute` | `local` 表仍有本机路由，`.2` 仍本地交付。`main` 缺少 `192.0.2.0/24`，尚无默认路由，查 `.9` 应报告网络不可达 |
| A3 | 只给 `.9` 添加直连主机路由 | `.2` 仍本地交付，`.9` 命中 `192.0.2.9/32` 走 `wan0`，`.10` 和 A2 一样不可达。恢复普通配址后 `.9` 再次命中 `192.0.2.0/24` |
| B | 连续三次查询 `.70` | 先选 `/25` 的 `wan1`，再选 `/26` 的 `wan0`。加入同前缀 `metric 700` 后仍选 `metric 500` |
| B | `.42` 和 `.200` | 前者匹配 `/25` 走 `wan1`，后者仅匹配默认路由走 `wan0` |
| C | 表 100 只有直连前缀，`.70` 带 `0x1` | 规则匹配但表内未命中，继续查到 `main` 的 `/26` |
| C | 表 100 增加默认路由 | `0x1`、`0x101` 选表 100 的默认路由走 `wan1`。`0x0`、`0x2` 仍走 `wan0` |
| C | `192.0.2.2` 带 `0x1` | 更早的 `local` 规则已经给出本地交付结果 |
| C | 加入 `throw` 后，同带 `0x1` | `.70` 回到 `main` 的 `/26`，相邻的 `.71` 仍走表 100 的默认路由 |
| D | 不带标记，`.200` 命中新加的 `/27` | `show` 展示两个下一跳，普通 `get` 给出一次选择。两种策略下各自重复 `41000` 应选到相同出口 |
| D | 同一策略下改变 `sport` | 策略 0 下出口应保持一致。策略 1 会考虑端口，可能选到不同出口，不要求小样本均分 |

`expect_no_route` 设置 `LC_ALL=C`，按英文错误信息区分网络不可达和其他错误。若工具使用不同措辞，脚本会停止，需核对错误原因。不要给这些查询加 `oif wan0`。在本例中显式指定出接口时，Linux 可能在[查表失败后按直连处理](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/route.c?h=v6.1.194#n2829)。

若结果不符，先对照 A、C 的规则顺序，再看两张表中覆盖目标的前缀。若添加网关失败，检查地址、接口状态和网关所在的直连前缀。遇到非预期错误时，修正环境后从头重跑。

## 实际结果

未验证。本实验把 `mark` 作为查询参数，不产生业务报文，也不验证标记写入、邻居应答或回程路径。

## 清理

正常结束或因命令失败退出时，退出钩子删除本次创建的命名空间。用 `sudo ip netns list` 确认打印的名称已经消失。若被强制中断，先用 `sudo ip netns pids 名称` 核对残留进程，确认资源归属后再用 `sudo ip netns del 名称` 清理该名称。重复运行会新建独立环境。

## 参考资料

- iproute2 `v6.1.0` 的 [ip-route(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0) 与 [ip-rule(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-rule.8?h=v6.1.0)。
- Linux `v6.1.194` 的[IP 参数说明](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/ip-sysctl.rst?h=v6.1.194)，参见 IPv4 的 `fib_multipath_hash_policy`。
- [ip-netns(8)](https://man7.org/linux/man-pages/man8/ip-netns.8.html)、[ip-link(8)](https://man7.org/linux/man-pages/man8/ip-link.8.html)与 [ip-address(8)](https://man7.org/linux/man-pages/man8/ip-address.8.html) 的在线手册。

[实验索引](../README.md) · [版本基线](../../docs/version-baseline.md)
