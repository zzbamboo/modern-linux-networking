# 第 13 章 网络基础观测工具与抓包方法

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已核对常规收发路径中的包套接字观察点。
> 软件与文档版本：iproute2 `v6.1.0`，Linux man-pages 6.20，tcpdump、libpcap 和 Wireshark 在线手册。
> 实验状态：未验证。

## 1. 概述

客户端说已经发送请求，服务端却没有打印消息。下一步该查客户端、网络还是服务程序？

先把问题拆开。程序是否调用了发送接口？报文是否到达选定的观察点？对端协议栈是否确认了这些字节？应用何时才认为请求完整？本章用[第 4 章](04-tcp-connections-and-congestion-control.md)的 TCP 连接来对照这些证据。

## 2. 基本概念

一次观察至少要记录节点、网络命名空间、接口、方向、时间段和过滤条件。对于 TCP，再记下双方地址与端口，区分连接的两条数据流。

| 问题 | 常用入口 | 证据的范围 |
| --- | --- | --- |
| 从哪里发？ | `ip -4 route get`、`ip neigh` | 当前选路与邻居状态，不能还原过去每次转发 |
| 链路有活动吗？ | `ip -s link`、`ethtool -S` | 对比同一接口前后计数，驱动私有统计的含义由驱动定义 |
| 哪个端点在监听或通信？ | `ss -lnt`、`ss -tin` | 当前 TCP 端点和状态，短暂状态可能错过 |
| 某处出现了什么包？ | tcpdump、Wireshark | 指定观察点能捕获并通过过滤器的数据 |
| 程序处理到哪里了？ | 读写返回值、应用日志、协议响应 | 结合程序语义，区分接收字节与业务完成 |

`ss` 的源端口（`sport`）表示本地端口。在服务端查询 `sport = :39004`，在客户端查询这条连接时，服务端端口通常应放在 `dport`。抓包过滤器里的 `src port` 则指**当前报文**的源端口，回复报文的源和目的会对调。

## 3. 工作原理

### 3.1 先选择观察点

以 `mln-a` 访问 `mln-b` 的 TCP 服务为例，先确认 A 端查找结果，再在 A 的 `mln-a0` 和 B 的 `mln-b0` 观察同一连接。若程序其实访问本机地址，应先查[第 9 章](09-veth-dummy-loopback.md)的回环路径。

Linux 的 `-i any` 适合在当前命名空间中寻找流量经过的接口。它不会自动跨越所有命名空间，同一个转发包也可能先后出现在多个接口。此时常见的是 Linux cooked 捕获格式，不能直接按以太网首部的位置解释字节。要逐跳比较 MAC 地址，明确指定以太网接口并显示链路层信息。

观察方向也随接口改变。同一个请求对 `mln-a0` 是出站，对 `mln-b0` 是入站。一个只看出站的 B 端捕获只能用来观察应答等反向数据。在支持该功能的接口上可以用 tcpdump 的 `-Q in` 或 `-Q out` 限定方向；需要确认缺失发生在哪一侧时，先让两处都捕获双向。见 [pcap_setdirection(3PCAP)](https://www.tcpdump.org/manpages/pcap_setdirection.3pcap.html)。

### 3.2 先抓什么，后看什么

| 意图 | tcpdump 捕获过滤器 | Wireshark 显示过滤器 |
| --- | --- | --- |
| 观察双向 TCP 服务流量 | `tcp port 39004` | `tcp.port == 39004` |
| 只看发往 B 的请求方向 | `tcp and dst host 192.0.2.2 and dst port 39004` | `ip.dst == 192.0.2.2 and tcp.dstport == 39004` |
| 同时检查 ARP 和 IPv4 ICMP | `arp or icmp` | `arp or icmp` |

tcpdump 使用 libpcap 的捕获过滤语法。组合条件时用括号明确范围，再用 Shell 单引号包裹整个表达式，例如 `'arp or (icmp and host 192.0.2.2)'`。若只捕获 TCP，就无法从这份记录判断此前的 ARP 解析是否成功。

Wireshark 显示过滤器决定已捕获报文中显示哪些。取消显示过滤可以重新查看其他包，无法恢复捕获时已经排除的包。语法分别见 [pcap-filter(7)](https://man7.org/linux/man-pages/man7/pcap-filter.7.html) 和 [Wireshark 显示过滤器指南](https://www.wireshark.org/docs/wsug_html_chunked/ChWorkBuildDisplayFilterSection.html)。

每包截取长度（Snapshot Length，snaplen）还会限制记录中保留的字节。例如一条普通以太网捕获记录省略 FCS、无 VLAN，包含 14 字节链路首部及 60 字节 IPv4 包。若 IPv4 与 TCP 首部各为 20 字节，且捕获只保留 54 字节，记录仍有完整的三个首部，但不包含 TCP 的 20 字节载荷。此时序号、确认号依然可读，应用内容则无法从这份记录还原。读文件时可对照捕获长度与原始长度字段。长度口径见[第 2 章](02-network-models-and-encapsulation.md)与 [pcap-savefile(5)](https://man7.org/linux/man-pages/man5/pcap-savefile.5.html)。

### 3.3 读一条 TCP 流

1. 从握手找出客户端临时端口，先按两端地址和端口锁定连接，再按方向区分请求和响应。
2. 用序号、有效载荷长度和确认号比对字节范围。同一方向若从相对序号 1 开始发送 9 字节，下一期待序号为 10。如果随后还确认了 FIN，则为 11。
3. 回到程序的暂停点，检查发送端是否半关闭、接收端是否已读到 EOF。TCP 确认覆盖了数据，仍可能有字节留在接收队列中。

这里的数字是序号推演。两处抓包若启动时间不同，工具选择的相对序号基准也可能不同。需要时用 tcpdump 的 `-S` 查看绝对序号，并注意两个方向的序号空间彼此独立。

### 3.4 如何用双端证据区分数据丢失和 ACK 丢失

设发送端两次观察到 TCP 相对序号区间 `[1001,1501)`。一种推演是首份数据在途中丢失，接收端只见到重发的一份。另一种是接收端已见第一份、发出了 ACK，但这份 ACK 延迟或丢失，发送端随后再次发送相同区间。只读发送端抓包，两种原因都可能呈现为重传。

在接收端查该区间首次出现的时间，再找确认号至少为 1501 的反向包。若接收端已发、发送端未见，调查反向路径和采集丢包；若接收端只见到后一次发送，还需确认两次抓包的时间段、过滤条件和丢包统计才能指向去程。比较字节区间还能适应分段大小不同的采集点。更完整的定位见[第 120 章](../part06-advanced-networking/120-packet-loss-retransmission-and-latency.md)。

## 4. Linux 实现概览

Linux 上常见的抓包入口是 `AF_PACKET` 包套接字，创建它需要相应的 `CAP_NET_RAW`。在常规发送路径中，内核可以在调用设备发送操作前把包交给观察者。因此，在发送端看见某个包，只能确认它经过该观察点。接口随后仍可能发送失败。

在普通 IPv4 接收路径中，包套接字可以在 IPv4 本地处理前看到入站帧。B 抓到请求，只能确定它经过 B 的捕获点。后面还可能被 IP 或防火墙丢弃，也可能已经被 TCP 确认，正等待应用读取。要收窄范围，可以检查 B 是否发出覆盖该字节范围的 ACK，再对照 B 的 `ss` 接收队列和应用日志。

| 常用参数 | 用途 |
| --- | --- |
| `-i`、`-nn` | 指定接口，以数值查看地址和端口 |
| `-e`、`-vv` | 显示链路层信息和较详细的协议字段 |
| `-s`、`-c` | `-s` 限制每包保留多少字节，`-c` 限制捕获多少个包。前者过小时可能看得到 TCP 首部却读不到应用标识；后者过小时可能在响应到达前就结束采集。`-s 0` 采用工具默认快照长度，仍有上限 |
| `-w`、`-r` | 保存原始捕获记录和离线读取。只保存获授权且确有需要的数据，限制文件访问范围 |

**三种常见误判**

- 抓包显示发送校验和异常。先用 `ethtool -k` 核对卸载能力，并与接收端比较。发送点可能位于校验和最终计算之前。
- 两端包数或单包长度不一致。通用分段卸载（GSO）和通用接收聚合（GRO）可能改变可见的分段边界，优先比较 TCP 字节范围，见[第 63 章](../part05-kernel-networking/63-segmentation-and-checksum-offloads.md)。
- 抓包没看到某段数据。先确认抓包启动时间、接口、方向和过滤条件，停止时检查 tcpdump 报告的内核捕获丢包。捕获端丢记录与业务路径丢包要分开判断。

## 5. 内核源码索引

| Linux `v6.1.194` 入口 | 已核对的内容 |
| --- | --- |
| [`net/packet/af_packet.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/packet/af_packet.c?h=v6.1.194) | `packet_create()` 的能力检查，`packet_rcv()` 和 `tpacket_rcv()` 的包接收处理 |
| [`net/core/dev.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194) | 常规 `xmit_one()` 在设备发送前调用 `dev_queue_xmit_nit()` 交给观察者。接收侧 `__netif_receive_skb_core()` 在相应路径上先处理通用监听者，再按协议分派 |

## 6. 基础实验

按[基础网络隔离实验](../labs/network-basics/README.md)搭建拓扑，执行“TCP 连接观察”。保留原有的 A 端抓包，在启动客户端前额外打开一个终端，在 B 端执行以下命令。

```sh
sudo ip netns exec mln-b tcpdump -i mln-b0 -nn -e -vv -s 0 'tcp port 39004'
```

**预期结果**与判断方法如下，均未验证。

| 暂停点 | 两处捕获和应用应如何相互印证 |
| --- | --- |
| 客户端刚连上 | 两处都能找到同一组地址和端口的握手，`ss` 中能查到连接 |
| 服务端读到 EOF，尚未按回车 | 客户端方向的 9 字节和 FIN 已到达 B。此时没有业务响应符合程序的暂停逻辑 |
| 服务端按回车后 | 反向可见响应字节和关闭过程，客户端应读到完整响应。不要限定分成几个段 |

若 A 有 SYN 而 B 没有，先检查两端是否属于同一对 Veth 及抓包条件。若 B 有 SYN 却没有预期的 SYN+ACK，再看是否返回 RST、服务是否监听在正确地址，以及 B 内的过滤策略。若双向数据都有，继续检查程序如何定界和读取消息。

两处均用 `Ctrl+C` 停止抓包，记录捕获统计，再按共用实验清理。此步骤不写抓包文件。

## 7. 本章小结

抓包前先写清准备验证的判断，再选择接口和过滤器。抓包后按同一连接的字节范围比对两端，最后用 Socket 状态与应用行为解释差异。

## 8. TODO

- [ ] 记录两端实际的截取长度、卸载状态和捕获统计，对照半关闭时的序号与应用暂停点。

## 9. 参考资料

- [packet(7)](https://man7.org/linux/man-pages/man7/packet.7.html)、[tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html)、iproute2 `v6.1.0` [ss(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ss.8?h=v6.1.0)。
- [Linux 6.1 分段卸载](https://docs.kernel.org/6.1/networking/segmentation-offloads.html)、[Wireshark 校验和说明](https://www.wireshark.org/docs/wsug_html_chunked/ChAdvChecksums.html)、[RFC 9293](https://www.rfc-editor.org/rfc/rfc9293.html)。
- 2026-12-18 补查 libpcap 的方向、截取长度与[捕获统计](https://www.tcpdump.org/manpages/pcap_stats.3pcap.html)。在线工具手册版本见[项目资料](../references/projects.md)，实验实际安装版本在对应实验中记录。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](12-netlink-fundamentals.md) · [下一章](14-packet-path-overview.md)
