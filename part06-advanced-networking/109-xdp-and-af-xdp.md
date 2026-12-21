# 第 109 章 XDP 与 AF_XDP 数据路径

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：以 Linux `v6.1.194` 的 `igb` 驱动和 AF_XDP 文档为例。
> 实验状态：未验证。

## 1. 概述

抓包程序没有看到请求，而网卡接收计数仍在增加。快速数据路径（XDP）可以在常规协议栈之前决定如何处理包，部分流量还可直接交给用户空间的 AF_XDP 套接字（XSK）。

## 2. 挂接模式决定观察位置

原生模式由支持的驱动在接收路径中运行程序。例如 `igb` 在正常构造 `sk_buff` 之前调用 `igb_run_xdp()`。通用模式复用已有的 `sk_buff`，可用于缺少原生支持的场合。硬件卸载模式依赖设备、驱动和可支持的指令与 Map，不能由加载成功推断执行位置。

| 返回动作 | 希望触发的后续处理 |
| --- | --- |
| `XDP_PASS` | 交回常规接收路径 |
| `XDP_DROP`、`XDP_ABORTED` | 丢弃，后者代表异常路径 |
| `XDP_TX` | 从当前设备发回 |
| `XDP_REDIRECT` | 按 Helper 准备的目标重定向，仍可能在执行时失败 |

## 3. 一个 UMEM 帧的所有权

用户内存区（UMEM）按帧管理。应用向 FILL 环提交可接收的空闲地址，内核在 RX 环交付有效数据描述符。应用处理后可归还 FILL，或把数据交给 TX 环发送。发送后从 COMPLETION 环取回可重用的地址。不要把同一帧同时交给两个使用者。

`XSKMAP` 保存目标套接字。`xsk_rcv_check()` 检查绑定状态、设备和接收队列编号。网卡散列把包分到队列 3，程序却选中绑定队列 0 的套接字时，查表有值也会失败。原生 XDP 与 AF_XDP 零拷贝是两个能力，后者还要核实驱动和实际绑定模式。

### 队列 3 中的一帧怎样交给应用

网卡按 RSS 将一帧放入 RX 队列 3。程序根据接收队列找到 XSKMAP 对应条目。若条目指向同设备、同队列已绑定的 XSK，重定向才可继续，应用最终从 RX 环读到有效描述符。若 `bpf_redirect_map()` 查找缺键，可使用传入标志低两位指定的回退动作。若键存在但套接字队列不匹配，源程序返回重定向后仍可能在实际交付阶段报错。

复制模式将接收数据复制到 UMEM，零拷贝模式要求驱动能用相应缓冲处理设备收发。两种模式都需要应用兑现环上的所有权。应用如果消费 RX 但一直保留帧，FILL 仍会耗尽。TX 环中的帧则需等 COMPLETION 后才可重复填充或发送。

对照 `XDP_OPTIONS_ZEROCOPY`、重定向错误和应用环计数。未进入常规协议栈的流量不能用常规抓包量衡量。多队列应用还要将网卡实际入队分布与各队列的 XSK 绑定一起核对。

## 4. 基础验证

在已有隔离 XSK 接收器上用 `bpftool net show` 记录挂点，核对应用绑定队列与 `ethtool -S` 的分队列增量。让应用短暂停止补充 FILL，再恢复。**预期结果**为耗尽缓冲后交付受限，恢复补充后可继续接收。对照重定向错误、RX 消费和空闲帧数量。结束测试流，恢复接收器原状态。

## 5. 本章小结

从网卡队列追到 XDP 动作，再沿四个环检查帧归属。重定向请求、成功交付和地址可复用是不同时间点。

## 6. TODO

- [ ] 按同一队列、流量和帧大小对照复制与零拷贝模式，记录绑定结果与缓冲耗尽次数。

## 7. 参考资料

- Linux `v6.1.194` · [`drivers/net/ethernet/intel/igb/igb_main.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/intel/igb/igb_main.c?h=v6.1.194#n8556)、[`net/core/filter.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/filter.c?h=v6.1.194#n4307)、[`net/xdp/xsk.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/xdp/xsk.c?h=v6.1.194#n216)、[`Documentation/networking/af_xdp.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/af_xdp.rst?h=v6.1.194)、[`tools/bpf/bpftool/Documentation/bpftool-net.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/tools/bpf/bpftool/Documentation/bpftool-net.rst?h=v6.1.194)。
- 项目与工具 · [ethtool(8)](https://man7.org/linux/man-pages/man8/ethtool.8.html)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](108-ebpf-model-and-toolchain.md) · [下一章](110-tc-socket-bpf-and-sockmap.md)
