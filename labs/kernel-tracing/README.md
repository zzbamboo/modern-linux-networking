# 内核收发跟踪与回归实验

> 状态：步骤和脚本已编写，Linux 实验未验证。
> 对应章节：[第 61 章](../../part05-kernel-networking/61-packet-receive-path.md)、[第 62 章](../../part05-kernel-networking/62-packet-transmit-path.md)、[第 66 章](../../part05-kernel-networking/66-ipv4-stack-internals.md)、[第 74 章](../../part05-kernel-networking/74-kernel-network-debugging-and-regression.md)。

## 目标

让同一台路由器 R 依次接收发给自己、需要转发和跳数不足的 IPv4 Echo 请求。用两侧抓包确认是哪一个包，用 tracefs 的四个事件判断内核在哪个设备接收、提交和调用发送方法。用第三组检查观察方法能否识别一个已知不会被转发的请求。

## 环境与资源

| 项目 | 前提与待记录内容 |
| --- | --- |
| 试验机 | 自有或授权的独占 Linux 虚拟机，保留控制台。按[第 5 章](../../part01-fundamentals/05-network-lab-environment.md)记录日期、发行版、架构和工具版本 |
| 内核 | 目标 Linux 6.1.194。保存实际 release、提交、配置与差异。需单跳实验所列能力、事件跟踪支持和可写的 tracefs 实例目录。核对 `CONFIG_TRACING`、`CONFIG_EVENT_TRACING`、`CONFIG_TRACEPOINTS` 及实际可见事件 |
| 工具与权限 | iproute2 `v6.1.0`、支持 `-e` 的 iputils `ping`（参考版本 `20250605`），另需 tcpdump、sysctl、POSIX Shell、grep 和 `sudo` 权限。实际安装版本待记录 |
| 资源 | 复用 `mln-left`、`mln-router`、`mln-right`，每次采集临时增加一个 `mln-net-进程号` 跟踪实例 |

tracefs 观察整台虚拟机。实例隔离跟踪配置和缓冲区，网络命名空间不会限制它能看到哪些设备。确认其他空间没有同名 `r0`、`r1`，不要在共享宿主机操作。此实验不需要修改全局跟踪开关、清空全局缓冲或关闭其他跟踪会话。

## 搭建与操作

### A. 建立单跳路径

按[IPv4 本地交付与单跳转发实验](../ipv4-forwarding/README.md)步骤 1、2 建立并查询路径。R 左侧 `r0` 连接 A，右侧 `r1` 连接 B。保持默认队列，不叠加防火墙、地址转换或流表实验。按步骤 3 在两个终端分别启动抓包，保持两个终端运行。先按原步骤发送两组请求预热邻居并确认双向可达，单独标注预热时段。

### B. 先看运行内核提供的字段

在同一虚拟机的管理终端进入本仓库根目录。先确认 `/sys/kernel/tracing` 已挂载为 tracefs，再读取四个事件的格式。

```sh
grep ' /sys/kernel/tracing tracefs ' /proc/mounts
sudo ls -ld /sys/kernel/tracing/instances
for event in netif_receive_skb net_dev_queue net_dev_start_xmit net_dev_xmit; do
    sudo cat "/sys/kernel/tracing/events/net/$event/format"
done
```

若该位置没有挂载或没有实例支持，停止采集，核对虚拟机内核配置与挂载方式。不要将脚本指向全局事件目录。核对四个事件都提供 `name` 字段。这里输出格式中的 `dev=` 对应过滤表达式中的 `name`，与 NAPI 事件的 `dev_name` 不同。

### C. 分三次采集

先阅读[采集脚本](observe.sh)。每次创建新实例，关闭该实例记录并读取当前跟踪时钟，按 `name` 过滤两侧接口，再启用四个事件。只在运行探测期间记录。停止记录后读取 `trace` 和每 CPU 缓冲统计，读完后输出 `capture_complete=1`，退出时移除本次实例。脚本沿用已配置的网络路径。

逐条执行。每次完成后记下该组两侧抓包的 ICMP 标识符与序号。日志目录由普通用户创建，失败时不要继续，原始输出保留在本机忽略目录中。

```sh
mkdir -p labs/kernel-tracing/output
run=$(mktemp -d labs/kernel-tracing/output/run.XXXXXX) || exit 1
printf '%s\n' "$run"
sudo sh labs/kernel-tracing/observe.sh local > "$run/local.log" 2>&1
cat "$run/local.log"
sudo sh labs/kernel-tracing/observe.sh forward > "$run/forward.log" 2>&1
cat "$run/forward.log"
sudo sh labs/kernel-tracing/observe.sh ttl > "$run/ttl.log" 2>&1
cat "$run/ttl.log"
```

采集成功时脚本返回 `ping` 的退出状态，第三组无 Echo 应答时预期返回 1。每组先查 `capture_complete=1` 和错误输出，再核对 `ping_exit` 及抓包。勿在启用遇错即退的外层脚本里连跑三组。若任一组报配置、权限或事件字段错误，排查后用新日志目录重新开始。

## 验证与预期结果

| 组别 | R 左侧抓包 | R 右侧抓包 | 事件对照 |
| --- | --- | --- | --- |
| `local`（Echo ID 52074） | A 发往 R 的请求及 R 的应答 | 无对应请求 | `r0` 接收，随后 `r0` 发送 |
| `forward`（Echo ID 52174） | A 发往 B 的请求，TTL 为 8，随后有应答 | 同一请求，TTL 为 7，以及 B 的应答 | 请求方向 `r0` 接收，`r1` 提交和发送。应答方向交换接口 |
| `ttl`（Echo ID 52274） | TTL 为 1 的请求，在允许报告时有 R 返回的 ICMP 超时差错 | 无对应请求 | `r0` 接收，差错可伴随 `r0` 发送，缺少该请求对应的 `r1` 提交 |

- 比较请求的源、目的、ICMP 标识符和序号。超时差错要核对其引用的原包。不要用 `ping` 打印的应答 TTL 推断请求在 R 处的 TTL。
- 跟踪事件没有 ICMP 标识符，过滤条件仍允许同名设备上的 ARP、IPv6 等流量。先按组、时间、接口和方向缩小范围，再参考长度与 skb 地址。不要把每个事件都算成一次 Echo。
- `net_dev_queue` 在有无排队的分支之前，`net_dev_start_xmit` 与 `net_dev_xmit` 围绕驱动调用，后者的 `rc` 是调用返回值。Veth 无物理发送完成中断。
- 检查 `overrun`、`commit overrun`、`dropped events` 及停止 tcpdump 时报告的丢失情况。有丢失、事件未启用或背景包无法区分时，缺失证据不足以定位丢包，先缩小采集窗口再复测。跨 CPU 比较时间戳前先看日志中的活动跟踪时钟，抓包时间需单独对齐。

## 回归与实际结果

**Linux 实验未验证。** 2026-12-21 在 macOS 通过 `sh -n` 检查。用临时文件模拟三组探测及参数错误、事件字段缺失、统计读取失败和实例清理等分支。用合成抓包核对三个 Echo 标识符、转发后的 TTL 和超时差错引用的原包。尚未访问真实 tracefs 或收发实验报文。

每个版本都从相同的干净拓扑开始，按相同顺序执行预热和三组请求。保存配置、日志以及两侧抓包记录。下表每轮复制一行，明确是否只有内核发生变化。

| 日期与版本 | 配置差异 | 组别与探测退出码 | 两侧报文与 TTL | 最后可确认的事件与返回码 | 采集丢失 | 判断及日志位置 |
| --- | --- | --- | --- | --- | --- | --- |
| 待记录 | 待记录 | 待记录 | 待记录 | 待记录 | 待记录 | 未验证 |

已知可用版本不符合预期时，先检查实验前提。候选版本出现差异时，找出第一个分歧，恢复可用版本重测。若只有时间、CPU 或地址变化，单独保留观察，不直接判断为功能回归。

## 清理

1. 正常退出时脚本通过退出钩子移除自己的实例。用 `sudo ls /sys/kernel/tracing/instances` 对照每份日志首行。若强制中断导致残留，核实进程已退出且路径确属本次，关闭读取该实例的进程，仅向该实例的 `tracing_on` 写入 0，再用 `sudo rmdir` 删除该实例目录。不要递归删除 tracefs 文件。
2. 两个抓包终端按 `Ctrl+C`，按[单跳实验的清理步骤](../ipv4-forwarding/README.md)检查进程并删除本次创建的三个空间。
3. 复核原始日志后按需保留，仅清理本次 `run` 指向的输出目录。

## 参考资料

- Linux `v6.1.194` 的[事件定义](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/trace/events/net.h?h=v6.1.194)、[事件格式和过滤器](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/trace/events.rst?h=v6.1.194)、[实例与缓冲统计](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/trace/ftrace.rst?h=v6.1.194)。
- 探测的标识符、超时和退出状态见 iputils `20250605` 的 [ping(8)](https://man7.org/linux/man-pages/man8/ping.8.html)。
- [第 74 章的调用位置与诊断顺序](../../part05-kernel-networking/74-kernel-network-debugging-and-regression.md)、[用户空间工具索引](../../references/projects.md)。

[实验索引](../README.md) · [版本基线](../../docs/version-baseline.md)
