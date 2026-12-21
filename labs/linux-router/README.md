# 软件路由器与双栈访问控制实验

> 状态：步骤已编写，未验证。
> 对应章节：[第 37 章](../../part04-linux-router/37-linux-router-architecture.md)至[第 42 章](../../part04-linux-router/42-nat-and-hairpin.md)、[第 44 章](../../part04-linux-router/44-dns-and-dnsmasq.md)、[第 49 章](../../part04-linux-router/49-ipv6-router-and-transition.md)至[第 51 章](../../part04-linux-router/51-linux-router-integration-lab.md)。

## 目标

用相同的 A、R、B 区分四件事。R 能否转发，谁能主动发起连接，DNS 查询由谁回答，地址改写或流表命中后观察位置怎样变化。A—C 是基本验证，D、E 分别增加 IPv4 地址转换和软件卸载。实验不接公网，地址全部静态配置。

## 环境与资源归属

| 项目 | 要求或待记录项 |
| --- | --- |
| 环境 | 自有或授权的隔离 Linux 虚拟机，保留控制台。目标内核 Linux 6.1.194，实际内核、发行版、CPU 架构、日期待记录 |
| 基本能力 | 网络命名空间、Veth、双栈转发、包套接字、Netfilter、`nf_tables` 的 `inet` 支持、连接跟踪及 Netlink 查询。核对 `CONFIG_NF_TABLES_INET`、`CONFIG_NF_CT_NETLINK`、`CONFIG_NF_CONNTRACK_MARK`、`CONFIG_NFT_CT` |
| 扩展能力 | D 需要 IPv4 NAT、`CONFIG_NFT_NAT` 和 `CONFIG_NFT_MASQ`。E 需要 `CONFIG_NF_FLOW_TABLE`、`CONFIG_NF_FLOW_TABLE_INET` 和 `CONFIG_NFT_FLOW_OFFLOAD`，含相应依赖或模块 |
| 工具与权限 | `sudo`、POSIX Shell、iproute2、sysctl、iputils ping、tcpdump、nft、conntrack、dnsmasq、dig。E 另需 iperf3。使用虚拟机内的多个终端 |
| 验证状态 | 未验证。按[第 5 章](../../part01-fundamentals/05-network-lab-environment.md)记录环境，另记 `nft --version`、`conntrack -V`、`dnsmasq --version`、`dig -v` 和 `iperf3 --version` |

复用[双栈转发实验](../dual-stack-routing/README.md)的全部拓扑。A（`mln-left`）是 LAN 客户端，R（`mln-router`）的 `r0` 接 LAN、`r1` 接 WAN，B（`mln-right`）模拟上游。B 知道返回 LAN 的路由，以便独立测试 WAN 主动访问。完整地址见[第 37 章](../../part04-linux-router/37-linux-router-architecture.md)。

本页只向 R 加入名为 `inet mln`、`ip mln_nat`、`inet mln_flow` 的实验表。在 B、R 各启动一个临时 DNS 进程，E 另有流量进程。只在本次新建的命名空间中操作。未确认归属、命令异常或发现已有策略时停止，按末尾步骤清理。每个配置块只加载一次，重做时从全新拓扑开始。

## 搭建与操作

### A. 先证明两个方向都有路

执行[双栈转发实验](../dual-stack-routing/README.md)步骤 A、B，确认地址检测完成、A 可访问 R 和 B。再从 B 发起请求，验证反向也能到达。命令均在虚拟机的管理终端发出，由 `ip netns exec` 切换到指定节点。

```sh
sudo ip netns exec mln-right ping -4 -n -e 41041 -c 2 -W 2 192.0.2.1
sudo ip netns exec mln-right ping -6 -n -e 41061 -c 2 -W 2 2001:db8:1::1
sudo ip netns exec mln-router nft list ruleset
sudo ip netns exec mln-router ss -lntu
sudo ip netns exec mln-right ss -lntu
```

**预期结果**为双向均可达，R 规则集为空，R、B 的 TCP 和 UDP 53 端口以及 B 的 TCP 5201 端口未占用。若不满足，先查地址、回程、监听或环境管理程序。不要清空已有规则。

停止上一步的抓包。另开两个终端各运行一条，保留至步骤 D。用时间、方向、端口或 Echo 标识符与序号匹配报文。步骤 B 的外侧探测会指定新的 Echo 标识符，以减少与已放行基线复用跟踪元组的可能。

```sh
sudo ip netns exec mln-router tcpdump -ni r0 -vv 'icmp or icmp6 or port 53'
```

```sh
sudo ip netns exec mln-router tcpdump -ni r1 -vv 'icmp or icmp6 or port 53'
```

### B. 只给明确的业务开通路径

以下在同一管理终端操作。函数从标准输入取一份规则，先在 R 中检查，再向 R 提交同一份。若 `nft -c` 或提交失败，停止并检查版本、内核功能和报错位置。两个 `nft` 调用均在 R 中执行。

```sh
mln_router_load() (
    rules=$(cat) || exit 1
    printf '%s\n' "$rules" | sudo ip netns exec mln-router nft -c -f - || exit 1
    printf '%s\n' "$rules" | sudo ip netns exec mln-router nft -f -
)

mln_router_load <<'NFT'
table inet mln {
    set clients4 {
        type ipv4_addr
        elements = { 192.0.2.1 }
    }
    set clients6 {
        type ipv6_addr
        elements = { 2001:db8:1::1 }
    }
    chain classify {
        type filter hook prerouting priority mangle; policy accept;
        iifname "r0" ip saddr @clients4 ip daddr 198.51.100.2 udp dport 53 ct state new ct mark 0 ct mark set 0x1
        iifname "r0" ct direction original ct mark 0x1 meta mark set ct mark
        iifname "r0" meta mark 0x1 counter
    }
    chain input {
        type filter hook input priority filter; policy drop;
        iifname "lo" accept
        ip6 hoplimit 255 icmpv6 type { nd-neighbor-solicit, nd-neighbor-advert } counter accept
        ct state invalid counter drop
        ct state established,related counter accept
        iifname "r0" ip saddr @clients4 ip daddr 192.0.2.254 meta l4proto { tcp, udp } th dport 53 counter accept
        iifname "r0" ip6 saddr @clients6 ip6 daddr 2001:db8:1::fe meta l4proto { tcp, udp } th dport 53 counter accept
        iifname "r0" ip saddr @clients4 icmp type echo-request counter accept
        iifname "r0" ip6 saddr @clients6 icmpv6 type echo-request counter accept
        counter drop
    }
    chain forward {
        type filter hook forward priority filter; policy drop;
        iifname "r0" oifname "r1" ip saddr @clients4 ip daddr 198.51.100.2 tcp dport 5201 counter
        ct state invalid counter drop
        ct state established,related counter accept
        iifname "r0" oifname "r1" ip saddr @clients4 ip daddr 198.51.100.2 icmp type echo-request counter accept
        iifname "r0" oifname "r1" ip6 saddr @clients6 ip6 daddr 2001:db8:2::2 icmpv6 type echo-request counter accept
        iifname "r0" oifname "r1" ip saddr @clients4 ip daddr 198.51.100.2 udp dport 53 counter accept
        iifname "r0" oifname "r1" ip saddr @clients4 ip daddr 198.51.100.2 tcp dport 5201 ct state new counter accept
        counter drop
    }
}
NFT
```

本表不限制 R 的输出。`classify` 独占本实验标记，不安装策略路由。`forward` 首条规则只计数，专供 E 比较。必要的邻居发现与可关联的差错有相应路径，实验没有运行 DHCP、RA 或其他动态接入服务。这套最小规则不能直接覆盖实际网关的所有控制报文。

在每组测试前后重复下列快照，查看**同一条规则的增量**。逐条执行探测，预期被拒绝时命令可返回非零。不要让 Shell 的遇错退出行为跳过后续恢复。

```sh
sudo ip netns exec mln-router nft -a list table inet mln
```

```sh
sudo ip netns exec mln-left ping -4 -n -c 2 -W 2 198.51.100.2
sudo ip netns exec mln-left ping -6 -n -c 2 -W 2 2001:db8:2::2
sudo ip netns exec mln-right ping -4 -n -e 42041 -c 2 -W 2 192.0.2.1
sudo ip netns exec mln-right ping -6 -n -e 42061 -c 2 -W 2 2001:db8:1::1
```

**预期结果**为 A 发起的两种请求均有回复。B 新发起的两种请求到达 `r1`，`forward` 末条丢弃计数增加，`r0` 无对应请求。不同轮次应核对抓包中的标识符，必要时为回归测试换两个空闲的非零值。若请求没有到 R，返回步骤 A 检查。只凭超时不能定位丢弃点。

### C. 分清本地 DNS、上游查询和直接转发

分别在两个新终端启动 B 和 R 的前台进程，等待监听成功。`--conf-file=/dev/null`、`--no-hosts` 和 `--no-resolv` 避免读入共享的业务配置。B 没有外部上游，只提供给定的本地记录。R 的唯一上游是 B。调试进程只用于封闭实验，保持终端可见。

```sh
sudo ip netns exec mln-right dnsmasq --no-daemon --conf-file=/dev/null \
    --no-hosts --no-resolv --bind-interfaces --listen-address=198.51.100.2 \
    --host-record=node.test,198.51.100.2,2001:db8:2::2,120 --log-queries
```

```sh
sudo ip netns exec mln-router dnsmasq --no-daemon --conf-file=/dev/null \
    --no-hosts --no-resolv --bind-interfaces --listen-address=192.0.2.254 \
    --listen-address=2001:db8:1::fe --server=198.51.100.2 --cache-size=100 --log-queries
```

回到管理终端核对监听。先在 A 对相同问题查询两次，间隔几秒且短于 120 秒。再逐项验证两个监听地址的 UDP 和 TCP 服务。`dig -r` 忽略个人选项文件。UDP 对照使用 `+notcp +ignore`，避免收到截断响应后自动改用 TCP。

```sh
sudo ip netns exec mln-router ss -lntu
sudo ip netns exec mln-right ss -lntu
sudo ip netns exec mln-left dig -r @192.0.2.254 node.test. A +notcp +ignore +tries=1 +time=2
sleep 3
sudo ip netns exec mln-left dig -r @192.0.2.254 node.test. A +notcp +ignore +tries=1 +time=2
sudo ip netns exec mln-left dig -r @192.0.2.254 node.test. A +tcp +tries=1 +time=2
sudo ip netns exec mln-left dig -r @2001:db8:1::fe node.test. AAAA +tcp +tries=1 +time=2
sudo ip netns exec mln-left dig -r @2001:db8:1::fe node.test. AAAA +notcp +ignore +tries=1 +time=2
```

**预期结果**为 A 得到 B 的相应地址。`node.test.` 的 A、AAAA 答案分别是 `198.51.100.2`、`2001:db8:2::2`。第一次 A 查询触发 R 向 B 发包，第二次相同的 UDP 查询可见缓存记录与减少的 TTL，`r1` 没有对应的新查询。TCP 查询和 AAAA 查询单独记录，所有真实上游查询在 B 上的来源均为 R。

在 B 上访问 R 已经证实工作的 LAN 地址。这样可以验证入口策略，即使 B 能路由到这个地址。

```sh
sudo ip netns exec mln-right dig -r @192.0.2.254 node.test. A +notcp +ignore +tries=1 +time=2
sudo ip netns exec mln-right dig -r @192.0.2.254 node.test. A +tcp +tries=1 +time=2
sudo ip netns exec mln-right dig -r @2001:db8:1::fe node.test. AAAA +tcp +tries=1 +time=2
sudo ip netns exec mln-right dig -r @2001:db8:1::fe node.test. AAAA +notcp +ignore +tries=1 +time=2
```

**预期结果**为四种组合均无 DNS 答复。每项探测前后用 `sudo ip netns exec mln-router nft list chain inet mln input` 读取计数，预期 `r1` 有 UDP 查询或 TCP SYN，`input` 末条丢弃计数增加，R 的 DNS 日志未受理相应请求。再从 A 复测，排除进程中途退出。DNS 返回 NXDOMAIN 或空答案说明已收到 DNS 应答，应继续检查规则与日志。

最后让 A 直接问 B，固定 UDP 源端口，便于跟踪。C、D 使用的 53001—53004 应空闲，新建实验前不要复用这些五元组。

```sh
sudo ip netns exec mln-left dig -r -b '192.0.2.1#53001' @198.51.100.2 node.test. A +tries=1 +time=2
sudo ip netns exec mln-router conntrack -L -f ipv4 -p udp
sudo ip netns exec mln-router nft list chain inet mln classify
sudo ip netns exec mln-router nft list chain inet mln forward
```

**预期结果**为 `r0` 和 `r1` 请求源均是 A，B 能直接看到 `192.0.2.1`。与 R 代查相比，这次应有转发和包标记计数增量。及时找到原始方向源端口 53001 的跟踪项，核对连接标记 1。

### D. 可选，撤销 IPv4 回程并比较 Masquerade

先确认 B 的回程确实来自本次实验的静态路由，读取 B 的反向路径检查设置。只删这一条路由，再用源端口 53004 做无 NAT 对照。

```sh
sudo ip -n mln-right -4 route show
sudo ip netns exec mln-right sysctl net.ipv4.conf.all.rp_filter net.ipv4.conf.b0.rp_filter
sudo ip -n mln-right -4 route del 192.0.2.0/24 via 198.51.100.254 dev b0
sudo ip -n mln-right -4 route get 192.0.2.1
sudo ip netns exec mln-left dig -r -b '192.0.2.1#53004' @198.51.100.2 node.test. A +tries=1 +time=2
```

**预期结果**为 B 查路失败，R 仍从 `r1` 发出源为 A 的查询，但 A 超时。若 B 有反向路径检查，来包还可能在交付 dnsmasq 前被丢弃。结合 B 的服务日志判断，不能仅凭 R 的抓包断言服务已受理。

在步骤 B 的管理终端加载独立 NAT 表，限定入口、出口、地址和服务。然后换用源端口 53002，避免复用刚才未做转换的记录。

```sh
mln_router_load <<'NFT'
table ip mln_nat {
    chain post {
        type nat hook postrouting priority srcnat; policy accept;
        iifname "r0" oifname "r1" ip saddr 192.0.2.1 ip daddr 198.51.100.2 udp dport 53 counter masquerade
    }
}
NFT
```

```sh
sudo ip netns exec mln-left dig -r -b '192.0.2.1#53002' @198.51.100.2 node.test. A +tries=1 +time=2
sudo ip netns exec mln-router nft list table ip mln_nat
sudo ip netns exec mln-router conntrack -L -f ipv4 -p udp
```

**预期结果**为右侧查询源变成 `198.51.100.254`，B 经直连路由应答。左侧答复仍发给 `192.0.2.1:53002`。按[第 42 章](../../part04-linux-router/42-nat-and-hairpin.md)核对两对地址与端口，记录外侧实际端口。

若步骤 D 中断，先恢复刚撤销的路由，只有本次成功加载了 NAT 表才删除它。用另一个新流复测。若不再继续，可直接按末尾清理整个实验。

```sh
sudo ip -n mln-right -4 route add 192.0.2.0/24 via 198.51.100.254 dev b0
sudo ip netns exec mln-router nft delete table ip mln_nat
sudo ip -n mln-right -4 route get 192.0.2.1
sudo ip netns exec mln-left dig -r -b '192.0.2.1#53003' @198.51.100.2 node.test. A +tries=1 +time=2
```

**预期结果**为直接访问再次成功，`r1` 重新可见 A 的源地址。删除 NAT 规则不会让原来五元组的绑定立即消失。

### E. 可选，对照软件 Flowtable

确认 B 的 IPv4 回程已恢复，R 只有步骤 B 的表。停止抓包，以免干扰观察。另开终端在 B 前台运行 TCP 服务，保持它跨两轮测试运行。

```sh
sudo ip netns exec mln-right iperf3 -s -B 198.51.100.2 -p 5201
```

在客户端终端运行以下命令。先测普通路径，稍后加流表后在同一终端重复一次。`10M` 是测试目标速率，`20` 是秒数，均为输入参数。

```sh
sudo ip netns exec mln-left iperf3 -c 198.51.100.2 -p 5201 -t 20 -b 10M
```

每轮运行期间在管理终端执行下列命令两次，间隔约 5 秒。两轮选取相近的起止秒数，记录 `forward` 首条仅计数规则的字节增量、同一时段的端点接收情况和跟踪条目。iperf3 会建立控制与数据连接，分别按源端口确认。首条计数限于 A 至 B 且目的为 TCP 5201 的方向。

```sh
sudo ip netns exec mln-router nft list chain inet mln forward
sudo ip netns exec mln-router conntrack -L -f ipv4 -p tcp
```

第一轮正常结束后加载第二个 `inet` 表。`forward` 优先级 10 晚于基本过滤的 0。被前一条基础链拒绝的包无法在这里建流。只选择原始方向的指定服务，不设置硬件卸载标志。

```sh
mln_router_load <<'NFT'
table inet mln_flow {
    flowtable fast {
        hook ingress priority 0;
        devices = { r0, r1 };
    }
    chain admit {
        type filter hook forward priority 10; policy accept;
        iifname "r0" oifname "r1" ip saddr 192.0.2.1 ip daddr 198.51.100.2 tcp dport 5201 ct direction original ct state established counter flow add @fast
    }
}
NFT
```

按相同条件执行第二轮和两次采样，另查建流规则的尝试计数。

```sh
sudo ip netns exec mln-router nft list table inet mln_flow
```

**预期结果**为第二轮成功卸载后，端点继续接收，普通转发链的字节增量相较第一轮减少。结合支持显示的 `[OFFLOAD]` 标志判断。若只有尝试计数，按[第 50 章](../../part04-linux-router/50-flowtable.md)核对建流条件，不能据此认定已经卸载。

第二轮结束后用 `Ctrl+C` 停止服务，删除本次创建的流表所在表，重新执行 B 的允许和拒绝探测。

```sh
sudo ip netns exec mln-router nft delete table inet mln_flow
sudo ip netns exec mln-router nft list tables
```

## 验证记录与实际结果

每次探测单独记一行。保留测试时的规则集，注明采样间隔及抓包是否丢包。

| 条件与时间 | 地址族、方向、五元组或 Echo 序号 | 两侧所见 | 规则与连接状态变化 | 端点结果与恢复复测 |
| --- | --- | --- | --- | --- |
| 待记录 | 待记录 | 待记录 | 待记录 | 待记录 |

**未验证。** 尚无 Linux 实测、抓包或性能记录。主要判断条件见[第 51 章](../../part04-linux-router/51-linux-router-integration-lab.md)。

## 清理

1. 在各自终端用 `Ctrl+C` 停止 tcpdump、两个 dnsmasq、iperf3 及尚在运行的客户端。管理终端可用 `unset -f mln_router_load` 删除临时函数。
2. 按[基础拓扑清理步骤](../ipv4-forwarding/README.md#清理)检查三个命名空间的 PID 和归属。只停止本次实验进程，确认无使用者后删除本次创建的三个空间，复查名称消失。
3. 实验规则、连接记录、地址、路由和转发参数随空间释放。未写入系统服务配置，勿在管理网络执行清表命令。

## 参考资料

- Linux `v6.1.194` [Netfilter 配置](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/Kconfig?h=v6.1.194)与[流表说明](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/nf_flowtable.rst?h=v6.1.194)。nftables `v1.0.6` [规则对象](https://git.netfilter.org/nftables/tree/doc/nft.txt?h=v1.0.6)和[语句](https://git.netfilter.org/nftables/tree/doc/statements.txt?h=v1.0.6)。
- [dnsmasq 2.90](https://manpages.debian.org/bookworm/dnsmasq-base/dnsmasq.8.en.html)、[BIND 9.18.32](https://bind9.readthedocs.io/en/v9.18.32/manpages.html)、[conntrack 1.4.7](https://manpages.debian.org/bookworm/conntrack/conntrack.8.en.html) 与 [iperf3](https://software.es.net/iperf/invoking.html) 的使用说明。

[实验索引](../README.md) · [版本基线](../../docs/version-baseline.md)
