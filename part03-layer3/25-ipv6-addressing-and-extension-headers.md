# 第 25 章 IPv6 地址体系、扩展首部与报文处理

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。已核对长度检查、扩展首部与普通转发。
> 软件与文档版本：iproute2 `v6.1.0`，RFC 4291、RFC 8200、RFC 9673。
> 实验状态：未验证。

## 1. 概述

IPv6 抓包里显示 `Payload Length = 64`，整个 IPv6 包有多长？如果基本首部的 `Next Header` 是 60，能否直接在第 41 个字节读取 UDP 端口？

普通 IPv6 包在 40 字节基本首部之后还有 64 字节，共 104 字节。编号 60 指向目的选项首部，要沿首部链继续读才能定位上层协议。

## 2. 基本概念

IPv6 地址为 128 位，完整写法有八组十六进制数。各组的前导零可省略，连续的全零组可用一次 `::` 压缩。例如 `2001:0db8:0001:0000:0000:0000:0000:0001` 写作 `2001:db8:1::1`。`/64` 表示取高 64 位作为前缀。

| 地址或前缀 | 如何使用 |
| --- | --- |
| `::/128`、`::1/128` | `::` 表示未指定地址，例如地址重复检测时用作邻居请求的源；`::1` 是回环目标，访问它只能验证本机 IPv6 协议路径 |
| `fe80::/10` | 链路本地单播。不同链路可以有相同的 `fe80::1`，使用时可用 `fe80::1%a0` 标明本机接口 |
| `fc00::/7` | 唯一本地地址（ULA）。本地分配使用 `fd00::/8`，站点前缀中的全局标识应按规范生成 |
| `2001:db8::/32` | 本书用于演示全局单播地址的文档前缀，不能据此测试公网连通性 |
| `ff00::/8` | 组播地址。`ff02::1` 面向本链路所有节点，`ff02::2` 面向本链路所有路由器 |

单播（Unicast）交付到一个接口。任播（Anycast）让多个接口使用同一个地址，路由把包送往其中一个，单看地址文本无法辨认任播。组播（Multicast）面向组内成员。IPv6 没有广播地址。

同一接口可以同时持有链路本地地址、手工地址和自动生成的单播地址。判断某个对端是否在链上，需要查看路由和链上前缀状态。链路本地地址作为网关时要同时知道出接口。接口名作用于本机的区域选择，线上首部只携带 128 位地址。

## 3. 工作原理

### 3.1 固定基本首部，逐个读取后续首部

版本、流量类别（Traffic Class）、流标签（Flow Label）占基本首部的前 4 字节。后面是负载长度、下一首部、跳数限制（Hop Limit）和两个 128 位地址。基本首部没有 IPv4 式的首部校验和。

下表是构造的长度示例，偏移从 IPv6 包首字节的 0 开始。假设没有分片。

| 字节偏移 | 对象 | 如何定位下一层 |
| --- | --- | --- |
| 0—39 | IPv6 基本首部 | `Next Header = 60`，从偏移 40 读目的选项 |
| 40—47 | 目的选项（Destination Options） | `Hdr Ext Len = 0`，长度为 `(0 + 1) × 8` 字节。`Next Header = 17` |
| 48—55 | UDP 首部 | 此时才读到源端口、目的端口等字段 |
| 56—103 | UDP 数据 | 共 `64 − 8 − 8 = 48` 字节 |

本例的 UDP Length 字段应为 56，包含 8 字节 UDP 首部与 48 字节数据。IPv6 的 Payload Length 还包含 8 字节目的选项，所以为 64。解析每一步之前都要核对剩余字节。不同扩展首部有各自的长度规则，分片首部固定为 8 字节。`Next Header = 59` 表示没有后续首部。

普通包可按 `40 + Payload Length` 计算。若 Payload Length 为 0 且紧接逐跳选项，需检查 Jumbo Payload 选项。超长数据报（Jumbogram）的长度由该选项给出。非首片即使在分片首部中指明 UDP，也可能没有 UDP 首部，必须根据片偏移解释数据。

### 3.2 哪一跳处理哪些内容

- 逐跳选项（Hop-by-Hop Options，0）若存在，紧跟基本首部。沿途节点对选项的处理取决于配置和能力，不能假定每跳都执行全部选项。
- 路由首部（Routing，43）可指定中间目的节点。目的选项由相应的目的节点处理。普通转发节点无需为了选路遍历所有上层内容。
- 分片首部（Fragment，44）由发起分片的源端加入。普通 IPv6 路由器遇到过大的包会报告长度限制，详见[第 28 章](28-fragmentation-pmtu-and-mss.md)。

目的选项的位置会影响处理者。放在路由首部之前时，基本首部与路由首部指定的目的节点都可处理相应选项。放在靠近上层首部的位置时，选项供最终目的节点处理。分析抓包时结合 Next Header 顺序和设备在路径中的角色。

### 3.3 遇到分片首部时，能否继续找端口

同一份 IPv6 UDP 数据报被源端拆成两片，两个 Fragment 首部都指示后续协议为 UDP。首片偏移为零，携带 UDP 首部；后片偏移非零，起始处已经是原数据报中间的字节。若解析器总在 Fragment 首部之后读取四字节当源、目的端口，第二片看似也会得到两个数字，实际却来自应用载荷。

读包时先用 IPv6 长度和捕获长度限制可访问范围，再沿 Next Header 和扩展首部长度移动；遇到分片就检查偏移。非首片可以记录源、目的和分片标识，与其他片关联后再解释完整的上层数据。缺了首片或重组超时，单个后片不足以还原 UDP 端点。这也是抓包过滤、转发和终点重组需要区别的地方。[RFC 8200 第 4.5 节](https://www.rfc-editor.org/rfc/rfc8200.html#section-4.5)

## 4. Linux 实现概览

从 `ip -6 address show dev a0` 区分 `scope link` 与 `scope global`，再用 `ip -6 route get 2001:db8:2::2` 查看出接口、下一跳和源地址。`scope global` 只描述作用域，无法证明存在到公网的路由。

Linux 在接收阶段检查基本首部和长度，并对紧随其后的逐跳选项作专门处理。本地交付时按后续首部编号分派。普通单播转发会检查并递减 Hop Limit。不要把本地协议分派画成所有转发包都要经过的步骤。

## 5. 内核源码索引

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`net/ipv6/ip6_input.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ip6_input.c?h=v6.1.194) | `ip6_rcv_core()` 对负载长度和逐跳选项的处理，`ip6_protocol_deliver_rcu()` 的本地协议分派 |
| [`net/ipv6/exthdrs.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/exthdrs.c?h=v6.1.194) | 比较 `ipv6_parse_hopopts()`、`ipv6_destopt_rcv()` 与 `ipv6_rthdr_rcv()` |
| [`net/ipv6/ip6_output.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv6/ip6_output.c?h=v6.1.194) | `ip6_forward()` 中的转发开关、Hop Limit 和出口 MTU 检查 |

## 6. 基础实验

按[双栈转发与故障定位实验](../labs/dual-stack-routing/README.md)步骤 A、B 操作，结束后按实验页清理。用 `r0`、`r1` 上的 Echo Request 对照源与目的地址、负载长度、下一首部和跳数限制。

**预期结果**为普通无扩展首部的请求直接指向 ICMPv6（58），两侧地址和负载长度相同，Hop Limit 从 8 变为 7。上节的目的选项示例仅作手算。验证状态为**未验证**。

## 7. 本章小结

判断地址时带上作用域和接口。解析普通 IPv6 包时先用 40 字节加负载长度得到包长，再按首部类型逐段定位上层数据。

## 8. TODO

- [ ] 记录一组包含目的选项的隔离抓包，按字节偏移核对首部链。

## 9. 参考资料

- [RFC 4291](https://www.rfc-editor.org/rfc/rfc4291.html)、[RFC 4007 第 11 节](https://www.rfc-editor.org/rfc/rfc4007.html#section-11)、[RFC 4193](https://www.rfc-editor.org/rfc/rfc4193.html)、[RFC 3849](https://www.rfc-editor.org/rfc/rfc3849.html) 说明地址类别、区域标识、ULA 和文档前缀。
- [RFC 8200 第 3 节](https://www.rfc-editor.org/rfc/rfc8200.html#section-3)、[RFC 8200 第 4 节](https://www.rfc-editor.org/rfc/rfc8200.html#section-4) 与 [RFC 9673](https://www.rfc-editor.org/rfc/rfc9673.html) 说明基本首部、扩展首部及逐跳选项处理。编号见 [IANA 协议号注册表](https://www.iana.org/assignments/protocol-numbers)。

- Jumbo Payload 选项的位置与长度见 [RFC 2675 第 2 节](https://www.rfc-editor.org/rfc/rfc2675.html#section-2)。

查阅日期为 2026-12-14，2026-12-21 复核。核对范围见[内核资料](../references/kernel.md)、[协议资料](../references/rfcs.md)和[项目资料](../references/projects.md)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](24-ipv4-addressing-and-packet-processing.md) · [下一章](26-arp-ndp-and-neighbors.md)
