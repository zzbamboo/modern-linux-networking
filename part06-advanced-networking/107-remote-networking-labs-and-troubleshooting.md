# 第 107 章 异地组网综合实践、直连率与故障排查

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：wireguard-tools `v1.0.20210914`，Tailscale `v1.78.1`，Python 3.9。
> 实验状态：已在 macOS 上用 Python 3.9.6 通过离线比例断言，Linux 与跨站点实验未验证。

## 1. 概述

两端偶尔经过中继，业务是否真的变差？一次连接可能先走中继，随后直连，又在切网后回到中继。统计前先定义一次尝试、观察期限、什么算可用，以及路径变化如何记录。本章看异地组网的验收口径与故障缩小方法。

## 2. 为什么需要先定口径

「直连率」这个数字本身没意义，除非说清分母是什么：是全部尝试、还是已可用的会话；是按期限末状态，还是按全程字节或驻留时间。口径不同，结论可能相反。

## 3. 先打通一个可解释的最小拓扑

按[双端隧道实验](../labs/site-tunnel/README.md)，A 和 B 先用底层地址互相到达，再用 WireGuard 连接两个本地测试地址。逐项记录 A 的路由、对端前缀、握手、R 上的外层 UDP 和 B 的内层请求；改变接收端允许前缀，再恢复。**预期结果**为握手可以仍然有效，而错误源前缀阻止数据交付。

该拓扑固定端点，没有自动发现和中继。评估 Mesh 时另用已有的授权站点，固定一对节点、一个业务目标和相同尝试期限，分别采集同网、跨 NAT、双栈和切网样本。

## 4. 直连率的分母

以下是假设的四次尝试，按统一期限末的业务路径分类，代码仅用来核对计算口径：

```python
from fractions import Fraction

outcomes = ["direct", "relay", "failed", "direct"]
attempts = len(outcomes)
direct = outcomes.count("direct")
usable = direct + outcomes.count("relay")
assert Fraction(usable, attempts) == Fraction(3, 4)
assert Fraction(direct, attempts) == Fraction(1, 2)
assert Fraction(direct, usable) == Fraction(2, 3)
```

全部尝试中的直连成功比例为二分之一，已可用会话中的直连占比为三分之二。实际分母为零时记为无样本。

若关心中继成本，还应按路径累计字节或驻留时间。例如一条会话前 9 分钟走中继、最后 1 分钟直连，按结束时刻归为直连，按时间却有九成在使用中继——期限末状态不能替代全程用量。

## 5. 按第一个异常缩小范围

| 证据 | 继续核对 |
| --- | --- |
| 看不到对端 | 身份有效期、网络归属、策略可见性和控制同步 |
| 节点可达，站点服务失败 | 已接收前缀、地址冲突、输入与转发、后端回程 |
| 中继可用，直连长期失败 | 双侧候选族、出口映射、过滤与路径检查，见[第 98 章](98-nat-behaviors-and-cgnat.md) |
| 小包正常，大包失败 | 双向 MTU、差错返回与封装开销，见[第 78 章](78-overlay-underlay-and-tunnel-forwarding.md) |
| 已直连但应用慢 | 分离建连耗时、稳态吞吐、排队与重传，见[第 119 章](119-network-benchmarks-and-netem.md) |

### 首包体验和中继用量为何不同

定义一次尝试从触发新业务开始，限时 30 秒。若第 1 秒经中继取得首个业务应答、第 8 秒成为直连、第 28 秒又退回中继，则首包用时 1 秒、首次直连用时 8 秒、期限末按中继记录。这条记录可同时贡献一次可用和一次在期限内曾直连；若采样仅每 10 秒轮询，中间切换还可能只看到近似时刻。

## 6. 局限

- **口径决定结论**：全部尝试、已可用会话、期限末、全程用量给出不同数字。
- **采样粒度有限**：轮询间隔会漏掉中间切换的精确时刻。
- **分层不可少**：不同接入网络（同网/跨 NAT/双栈/切网）的样本要分开，否则比例无意义。

## 7. 本章小结

把业务可用率、直连占比和中继用量分开报告。路径变化要保留时间线，故障定位要保留双向证据。

## 8. TODO

- [ ] 按 WAN 类型分组，补记首次可用、首次直连及恢复时延的分布和样本数。

## 9. 参考资料

- 项目与工具 · [WireGuard 工具 v1.0.20210914 的 wg(8)](https://github.com/WireGuard/wireguard-tools/blob/v1.0.20210914/src/man/wg.8)、[Tailscale v1.78.1 的 ping](https://github.com/tailscale/tailscale/blob/v1.78.1/cmd/tailscale/cli/ping.go)、[Python 3.9 fractions](https://docs.python.org/3.9/library/fractions.html)。
- 协议规范 · [RFC 8445](https://www.rfc-editor.org/rfc/rfc8445.html)、[RFC 7680](https://www.rfc-editor.org/rfc/rfc7680.html)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](106-cross-site-routing-addressing-and-dns.md) · [下一章](108-ebpf-model-and-toolchain.md)
