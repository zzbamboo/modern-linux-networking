# 第 23 章 Linux 二层网络综合实验与故障排查

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`、iputils 与 tcpdump 在线手册，Python 3.9 系列 Socket 文档。
> 实验状态：未验证。

## 1. 概述

同样是 A 访问 B 超时，有时 A 根本没有得到 B 的 MAC，有时 A 已经得到地址，第一条单播请求却没离开网桥。本章用[二层交换与 VLAN 隔离实验](../labs/vlan-aware-bridge/README.md)复现两种情形，目标是根据现场证据指出**哪一帧在哪两个观察点之间消失**。

以下推演针对隔离环境中的 Linux 软件网桥，所有现象均为预期结果。实际设备若由交换芯片转发，CPU 侧抓包可能只覆盖部分流量，硬件路径见[第 132 章](../part07-embedded-router/132-dsa-and-bridge-vlan-integration.md)。

## 2. 先定义成功和失败

A 和 C 接在不同 VLAN 的无标签端口，B 从一条带标签链路分别接入两个 VLAN。交换节点不做 IP 路由。一次合格的隔离测试包含三个相互补充的判断。

| 目标 | 测试 | 需要的证据 |
| --- | --- | --- |
| VLAN 10 可用 | A → B 的 `192.0.2.2` | `pa`、`pb` 有同一请求和反向应答 |
| VLAN 20 可用 | C → B 的 `198.51.100.2` | `pc`、`pb` 有同一请求和反向应答 |
| 广播受限 | A → C 的附加地址 `192.0.2.3` | A 确实发出 ARP，`pa` 与 `pb` 看得到这次请求，`pc` 看不到 |

第三项能检验这一方向的广播边界。若要判断双向隔离、已知单播或经网关的访问，还需分别构造对应测试。只记录一行 `ping` 超时无法区分这些情况。

## 3. 用同一帧串起不同观察点

下面是故障定位流程图，假设开始前只清除了 A 到指定目标的动态邻居项，使这轮测试从地址解析开始。

```mermaid
flowchart TD
    S["A 访问 B 的 VLAN 10 地址"] --> Q{"pa 看见 ARP 请求？"}
    Q -->|否| A["查 A 的直连路由、接口与 Veth 对端"]
    Q -->|是| V{"pb 看见同一请求？"}
    V -->|否| P["查入口 PVID、两口成员、状态和广播开关"]
    V -->|是| R{"A 收到 ARP 应答？"}
    R -->|否| B["查 B 的标签与地址，再沿 pb 到 pa 查回程"]
    R -->|是| I{"pa 收到 Echo 请求？"}
    I -->|否| S1["检查 A 的发送与本机过滤"]
    I -->|是| E{"Echo 请求从 pb 发出？"}
    E -->|否| F["查目的 FDB、未知单播泛洪和出口限制"]
    E -->|是| H["查 B 的接收与应答，再单独检查回程"]
```

关联 ARP 时用操作类型、发送端 MAC、发送端和目标 IPv4 地址。关联 Echo 时补上请求或应答、标识符和序号。按[第 15 章](15-ethernet-and-layer2-forwarding.md)的透明桥接模型，同一 Echo 请求经过 `pa` 和 `pb` 时，链路标签可以变化，端点 MAC 与 TTL 应保持一致。

## 4. 两次故障如何区分

| 观察点 | 故障一，`pb` 不学习且不泛洪未知单播，B 的动态项已删除 | 故障二，`pa` 只有 VID 10 和出口去标签标志，没有 PVID |
| --- | --- | --- |
| `pa` 入站 | 看见 ARP，随后看见发给 B 的单播 | 看见无标签 ARP 请求 |
| `pb` | 广播能出去，应答能回来，随后缺少 Echo 请求 | 看不到对应 ARP 请求 |
| A 的邻居表 | 已有 B 的 MAC | 本轮无法解析 B |
| 交换节点 | A 的位置可学到，B 的位置不能重学 | 原有表项可能仍在，入口分类先失败 |
| 最小恢复 | 恢复 `pb` 学习与泛洪，触发 B 回包并查表 | 恢复 `pa` 的 PVID 10，重新解析并确认双向通信 |

尤其要注意第一种故障的中间状态。若只关闭学习，删除旧项后未知单播仍可泛洪，`ping` 可能一直成功。先观察这个状态，再关闭未知单播泛洪，才能看清两个开关的作用。[第 17 章](17-bridge-fdb.md)和[第 19 章](19-vlan-aware-bridge.md)分别解释查表和入口分类。

## 5. 沿异常现象继续排查

| 现象 | 下一项检查 |
| --- | --- |
| 接口已启用，刚接入时仍不通 | 比较载波、`bridge link` 端口状态和[生成树](20-spanning-tree-and-loop-prevention.md)通知，确认是否仍在学习 |
| 一台主机的 MAC 在两个端口来回出现 | 先确认 VID 相同，再与布线、重复地址和[主备切换](22-bonding-and-lacp.md)时刻对照 |
| 小包正常，大包失败 | 核对路径 MTU、标签层数与设备支持的帧长，再检查[分片和路径 MTU](../part03-layer3/28-fragmentation-pmtu-and-mss.md) |
| 单播正常，组播异常 | 查主机订阅、报告进入的 VLAN、[MDB 与查询器](21-multicast-snooping-and-mdb.md)，用同 VLAN 非成员口作对照 |
| 端口、地址与查表都正确，却缺少某个方向的帧 | 复核抓包点、过滤表达式、驱动卸载和[过滤规则](../part04-linux-router/39-netfilter-packet-path.md)，再到相邻节点验证 |

修改配置前保留快照，特别是学习表与邻居状态。重建网桥会同时改变多项条件，容易丢掉解释原故障的证据。

## 6. 综合实验与记录

搭建、抓包、故障注入、恢复和清理命令统一保存在[实验页](../labs/vlan-aware-bridge/README.md)。按步骤 1～4 建立正常对照，依次完成步骤 5、6，每次恢复成功后再继续。步骤 7、8 独立观察组播成员与经典 STP。链路主备使用[第 22 章独立实验](22-bonding-and-lacp.md)，不向本拓扑增加并行链路。

每轮记录实际内核和工具版本、改动前后的端口表、发起端邻居、带 VID 的 FDB、各抓包点的同一请求和应答，以及恢复后重测结果。**未验证**。停止抓包和订阅进程后，仅清理本次创建的资源。

## 7. 本章小结

用正常通信确认链路可用，用明确发出的测试帧验证隔离。遇到超时先确定失败发生在解析、单播发送还是回程，再选择能解释该段路径的表项或开关。

## 8. TODO

- [ ] 按相同顺序保存正常、故障、恢复三组记录，并核对实际现象与本章推演的差异。

## 9. 参考资料

- iproute2 `v6.1.0` [bridge(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/bridge.8?h=v6.1.0) 与 [ip-neighbour(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-neighbour.8?h=v6.1.0) 用于桥表和邻居状态检查。
- [tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html)、[ping(8)](https://man7.org/linux/man-pages/man8/ping.8.html) 的捕获、显示、TTL 和次数选项。相关源码入口见[内核索引](../references/kernel.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](22-bonding-and-lacp.md) · [下一章](../part03-layer3/24-ipv4-addressing-and-packet-processing.md)
