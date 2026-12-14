# 基础网络隔离实验

> 状态：实验步骤与示例已编写；未验证。
> 对应章节：第 4—9 章共用直连拓扑，第 11—13 章复用 TCP 示例、地址通知与抓包步骤。

## 目标

- 用两个网络命名空间和一对 Veth 建立不依赖公网的直连网络。
- 观察 TCP 监听、连接、半关闭和正常关闭，对照抓包与 Socket 状态。
- 区分接口管理状态、下层状态和 IP 地址，观察关闭对端的影响。
- 对照一次临时配址前后的本地路由、直连路由及异步通知。

完成搭建后可按章选做各项。每项结束时恢复直连配置并停止相关程序，最后统一清理。本实验不验证拥塞控制性能，也不模拟物理链路自动协商。

## 环境与前置条件

| 项目 | 实际值或要求 |
| --- | --- |
| 发行版与架构 | 待运行时记录；使用自有或授权的专用 Linux VM |
| 内核 | 目标 Linux 6.1.194；实际 release、来源与配置待记录 |
| 内核能力 | 网络命名空间、Veth、IPv4、TCP；具体配置和模块待记录 |
| 工具 | iproute2、iputils ping、tcpdump、Python 3；实际版本待记录 |
| 权限 | VM 中的 `sudo`；需要创建命名空间、配置链路与抓包 |
| 验证日期与结果 | 未验证，无实测输出或抓包文件 |

先按[第 5 章的环境记录方法](../../part01-fundamentals/05-network-lab-environment.md)收集信息。多个终端都在同一 VM 内操作；执行 Python 时从仓库根目录运行，以保证示例相对路径正确。保留 VM 控制台。

## 拓扑与资源归属

```text
命名空间 mln-a                         命名空间 mln-b
192.0.2.1/24                           192.0.2.2/24
  mln-a0  <---------- Veth ---------->   mln-b0
  lo                                    lo
```

资源名称 `mln-a`、`mln-b` 及其中的端点专用于本实验；地址来自文档网段 `192.0.2.0/24`。不添加默认路由，不接入 VM 管理网卡，不开启转发或 NAT。TCP 监听端口为 `39004`，客户端源端口由内核分配。

## 搭建与直连验证

先查看现有命名空间：

```sh
sudo ip netns list
```

若已有 `mln-a` 或 `mln-b`，先确认归属。不要覆盖或删除不属于本实验的资源。以下搭建块会拒绝名称冲突；重复运行不会重置已有拓扑。任一步骤失败即停止，可能留下已创建的命名空间，按本页清理自己本次创建的资源后再重试。

```sh
sudo sh -eu <<'SH'
if ip netns list | grep -Eq '^mln-(a|b)([[:space:]]|$)'; then
    echo '实验命名空间名称已占用，请先确认归属。' >&2
    exit 1
fi
ip netns add mln-a
ip netns add mln-b
ip link add name mln-a0 netns mln-a type veth peer name mln-b0 netns mln-b
ip -n mln-a link set dev lo up
ip -n mln-b link set dev lo up
ip -n mln-a address add 192.0.2.1/24 dev mln-a0
ip -n mln-b address add 192.0.2.2/24 dev mln-b0
ip -n mln-a link set dev mln-a0 up
ip -n mln-b link set dev mln-b0 up
SH
```

检查地址与路由，再发送少量 Echo 请求：

```sh
sudo ip -n mln-a -br address show
sudo ip -n mln-b -br address show
sudo ip -n mln-a route show
sudo ip -n mln-b route show
sudo ip netns exec mln-a ping -n -c 3 -W 1 192.0.2.2
```

预期结果：两个 Veth 端点各有指定 IPv4 地址，存在对应的直连路由，Echo 请求能收到响应。此处只有两个直连节点，不需要路由器或 `ip_forward`。若失败，先查接口、地址、邻居与命名空间内的策略，不修改 VM 管理网卡。

## 地址变更与通知

[第 7 章](../../part01-fundamentals/07-iproute2-and-network-configuration.md)关注地址与路由的关系，[第 12 章](../../part01-fundamentals/12-netlink-fundamentals.md)关注同一次操作产生的通知。以下步骤按 iproute2 `v6.1.0` 编写。只在上面创建的 A 端临时增加一个文档地址。

终端 A 先订阅 A 的 IPv4 地址和路由事件，保持运行。监视器启动后可能一直没有输出。

```sh
sudo ip -n mln-a -4 -ts monitor label address route
```

终端 B 在变更前、增加后、删除后分别查询。整块执行，只有成功添加地址后才登记异常退出时的撤销操作。

```sh
sudo sh -eu <<'ADDRESS'
show_state() {
    ip -n mln-a -4 address show dev mln-a0
    ip -n mln-a -4 route show table local
    ip -n mln-a -4 route show table main
}
show_state
ip -n mln-a address add 198.51.100.7/32 dev mln-a0
trap 'ip -n mln-a address del 198.51.100.7/32 dev mln-a0' EXIT
show_state
ip -n mln-a -4 route get 198.51.100.7
ip -n mln-a address del 198.51.100.7/32 dev mln-a0
trap - EXIT
show_state
ADDRESS
```

**预期结果**是中间一次查询比前后两次多了地址和对应的 `local` 路由，`main` 仍有原来的 `192.0.2.0/24`，没有自动新增 `198.51.100.0/24`。单次查找应判定 `.7` 为本地地址。监视器预期能看到地址与路由的增加、删除。按对象、地址和接口核对，不要求通知条数或显示顺序固定。

终端 A 用 `Ctrl+C` 停止监视。此时再启动同一命令不会重放刚才的变化。若添加时报地址已存在，先检查实验是否中断过，不要接管已有配置。确认是本次中断遗留时，只撤销本次添加的 `198.51.100.7/32`，或在实验结束时按下文清理整个自建空间。

## TCP 连接观察

### 1. 先开始抓包与监听

终端 A 抓取 A 端点的双向 TCP 流量，看到抓包监听提示后继续：

```sh
sudo ip netns exec mln-a tcpdump -i mln-a0 -nn -vv -s 0 'tcp port 39004'
```

终端 B 启动[唯一的 TCP 示例程序](tcp_peer.py)作为服务端，等待 `listening` 提示：

```sh
sudo ip netns exec mln-b python3 labs/network-basics/tcp_peer.py server
```

终端 D 检查监听状态及当前已注册的拥塞控制算法：

```sh
sudo ip netns exec mln-b ss -lnt 'sport = :39004'
sudo ip netns exec mln-a cat /proc/sys/net/ipv4/tcp_congestion_control
sudo ip netns exec mln-a cat /proc/sys/net/ipv4/tcp_available_congestion_control
```

查询结果应按实际环境记录，不预设算法名称。服务端的首次等待连接以及连接上的阻塞 I/O 超时均为 120 秒；若等待过久而退出，停止另一端后重新启动本节程序。

### 2. 建连后暂停观察

终端 C 启动客户端，出现提示后暂不按回车：

```sh
sudo ip netns exec mln-a python3 labs/network-basics/tcp_peer.py client
```

此时终端 D 查询连接双方：

```sh
sudo ip netns exec mln-a ss -tina '( sport = :39004 or dport = :39004 )'
sudo ip netns exec mln-b ss -tina '( sport = :39004 or dport = :39004 )'
```

预期结果：连接双方出现 `ESTAB`，服务端另外保留监听 Socket。抓包可观察 SYN、SYN+ACK、ACK；初始序号和选项以实际抓包为准。`ss` 的 RTT、MSS 和 cwnd 等字段用于认识观察入口，本次负载不足以推导拥塞窗口增长规律。

### 3. 半关闭后再次观察

在终端 C 按回车。客户端发送 `hello-tcp` 后调用 `shutdown(SHUT_WR)`，继续接收；服务端读到 EOF 后暂停，暂不在终端 B 按回车。再次执行上面的两条 `ss` 查询。

预期结果：客户端通常处于 `FIN-WAIT-2`，服务端处于 `CLOSE-WAIT`。短暂状态可能无法采样到，以抓包和实际查询共同判断。服务端应收到 9 字节应用载荷并读到 EOF，此时其发送方向仍然可用。

在终端 B 按回车，让服务端发送 `received:hello-tcp` 后关闭。客户端应能在半关闭之后读到这条应用响应，并最终读到 EOF；响应字符串是程序约定的预期值，不是 TCP 自动生成的业务确认。

关闭后立即在终端 D 查询客户端：

```sh
sudo ip netns exec mln-a ss -tna state time-wait '( sport = :39004 or dport = :39004 )'
```

预期正常顺序关闭后可观察客户端 `TIME-WAIT`，但应记录实际现象，不预设持续时间。FIN 和 ACK 可以合并，抓包数量不要求恰好四个。观察完毕在终端 A 用 `Ctrl+C` 停止抓包。

该程序只处理一次连接，使用循环读取到 EOF，避免把一次 `recv` 当作一条完整消息；Socket 由上下文管理器关闭。交互暂停需要终端，不适合直接用于无人值守测试。`SO_REUSEADDR` 仅用于实验监听地址复用，不表示删除了 `TIME-WAIT` 状态。

## 接口状态观察

先确认 TCP 程序和抓包均已结束。记录当前快照，随后在一个终端监听 A 命名空间的链路事件：

```sh
sudo ip -n mln-a -d -s link show dev mln-a0
sudo ip -n mln-b -d -s link show dev mln-b0
sudo ip netns exec mln-a cat /sys/class/net/mln-a0/operstate
sudo ip netns exec mln-a cat /sys/class/net/mln-a0/carrier
sudo ip netns exec mln-a ip monitor link
```

在另一个终端关闭 B 端点，查询 A 端点并尝试通信：

```sh
sudo ip -n mln-b link set dev mln-b0 down
sudo ip -n mln-b link show dev mln-b0
sudo ip -n mln-a link show dev mln-a0
sudo ip -n mln-a -4 address show dev mln-a0
sudo ip -n mln-b -4 address show dev mln-b0
sudo ip netns exec mln-a cat /sys/class/net/mln-a0/carrier
sudo ip netns exec mln-a ping -n -c 1 -W 1 192.0.2.2
```

预期结果：B 端点的管理状态关闭，A 端点仍可有 `<UP>`，但失去下层可用状态，carrier 预期为 `0`。两端接口对象及配置的 IPv4 地址仍存在，Echo 测试预期失败；返回错误的具体文本与事件顺序按实际环境记录。

恢复 B 端点并验证：

```sh
sudo ip -n mln-b link set dev mln-b0 up
sudo ip -n mln-a link show dev mln-a0
sudo ip netns exec mln-a ping -n -c 3 -W 1 192.0.2.2
sudo ip -n mln-a -s link show dev mln-a0
sudo ip -n mln-b -s link show dev mln-b0
```

预期链路状态和通信恢复，收发计数相对最初有所变化；后台报文也可能计入，不要求计数恰好等于 ping 次数。用 `Ctrl+C` 停止 `ip monitor link`。此处观察的是 Veth 的状态规则，不能据此推导物理 PHY 行为。

## 失败诊断

| 现象 | 优先检查 |
| --- | --- |
| 无法创建命名空间或 Veth | 是否在 Linux VM、权限是否足够、内核功能/模块、工具版本、名称冲突 |
| ping 无响应 | 两端接口和地址、所在命名空间、邻居状态、命名空间内过滤策略 |
| TCP 拒绝连接或超时 | 服务端是否在 mln-b 监听、IP/端口、直连验证、程序是否等待超时 |
| `ss` 查不到连接 | 命名空间、过滤条件、程序是否仍在暂停点或已经结束 |
| 抓不到包 | 抓包是否先启动、接口和过滤器是否正确；不要在 VM 管理接口寻找这条流 |
| 抓包提示校验和异常 | 先考虑抓包位置与卸载，不能仅凭本机展示认定线上损坏 |

## 实际结果

**未验证。** 维护检查不代表在 Linux 6.1.194 上成功创建拓扑、收发数据或观察到上述状态。实际运行后按环境表补充原始记录和差异。

## 清理

先在各终端停止本实验 Python、tcpdump 与 `ip monitor` 进程。若程序异常退出，在管理终端查询：

```sh
sudo ip netns pids mln-a
sudo ip netns pids mln-b
```

若仍有 PID，先检查其命令，确认是本实验程序后再逐个停止；不要批量终止未知进程。确认没有本实验残留进程后，只删除自己创建的命名空间：

```sh
sudo ip netns delete mln-a
sudo ip netns delete mln-b
sudo ip netns list
```

最后一个引用释放后，命名空间及其中虚拟设备被清理，删除 Veth 一端也会删除其对端。删除命名空间名称不等于强制停止持有它的进程，因此必须先停止进程。确认列表不再含两个名称；若搭建只成功创建一个，则仅删除那个已确认归属的资源。本实验没有创建持久配置或抓包文件，也不需要恢复 VM 管理接口。

## 参考资料

- [ip-netns(8)](https://man7.org/linux/man-pages/man8/ip-netns.8.html)、[veth(4)](https://man7.org/linux/man-pages/man4/veth.4.html)：创建、状态规则与清理语义。
- [ip-link(8)](https://man7.org/linux/man-pages/man8/ip-link.8.html)、[ip-address(8)](https://man7.org/linux/man-pages/man8/ip-address.8.html)：链路和地址操作。
- [ss(8)](https://man7.org/linux/man-pages/man8/ss.8.html)、[tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html)：Socket 与抓包观察。
- [Python 3.9 Socket 文档](https://docs.python.org/3.9/library/socket.html)：示例接口依据；运行版本待记录。
- [Linux 6.1 Operational States](https://docs.kernel.org/6.1/networking/operstates.html)：接口状态解释。

原有资料于 2026-12-11 查阅。2026-12-14 补查 iproute2 `v6.1.0` 的 [ip-monitor(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-monitor.8?h=v6.1.0)及[项目源码](../../references/projects.md)。协议依据和版本限制见对应章节。
