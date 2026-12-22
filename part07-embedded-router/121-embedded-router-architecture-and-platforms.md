# 第 121 章 嵌入式路由器架构与硬件选型

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Linux `v6.1.194` 的 BPI-R64 设备树，Python 3.9.6。
> 实验状态：已执行离线包率计算，样机性能与功耗未验证。

## 1. 概述

给一台带四个 LAN 口和一个 WAN 口的路由器提出“千兆转发”要求，至少还要说明端点、帧长和必须开启的功能。两台电脑在同一网桥内复制文件，能检验交换能力，却无法回答开启虚拟专用网（VPN）后能否跑满出口。

## 2. 把业务画到板上

沿用[第 37 章](../part04-linux-router/37-linux-router-architecture.md)的网络分区。选型时给每一类业务标出入口、出口、必须经过的处理器和失效后的路径。

| 业务 | 首先核对的资源 | 容易漏掉的约束 |
| --- | --- | --- |
| 同网段有线互访 | 交换矩阵、转发表容量 | 分区隔离、广播复制和表满行为 |
| 跨网段上网 | 片上系统（SoC）的 CPU 口、内存带宽、包处理引擎 | 小包、双向并发、不能卸载的流 |
| 无线接入与 VPN 并行 | 无线总线、加密算力、中断分布 | 外层封装增加包长，持续负载下可能降频 |
| 现场升级和恢复 | 闪存、内存、串口、启动介质 | 写入空间、回退镜像、配置迁移和散热余量 |

例如 BPI-R64 的板级描述把 `wan` 与 `lan0` 到 `lan3` 都放在 MT7531 上。选型表应另列交换芯片到 SoC 的通道，见[第 122 章](122-router-soc-and-hardware-datapaths.md)。再查板级原理图、物料版本、上游驱动和厂商维护周期，确认哪些能力依赖专有固件。

## 3. 从比特率换算包率

以无额外封装的全双工以太网单方向为例。帧长从目的地址算到帧校验序列（FCS），不含前导码与帧开始定界符的 8 字节，也不含最小帧间隔的 12 字节时间。按连续发送估算，线速包率为 `线速 bit/s ÷ [8 × (帧长 + 20)]`，帧格式见[第 15 章](../part02-layer2/15-ethernet-and-layer2-forwarding.md)。

```python
def wire_pps(frame_bytes):
    return 1_000_000_000 / (8 * (frame_bytes + 8 + 12))

assert round(wire_pps(64)) == 1_488_095
assert round(wire_pps(1518)) == 81_274
assert round(1_200_000_000 / wire_pps(64)) == 806
assert round(1_200_000_000 / (2 * wire_pps(64))) == 403
```

同为 1 Gbit/s，短帧每秒需要处理的包数约为长帧的 18.3 倍。该算例只给出负载上界。抓包工具可能看不到 FCS，还可能看到合并后的报文，不能直接拿捕获长度代入。

### 用回退路径估算处理预算

假设某条软件转发路径的主要工作集中在一个 1.2 GHz 核上，64 字节帧单向线速只给每帧约 806 个 CPU 周期。若两个方向都达到相同包率并由同一核处理，每帧预算约减半。这个除法用于在选型时估算量级，实际还要计入中断、缓存缺失、内存搬运和其他任务。并行收益取决于流分布、队列和中断能否分散，可用同一速率分别测试单流与多流。

### 让每个选型指标对应一项业务

以一台需要访客隔离、软件整形和站点 VPN 的网关为例。先确认可按 VLAN 交换，再检查整形流量是否仍经过瓶颈队列，最后单测隧道加解密和 MTU。候选板如果只能靠硬件快路径达到目标，要在最不利的**受支持功能组合**下复测软件回退，并为它单独定义最低吞吐、温升和控制面延迟。把同一负载分别跑在冷启动后和温度稳定后，才能判断短时达标是否可以持续。

## 4. 基础验证

用 Python 3 在内存中运行上面的包率和周期断言，无需清理。选板时为两种帧长各填一行，列出纯交换、软件路由和加密隧道的必经资源。按[第 137 章](137-embedded-router-integration-and-validation.md)的方法在相同外壳和供电下复测。**预期结果**是不同路径可能先耗尽不同资源，应分别保存包率、接收端有效吞吐、温度与频率。

## 5. 本章小结

选型的交付物是一张能在样机上复核的业务表。每项吞吐承诺都要有明确方向、帧长、功能组合和持续时间。

## 6. TODO

- [ ] 选两块候选板，补充同负载下的软件回退性能、峰值内存和热稳态功耗。

## 7. 参考资料

- Linux `v6.1.194` · [`arch/arm64/boot/dts/mediatek/mt7622-bananapi-bpi-r64.dts`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/arch/arm64/boot/dts/mediatek/mt7622-bananapi-bpi-r64.dts?h=v6.1.194#n122)、[`arch/arm64/boot/dts/mediatek/mt7622.dtsi`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/arch/arm64/boot/dts/mediatek/mt7622.dtsi?h=v6.1.194#n964)。
- 测试条件与测量口径 · [RFC 9411](https://www.rfc-editor.org/rfc/rfc9411.html)、[RFC 2544](https://www.rfc-editor.org/rfc/rfc2544.html)、[iperf3 调用手册](https://software.es.net/iperf/invoking.html)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](../part06-advanced-networking/120-packet-loss-retransmission-and-latency.md) · [下一章](122-router-soc-and-hardware-datapaths.md)
