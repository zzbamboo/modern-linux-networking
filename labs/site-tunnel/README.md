# 双端隧道与内外层路由实验

> 状态：步骤已编写，Linux 实验未验证。
> 对应章节：[第 78 章](../../part06-advanced-networking/78-overlay-underlay-and-tunnel-forwarding.md)、[第 79 章](../../part06-advanced-networking/79-ip-tunnels-and-udp-encapsulation.md)、[第 97 章](../../part06-advanced-networking/97-wireguard-and-cryptokey-routing.md)、[第 107 章](../../part06-advanced-networking/107-remote-networking-labs-and-troubleshooting.md)。

## 目标与环境

先用 IPIP 核对封装，再换 WireGuard 检查允许前缀的双向作用。复用[IPv4 单跳实验](../ipv4-forwarding/README.md)，三台逻辑节点都在同一台自有隔离 Linux 虚拟机。A、B 是隧道端点，R 只转发外层 IPv4。内层目标是端点自己的地址，未模拟站点 LAN、NAT 穿越或中继。

| 节点 | 承载接口与地址 | 隧道地址 |
| --- | --- | --- |
| A，`mln-left` | `a0`，`192.0.2.1` | `10.10.0.8/32` |
| R，`mln-router` | `r0`、`r1`，沿用单跳配置 | 无 |
| B，`mln-right` | `b0`，`198.51.100.2` | `10.20.0.7/32` |

目标 Linux 6.1.194，按分支需 IPIP 或 WireGuard 支持、sudo、iproute2、iputils、tcpdump 和 wireguard-tools。记录实际内核、架构、发行版、工具版本、配置与日期。按单跳实验新建拓扑并验证 A 到 B 的底层连通，停止原抓包。两个分支可独立做。仅在这些新建空间内操作，确认测试地址、接口名与 UDP 端口 51820 未占用。添加失败就停止，按末节清理。

## 1. 共用的内层配置与观察

在同一管理终端先定义函数。每个分支都先创建两端设备，之后才调用函数。接口 MTU 取 1400 作为两组小包测试的共同条件。

```sh
configure_inner_pair() {
    sudo ip -n mln-left addr add 10.10.0.8/32 dev "$1" &&
    sudo ip -n mln-right addr add 10.20.0.7/32 dev "$1" &&
    sudo ip -n mln-left link set dev "$1" mtu 1400 up &&
    sudo ip -n mln-right link set dev "$1" mtu 1400 up &&
    sudo ip -n mln-left route add 10.20.0.7/32 dev "$1" src 10.10.0.8 &&
    sudo ip -n mln-right route add 10.10.0.8/32 dev "$1" src 10.20.0.7
}
test_inner_pair() (
    sudo ip -n mln-left -d link show dev "$1" || exit 2
    sudo ip -n mln-left route get 10.20.0.7 || exit 2
    sudo ip -n mln-left route get 198.51.100.2 || exit 2
    sudo ip -n mln-right route get 10.10.0.8 || exit 2
    probe_status=0
    sudo ip netns exec mln-left ping -4 -n -I 10.10.0.8 -c 3 -W 2 10.20.0.7 || probe_status=$?
    sudo ip -n mln-right -s link show dev "$1" || exit 2
    exit "$probe_status"
)
```

在另一个终端观察 R 的一侧。第二个抓包终端在对应分支的设备创建后观察 A 内层，WireGuard 分支把 `ipip79` 换成 `wg0`。

```sh
sudo ip netns exec mln-router tcpdump -ni r0 -vv 'ip proto 4 or udp port 51820'
```

```sh
sudo ip netns exec mln-left tcpdump -ni ipip79 -vv icmp
```

每轮都先等抓包就绪再调用 `test_inner_pair`。**预期结果**为 A 到业务目的使用隧道，A 到 B 承载地址仍经 `a0` 和 R。R 无须配置到内层地址的路由。

## 2. IPIP 分支

```sh
sudo ip -n mln-left tunnel add ipip79 mode ipip local 192.0.2.1 remote 198.51.100.2
sudo ip -n mln-right tunnel add ipip79 mode ipip local 198.51.100.2 remote 192.0.2.1
configure_inner_pair ipip79
```

启动内层抓包并运行 `test_inner_pair ipip79`。**预期结果**为内层可见 Echo 请求和应答，R 看到两个承载地址间的协议号 4 报文，也能解析其未加密的内层。若仅见单向外层，先核对两端 local 与 remote 是否相反。

切换分支前停止内层抓包，用以下命令删除本次成功创建的两端隧道。依附接口的测试地址与路由一同移除。核对内层主机路由消失，底层路由仍在。

```sh
sudo ip -n mln-left tunnel del ipip79
sudo ip -n mln-right tunnel del ipip79
sudo ip -n mln-left route show
sudo ip -n mln-right route show
```

## 3. WireGuard 分支

设备在各自命名空间内创建，使外层 UDP 套接字也使用各自承载路由。整段执行，临时私钥从管道交给 `wg`，只把两端公钥用于配置。不要打开命令跟踪或记录私钥。若中途失败，停止，按末节移除已创建的设备。

```sh
sudo sh -eu <<'WG'
for ns in mln-left mln-right; do
    ip -n "$ns" link add wg0 type wireguard
    wg genkey | ip netns exec "$ns" wg set wg0 listen-port 51820 private-key /dev/stdin
done
pub_a=$(ip netns exec mln-left wg show wg0 public-key)
pub_b=$(ip netns exec mln-right wg show wg0 public-key)
test -n "$pub_a" && test -n "$pub_b" || exit 1
ip netns exec mln-left wg set wg0 peer "$pub_b" allowed-ips 10.20.0.7/32 endpoint 198.51.100.2:51820
ip netns exec mln-right wg set wg0 peer "$pub_a" allowed-ips 10.10.0.8/32 endpoint 192.0.2.1:51820
WG
configure_inner_pair wg0
```

启动 `wg0` 内层抓包后观察。实际公钥和端点信息在分享前脱敏。

```sh
sudo ip netns exec mln-left wg show wg0 allowed-ips
sudo ip netns exec mln-right wg show wg0 allowed-ips
test_inner_pair wg0
sudo ip netns exec mln-left wg show wg0 latest-handshakes
sudo ip netns exec mln-right wg show wg0 transfer
```

**预期结果**为内层仍可见 Echo，R 看到承载地址之间的 UDP，不能直接从载荷读出内层 ICMP。第一次业务触发握手，握手时间戳和传输字节只证明相应阶段有活动。

### 只改 B 的允许前缀

先确认 B 的实验接口只有 A 这一个对端。以下在同一个管理终端逐条执行，`pub_a` 必须是单个非空公钥。另在 B 的 `wg0` 抓 ICMP，比较接收校验前后的可见性。

```sh
pub_a=$(sudo ip netns exec mln-left wg show wg0 public-key)
sudo ip netns exec mln-right wg set wg0 peer "$pub_a" allowed-ips 10.10.0.9/32
sudo ip netns exec mln-right wg show wg0 allowed-ips
test_inner_pair wg0
```

**预期结果**为 A 仍选 B，R 仍见 UDP，B 校验内层源 `10.10.0.8` 时不再匹配，B 的隧道接口看不到对应请求。`test_inner_pair` 会在读完 B 的设备统计后保留 ping 的退出码。按 iputils 的约定，没有任何回复时返回 1，查询或命令错误需另查。此变更也影响 B 发往 A 的对端选择，所以仅凭 ping 失败无法区分方向。恢复并复测。

```sh
sudo ip netns exec mln-right wg set wg0 peer "$pub_a" allowed-ips 10.10.0.8/32
test_inner_pair wg0
unset pub_a
```

## 实际结果与清理

未验证。停止所有抓包。只删除本次创建且仍存在的 `wg0`，接口移除后相应对端配置和临时密钥随之释放。

```sh
sudo ip -n mln-left link del dev wg0
sudo ip -n mln-right link del dev wg0
```

若 IPIP 分支尚未清理，按该分支删除本次隧道。检查双方链路和路由，按单跳实验核对使用者并清理三个命名空间。关闭本次终端清除函数。

依据见 [iproute2 v6.1.0 的 ip-tunnel](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-tunnel.8?h=v6.1.0)、[wg v1.0.20210914 手册](https://github.com/WireGuard/wireguard-tools/blob/v1.0.20210914/src/man/wg.8)、[WireGuard 路由模型](https://www.wireguard.com/)及[第 97 章的内核索引](../../part06-advanced-networking/97-wireguard-and-cryptokey-routing.md)。
