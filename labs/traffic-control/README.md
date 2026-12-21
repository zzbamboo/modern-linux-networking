# 分类、整形与故障注入实验

> 状态：步骤已编写，Linux 实验未验证。
> 对应章节：[第 75 章](../../part06-advanced-networking/75-traffic-control-and-actions.md)、[第 76 章](../../part06-advanced-networking/76-queueing-shaping-and-aqm.md)、[第 119 章](../../part06-advanced-networking/119-network-benchmarks-and-netem.md)、[第 120 章](../../part06-advanced-networking/120-packet-loss-retransmission-and-latency.md)。

## 目标与环境

区分分类计数、令牌不足、固定等待与随机丢弃。复用[IPv4 单跳实验](../ipv4-forwarding/README.md)的 A → R → B。在 R 的 `r0` 入口分类，在 `r1` 出口改变发往 B 的服务条件。B 返回 A 走 `r0` 出口，不经过同一个根队列。

在自有隔离虚拟机按单跳实验新建拓扑，确认两组探测正常后停止原抓包。目标 Linux 6.1.194，需支持 `clsact`、`flower`、通用动作、TBF 与 netem。需 sudo、完整 iproute2、iputils、iperf3 和 tcpdump。记录实际发行版、架构、内核配置、CPU 分配、MTU、卸载、工具版本与日期。以下参数仅为实验输入。

## 1. 检查归属并观察分类

管理终端定义两个函数供本次使用。每一步单独运行。只在本次全新命名空间、没有既有入口挂点、`r1` 根为默认 `noqueue` 时继续。添加失败立即停止，不执行针对他人配置的删除。

```sh
router_tc() {
    sudo ip netns exec mln-router tc "$@"
}
probe_right() {
    sudo ip netns exec mln-left ping -4 -n -c 8 -W 2 198.51.100.2
}
router_tc -s qdisc show dev r0
router_tc -s qdisc show dev r1
router_tc qdisc add dev r0 clsact
router_tc filter add dev r0 ingress protocol ip pref 75 flower skip_hw dst_ip 198.51.100.2/32 ip_proto icmp type 8 action pass
router_tc -s filter show dev r0 ingress
sudo ip netns exec mln-left ping -4 -n -c 3 -W 2 192.0.2.254
router_tc -s filter show dev r0 ingress
probe_right
router_tc -s filter show dev r0 ingress
```

**预期结果**为探测 R 时匹配计数不增，探测 B 时动作统计增加。`type 8` 将范围限定为 IPv4 Echo Request，`skip_hw` 要求走软件分类。统计的是通过入口的请求，即使后续出口丢弃，入口计数也可增加。确认 `clsact` 由本轮创建且没有其他使用者后撤销。

```sh
router_tc qdisc del dev r0 clsact
router_tc qdisc show dev r0
```

## 2. 定义每轮相同的测量

先在 `r1` 保持默认队列时做一轮基线。之后每次更改队列，都重复本节。需要逐包关联时，在 A 的 `a0` 与 B 的 `b0` 同时观察，两个终端分别运行。

```sh
sudo ip netns exec mln-left tcpdump -i a0 -nn -S -s 128 'tcp port 5201'
```

```sh
sudo ip netns exec mln-right tcpdump -i b0 -nn -S -s 128 'tcp port 5201'
```

先在管理终端运行 `probe_right` 记录空载 RTT，再在 B 服务终端启动一次性服务。新一轮需重新启动。

```sh
sudo ip netns exec mln-right iperf3 -s -1 -B 198.51.100.2
```

确认服务就绪，在 A 负载终端启动有速率上限的单条 TCP 数据流。

```sh
sudo ip netns exec mln-left iperf3 -c 198.51.100.2 -B 192.0.2.1 -t 15 -b 8M
```

负载开始前读一次 `r1` 队列作为本轮计数基线。确认数据流已开始后，立即在管理终端观察。若八次负载探测尚未结束而数据流提前停止，将这轮标为采样窗口重叠不足。负载结束、积压归零后再次单独读取队列累计统计。区分 iperf3 的控制连接和数据连接，按源端口、方向和序号区间关联。

```sh
router_tc -s qdisc show dev r1
sudo ip netns exec mln-left ss -tin
probe_right
router_tc -s qdisc show dev r1
sudo ip netns exec mln-left ss -tin
```

每轮记录条件、两端速率、TCP 重传、空载和负载 RTT、未应答数、`backlog` 快照及 `drops` 和 `overlimits` 增量。抓包用 `Ctrl+C` 结束并记录捕获损失。小样本仅用于机制观察，正式基准需增加样本和重复轮次。

## 3. 每轮只安装一种根队列

只在确认上一轮根队列已清理后运行对应的**一条**添加命令。每次先用 `router_tc -s qdisc show dev r1` 核对类型与句柄，再重复第 2 节并按第 4 节移除。

### A. 限制发送速率

```sh
router_tc qdisc add dev r1 root handle 76: tbf rate 4mbit burst 32kb latency 100ms
```

**预期结果**为发送需求持续超过整形速率时，队列可能积压，`overlimits` 增长不要求同步出现丢弃。`latency` 用于确定队列容量，不能保证端到端时延。

### B. 只增加单向延迟

```sh
router_tc qdisc add dev r1 root handle 119: netem delay 30ms
```

**预期结果**为空载往返时间相对基线约多一段 30 ms 等待。实际存在调度误差。若延迟变化接近两段，检查反向出口是否也安装了规则。

### C. 只增加随机丢弃

```sh
router_tc qdisc add dev r1 root handle 120: netem loss random 1%
```

**预期结果**为有足够发送样本时可能观察到队列丢弃和 TCP 恢复。随机样本不保证恰好丢失 1%，短 ping 序列也可能全部成功。卸载可能使一个排队对象对应多个线上段，不能将两个计数直接相减。

## 4. 恢复、清理与实际结果

每一轮先结束流量和抓包。只在确认当前根仍为本轮创建的句柄和类型时，逐条执行。

```sh
router_tc -s qdisc show dev r1
router_tc qdisc del dev r1 root
router_tc qdisc show dev r1
```

恢复 `noqueue` 后才进入下一轮。最后再测一轮默认基线。若中途停止，检查并移除本次遗留的 `clsact`，结束测试服务和抓包，按单跳实验核对 PID 与删除本次命名空间。关闭本次终端即可清除函数。

未验证，尚无测量值。若恢复后仍异常，保留原始记录，检查虚拟机调度、采集损失与残留负载。

依据见 iproute2 `v6.1.0` 的 [flower](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-flower.8?h=v6.1.0)、[TBF](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-tbf.8?h=v6.1.0)、[netem](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/tc-netem.8?h=v6.1.0)、[iperf3 手册](https://software.es.net/iperf/invoking.html)与 [tcpdump 手册](https://man7.org/linux/man-pages/man8/tcpdump.8.html)。
