# 透明接入对照实验

> 状态：步骤已编写，Linux 网络实验未验证。
> 对应章节：[第 86 章](../../part06-advanced-networking/86-transparent-proxy-redirect.md)、[第 87 章](../../part06-advanced-networking/87-transparent-proxy-tproxy.md)、[第 93 章](../../part06-advanced-networking/93-transparent-proxy-gateway-engineering.md)。

## 目标与环境

每轮让 A 新建一条到 B 的 IPv4 TCP 连接，分别由 B 或 R 的[固定应答程序](probe.py)回答。程序只处理实验地址，不连接上游。它打印已接受连接的本地地址，REDIRECT 模式额外读取转换前目的。两个选项号取自 Linux `v6.1.194` 的 [in.h](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/in.h?h=v6.1.194#n115) 和 [netfilter_ipv4.h](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/netfilter_ipv4.h?h=v6.1.194#n52)。

在自有隔离 Linux 虚拟机按[单跳实验](../ipv4-forwarding/README.md)新建三节点，完成转发基线后停止抓包。要求 Linux 6.1.194 支持连接跟踪、NAT、nftables 的 REDIRECT、TPROXY 和策略路由。使用 sudo、Python 3.9 或更新版本、iproute2、nftables。发行版、架构、实际版本与日期待记录。所有终端从仓库根目录执行。

```sh
sudo ip netns exec mln-router nft list ruleset
sudo ip -n mln-router -4 rule show
sudo ip -n mln-router -4 route show table all
```

只在新建的 R 规则集为空、优先级 1087、表 187 和标记位 `0x100` 空闲时继续。逐条操作，任何添加失败都停止，记录本次成功创建的资源。不同轮次不要复用旧连接。

## 1. 直达基线

终端 B 启动服务，保持到实验结束。

```sh
sudo ip netns exec mln-right python3 labs/proxy-ingress/probe.py direct
```

看到就绪提示后在管理终端定义本次会话的探测函数。后面每次调用都创建新套接字。

```sh
request_from_left() {
    sudo ip netns exec mln-left python3 labs/proxy-ingress/probe.py request
}
request_from_left
```

**预期结果**为 A 收到 `direct`，B 的本地端点为 `198.51.100.2:8080`。

## 2. REDIRECT

另开终端 R 启动服务，等待就绪。

```sh
sudo ip netns exec mln-router python3 labs/proxy-ingress/probe.py redirect
```

管理终端只对本次请求做地址转换。

```sh
sudo ip netns exec mln-router nft -f - <<'NFT'
create table ip mln86
table ip mln86 {
    chain pre {
        type nat hook prerouting priority dstnat; policy accept;
        iifname "r0" ip saddr 192.0.2.1 ip daddr 198.51.100.2 tcp dport 8080 counter redirect to :18080
    }
}
NFT
request_from_left
sudo ip netns exec mln-router nft list table ip mln86
```

**预期结果**为 A 收到 `redirect`。R 的本地端点为 `192.0.2.254:18080`，原始目的仍是 B。读取失败时保留错误，核对跟踪状态。确认表属本轮后执行以下命令并在终端 R 用 `Ctrl+C` 停止监听。

```sh
sudo ip netns exec mln-router nft delete table ip mln86
```

## 3. TPROXY 与停止监听

终端 R 切换为透明监听。

```sh
sudo ip netns exec mln-router python3 labs/proxy-ingress/probe.py tproxy
```

管理终端先验证查路，再安装接管规则。专用表只包含 B 的主机路由。使用 `iif r0` 限定查表方向。此处没有其他标记用户。

```sh
sudo ip -n mln-router -4 route add local 198.51.100.2/32 dev lo table 187
sudo ip -n mln-router -4 rule add pref 1087 iif r0 fwmark 0x100/0x100 lookup 187
sudo ip -n mln-router -4 route get 198.51.100.2 from 192.0.2.1 iif r0
sudo ip -n mln-router -4 route get 198.51.100.2 from 192.0.2.1 iif r0 mark 0x100
sudo ip netns exec mln-router nft -f - <<'NFT'
create table ip mln87
table ip mln87 {
    chain pre {
        type filter hook prerouting priority mangle; policy accept;
        iifname "r0" ip saddr 192.0.2.1 ip daddr 198.51.100.2 tcp dport 8080 jump test_proxy
    }
    chain test_proxy {
        counter
        tcp dport 8080 tproxy to 192.0.2.254:18080 meta mark set 0x100 counter accept
        counter drop
    }
}
NFT
request_from_left
sudo ip netns exec mln-router nft list table ip mln87
```

**预期结果**为无标记选 `r1`，带标记命中 `local`。A 收到 `tproxy`，R 接受连接后的本地端点仍是 `198.51.100.2:8080`。将入口计数与位于 `tproxy` 之后的成功计数区分开，两者都按包增长。表在规则事务中以 `create` 独占创建，已有同名表时应停止检查归属。

在 R 终端按 `Ctrl+C` 停止透明监听，保持 B 服务。先读取一次计数，再运行 `request_from_left` 并复查列表。**预期结果**为新连接超时，尝试和兜底丢弃计数增长，成功计数在无其他测试流时保持不变，B 没有新连接。若 B 接到了请求，检查入口条件和实际路径。本轮覆盖 LAN 入站的 IPv4 TCP。

## 实际结果与清理

未验证。只对本次成功添加且仍归本实验的对象执行对应删除。若在第二轮中断，先按第二轮说明删除 `mln86`。第三轮按下列顺序清理。

```sh
sudo ip netns exec mln-router nft delete table ip mln87
sudo ip -n mln-router -4 rule del pref 1087 iif r0 fwmark 0x100/0x100 lookup 187
sudo ip -n mln-router -4 route del local 198.51.100.2/32 dev lo table 187
sudo ip netns exec mln-router nft list ruleset
sudo ip -n mln-router -4 rule show
sudo ip -n mln-router -4 route show table all
```

停止所有实验监听器，关闭管理终端中的探测函数所在会话。按单跳实验检查 PID 并删除本次三个命名空间，残留连接跟踪状态随之释放。

依据见 [Python socket](https://docs.python.org/3.9/library/socket.html)、[Linux 透明代理说明](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/tproxy.rst?h=v6.1.194)和 [nftables v1.0.6 语句](https://git.netfilter.org/nftables/tree/doc/statements.txt?h=v1.0.6)。
