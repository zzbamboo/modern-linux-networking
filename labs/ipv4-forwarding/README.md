# IPv4 本地交付与单跳转发实验

> 状态：步骤已编写，未验证。
> 对应章节：[第 1 章](../../part01-fundamentals/01-linux-network-overview.md)、[第 2 章](../../part01-fundamentals/02-network-models-and-encapsulation.md)、[第 13 章](../../part01-fundamentals/13-network-observation-and-packet-capture.md)、[第 14 章](../../part01-fundamentals/14-packet-path-overview.md)。

## 目标

从 A 发出两组 ICMP Echo 请求。第一组发给路由器 R，第二组经 R 发给 B。在 R 的两个接口同时抓包，判断哪一次由 R 自己回答，哪一次由 R 转交，并核对同一请求的以太网地址、IP 地址和生存时间（TTL）。

## 环境与前置条件

| 项目 | 要求或实际记录 |
| --- | --- |
| 环境 | 自有或授权的隔离 Linux 虚拟机，保留控制台。发行版、架构、内核来源和运行日期待记录 |
| 内核 | 目标 Linux 6.1.194，需网络命名空间、Veth、IPv4、包套接字和可写的 IPv4 转发参数 |
| 工具 | iproute2、iputils ping、tcpdump、sysctl、POSIX Shell。实际版本按[第 5 章](../../part01-fundamentals/05-network-lab-environment.md)记录，另记 `sysctl --version` |
| 权限 | 专用虚拟机内使用 `sudo`，允许管理网络命名空间、配置链路、修改实验节点参数和抓包 |
| 验证状态 | 未验证，无实测输出或抓包文件 |

## 拓扑与资源归属

```text
A (mln-left)          R (mln-router)                         B (mln-right)
a0       <--- Veth ---> r0                r1 <--- Veth ---> b0
192.0.2.1/24            192.0.2.254/24    198.51.100.254/24  198.51.100.2/24
```

每个节点都有独立的 `lo`。地址取自 [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html)。只为对侧网段添加路由，不使用默认路由、网桥或地址转换。两对 Veth 都不接入管理网络。以下在同一台虚拟机的三个终端中操作。

## 搭建与操作

### 1. 在管理终端创建三个节点

整块执行。首先检查名称冲突，只有成功创建的名称才会被记录。搭建中途失败时，退出钩子只清理本次创建的空间。成功后保留拓扑供多终端观察。若出现错误，停止后续操作。

```sh
sudo sh -eu <<'SETUP'
created=""
cleanup_incomplete_setup() {
    for ns in $created; do
        ip netns del "$ns" || echo "请核对残留空间 $ns" >&2
    done
}
trap cleanup_incomplete_setup EXIT
if ip netns list | grep -Eq '^mln-(left|router|right)([[:space:]]|$)'; then
    echo '实验名称已被占用，请核对归属。' >&2
    exit 1
fi
for ns in mln-left mln-router mln-right; do
    ip netns add "$ns"
    created="$ns $created"
    ip -n "$ns" link set lo up
done
ip link add name a0 netns mln-left type veth peer name r0 netns mln-router
ip link add name b0 netns mln-right type veth peer name r1 netns mln-router
configure_port() {
    ip -n "$1" link set dev "$2" up
    ip -n "$1" address add "$3" dev "$2"
}
configure_port mln-left a0 192.0.2.1/24
configure_port mln-router r0 192.0.2.254/24
configure_port mln-router r1 198.51.100.254/24
configure_port mln-right b0 198.51.100.2/24
ip -n mln-left route add 198.51.100.0/24 via 192.0.2.254 dev a0
ip -n mln-right route add 192.0.2.0/24 via 198.51.100.254 dev b0
ip netns exec mln-router sysctl -w net.ipv4.ip_forward=1
trap - EXIT
SETUP
```

只在 **R 的网络命名空间** 内开启 IPv4 转发。切换该参数还可能改变相关接口的 IPv4 设置，不要在管理网络上执行同样的修改。

### 2. 查控制状态

```sh
for ns in mln-left mln-router mln-right; do
    printf '%s\n' "$ns"
    sudo ip -n "$ns" -br link show
    sudo ip -n "$ns" -4 route show
done
sudo ip netns exec mln-router sysctl net.ipv4.ip_forward
sudo ip -n mln-left -4 route get 198.51.100.2
sudo ip -n mln-router -4 route get 192.0.2.254 from 192.0.2.1 iif r0
sudo ip -n mln-router -4 route get 198.51.100.2 from 192.0.2.1 iif r0
sudo ip -n mln-right -4 route get 192.0.2.1
```

记录四个端点的 MAC 地址。预期 A 访问 B 以 R 的 `r0` 为网关，B 返回 A 以 R 的 `r1` 为网关。R 上两个带 `iif r0` 的查询都模拟从左侧进入，前者命中本地地址，后者选择 `r1`。这些查询本身不会发出 Echo 请求。

### 3. 在 R 的两侧分别抓包

终端 1 观察左侧。

```sh
sudo ip netns exec mln-router tcpdump -i r0 -nn -e -vv -s 0 'icmp'
```

终端 2 观察右侧。

```sh
sudo ip netns exec mln-router tcpdump -i r1 -nn -e -vv -s 0 'icmp'
```

两个终端都出现监听提示后，回到管理终端。先发第一组，核对两个观察点，再发第二组。用 `-t 8` 固定请求的初始 TTL。

```sh
sudo ip netns exec mln-left ping -4 -n -t 8 -c 2 -W 1 192.0.2.254
sudo ip netns exec mln-left ping -4 -n -t 8 -c 2 -W 1 198.51.100.2
```

## 验证与预期结果

只对照相同类型、源和目的 IP、ICMP 标识符与序号的报文，同时参考时间。下面的 TTL 数字来自命令参数及 Linux 普通转发逻辑。

| 流量 | R 的 `r0` | R 的 `r1` |
| --- | --- | --- |
| A 请求 R | 收到请求，TTL 为 8，目的 MAC 属于 `r0` | 无对应请求 |
| R 回答 A | 发出由 R 新生成的 Echo Reply | 无对应应答 |
| A 请求 B | 收到请求，TTL 为 8，MAC 从 `a0` 到 `r0` | 发出同一请求，TTL 为 7，MAC 从 `r1` 到 `b0` |
| B 回答 A | 发出应答，TTL 比右侧入站值少 1 | 收到 B 发出的应答，起始 TTL 按实际环境记录 |

第二组请求经过 R 时，源 IP 仍为 `192.0.2.1`，目的 IP 仍为 `198.51.100.2`。应答是 B 新生成的包。A 上 `ping` 打印的 TTL 属于返回包，不能拿它直接验证请求的 8 → 7。

| 现象 | 下一步 |
| --- | --- |
| 第一组就没有应答 | 检查 A、R 左侧地址、接口状态和邻居。当前过滤器只抓 ICMP，必要时在左侧改用 `'arp or icmp'` |
| 第二组在左侧有请求，右侧没有 | 核对 R 的转发状态、入站查找、过滤策略及 `r1` 的邻居解析 |
| 右侧有请求，无应答 | 检查 B 的本地地址、Echo 响应策略和返回 A 的路由 |
| 右侧有应答，左侧没有 | 对调源、目的与入接口检查 R 的反向查找，核实过滤策略和两处捕获统计 |

## 实际结果

未验证。以上为普通 IPv4 单播、无地址改写且相关策略允许通信时的预期结果。

## 清理

先在两个抓包终端用 `Ctrl+C` 停止 tcpdump。检查是否还有使用者。

```sh
for ns in mln-left mln-router mln-right; do
    sudo ip netns pids "$ns"
done
```

有 PID 时先确认进程归属，逐个停止自己的实验进程。**仅在本次搭建成功、三个名称均属于本次实验时**执行整段删除命令。若搭建被强制中断，只删除经核实的残留名称。

```sh
sudo ip netns del mln-left
sudo ip netns del mln-right
sudo ip netns del mln-router
sudo ip netns list
```

确认三个名称消失。最后一个引用释放后，实验设备、路由和 R 内的转发设置随空间释放。实验不写入持久配置或抓包文件。

## 参考资料

- [RFC 792](https://www.rfc-editor.org/rfc/rfc792.html)、[RFC 1812 第 5.3.1 节](https://www.rfc-editor.org/rfc/rfc1812.html#section-5.3.1)。
- Linux `v6.1.194` [IP 参数说明](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/ip-sysctl.rst?h=v6.1.194)、iproute2 `v6.1.0` [ip-route(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-route.8.in?h=v6.1.0)、[ping(8)](https://man7.org/linux/man-pages/man8/ping.8.html)、[tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html)。

[实验索引](../README.md) · [版本基线](../../docs/version-baseline.md)
