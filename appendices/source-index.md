# 源码索引

从观察到的现象选择入口，再回到章节核对处理条件。表中相邻的文件可能属于不同分支，调用关系以章内说明为准。版本身份和已核对范围见[技术基线](../docs/version-baseline.md)与[内核资料](../references/kernel.md)。

## Linux 稳定树 `v6.1.194`

| 从哪个问题开始 | 源码入口 | 对照章节 |
| --- | --- | --- |
| 接口何时注册，链路变化如何影响运行状态 | [`register_netdev()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n10429)、[`linkwatch_do_dev()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/link_watch.c?h=v6.1.194#n148) | [第 6 章](../part01-fundamentals/06-network-interfaces-and-devices.md)、[第 55 章](../part05-kernel-networking/55-net-device-lifecycle.md) |
| 用户空间的链路请求由谁分派 | [`rtnetlink_rcv_msg()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/rtnetlink.c?h=v6.1.194#n6060) | [第 12 章](../part01-fundamentals/12-netlink-fundamentals.md)、[第 58 章](../part05-kernel-networking/58-netlink-and-rtnetlink-internals.md) |
| 如何区分包的元数据与非线性数据 | [`struct sk_buff`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/skbuff.h?h=v6.1.194#n851)、[`skb_is_nonlinear()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/skbuff.h?h=v6.1.194#n2403) | [第 56 章](../part05-kernel-networking/56-skbuff-page-pool-and-memory.md) |
| 接收轮询与协议分派在哪里进行 | [`net_rx_action()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n6837)、[`__netif_receive_skb_core()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n5449) | [第 60 章](../part05-kernel-networking/60-interrupts-softirqs-and-napi.md)、[第 61 章](../part05-kernel-networking/61-packet-receive-path.md) |
| 网桥在哪里检查 VLAN、学习源地址 | [`__allowed_ingress()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_vlan.c?h=v6.1.194#n534)、[`br_fdb_update()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/bridge/br_fdb.c?h=v6.1.194#n852) | [第 17 章](../part02-layer2/17-bridge-fdb.md)、[第 64 章](../part05-kernel-networking/64-bridge-and-vlan-internals.md) |
| 规则选表和 IPv4 表内查找怎样分工 | [`fib_rules_lookup()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/fib_rules.c?h=v6.1.194#n292)、[`fib_table_lookup()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/fib_trie.c?h=v6.1.194#n1426) | [第 31 章](../part03-layer3/31-policy-routing-and-fwmark.md)、[第 68 章](../part05-kernel-networking/68-fib-and-ip-forwarding-internals.md) |
| IPv4 本地交付和转发各从哪里读 | [`ip_local_deliver()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_input.c?h=v6.1.194#n248)、[`ip_forward()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_forward.c?h=v6.1.194#n86) | [第 14 章](../part01-fundamentals/14-packet-path-overview.md)、[第 66 章](../part05-kernel-networking/66-ipv4-stack-internals.md) |
| 下一跳解析和发送排队各在哪里观察 | [`neigh_timer_handler()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/neighbour.c?h=v6.1.194#n1087)、[`__dev_queue_xmit()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n4318) | [第 65 章](../part05-kernel-networking/65-neighbor-state-machine.md)、[第 62 章](../part05-kernel-networking/62-packet-transmit-path.md)、[第 73 章](../part05-kernel-networking/73-qdisc-internals.md) |
| TCP 收到 ACK 和重传超时怎样分别处理 | [`tcp_ack()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_input.c?h=v6.1.194#n3885)、[`tcp_retransmit_timer()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp_timer.c?h=v6.1.194#n485) | [第 4 章](../part01-fundamentals/04-tcp-connections-and-congestion-control.md)、[第 69 章](../part05-kernel-networking/69-tcp-stack-and-congestion-control-internals.md) |
| 规则求值和连接跟踪怎样分别查阅 | [`nft_do_chain()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_tables_core.c?h=v6.1.194#n228)、[`resolve_normal_ct()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nf_conntrack_core.c?h=v6.1.194#n1888) | [第 71 章](../part05-kernel-networking/71-netfilter-and-nf-tables-internals.md)、[第 72 章](../part05-kernel-networking/72-conntrack-and-nat-internals.md) |
| TPROXY 怎样选择本地套接字 | [`nft_tproxy_eval_v4()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netfilter/nft_tproxy.c?h=v6.1.194#n21) | [第 87 章](../part06-advanced-networking/87-transparent-proxy-tproxy.md) |
| WireGuard 如何按内层目的地址选择对端 | [`wg_allowedips_lookup_dst()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/wireguard/allowedips.c?h=v6.1.194#n356) | [第 97 章](../part06-advanced-networking/97-wireguard-and-cryptokey-routing.md) |
| AF_XDP 收包时在哪里检查设备与队列 | [`xsk_rcv_check()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/xdp/xsk.c?h=v6.1.194#n217) | [第 109 章](../part06-advanced-networking/109-xdp-and-af-xdp.md) |
| MediaTek 交换端口标签与 VLAN 配置有何区别 | [`mtk_tag_xmit()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/dsa/tag_mtk.c?h=v6.1.194#n21)、[`mt7530_port_vlan_add()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/dsa/mt7530.c?h=v6.1.194#n1896) | [第 132 章](../part07-embedded-router/132-dsa-and-bridge-vlan-integration.md) |

## 用户空间项目

下列版本用于源码和手册阅读。实际安装的工具及固件组件要在运行时另行记录，更多项目见[项目资料](../references/projects.md)。

| 项目版本 | 入口与用途 | 对照章节 |
| --- | --- | --- |
| iproute2 `v6.1.0` | [`ip/iproute.c`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iproute.c?h=v6.1.0) 中的 `iproute_get()` 构造路由查询请求 | [第 29 章](../part03-layer3/29-linux-routing-model-and-fib.md) |
| nftables `v1.0.6` | 对照[包元数据](https://git.netfilter.org/nftables/tree/doc/primary-expression.txt?h=v1.0.6)和[赋值语句](https://git.netfilter.org/nftables/tree/doc/statements.txt?h=v1.0.6)，区分包标记与连接标记 | [第 31 章](../part03-layer3/31-policy-routing-and-fwmark.md)、[第 41 章](../part04-linux-router/41-conntrack-and-flow-marks.md) |
| netifd `ea01ed41` | [`config.c`](https://raw.githubusercontent.com/openwrt/netifd/ea01ed41f3212ecbe000422f3c122a01b93fe874/config.c) 与 [`ubus.c`](https://raw.githubusercontent.com/openwrt/netifd/ea01ed41f3212ecbe000422f3c122a01b93fe874/ubus.c) 分别查看配置加载与接口状态 | [第 126 章](../part07-embedded-router/126-uci-ubus-netifd-and-procd.md) |
| firewall4 `18fc0ead` | 从 [`ruleset.uc`](https://raw.githubusercontent.com/openwrt/firewall4/18fc0ead19faf06b8ce7ec5be84957278e942dfa/root/usr/share/firewall4/templates/ruleset.uc) 查规则集生成方式 | [第 127 章](../part07-embedded-router/127-firewall4-and-policy-generation.md) |

[附录入口](README.md) · [术语表](glossary.md) · [命令速查](command-reference.md)
