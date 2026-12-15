# 第 59 章 网卡驱动框架、DMA 与 Descriptor Ring

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：采用同版内核源码和随附文档。
> 实验状态：已核对 `igb` 源码，硬件收发与 DMA 行为未验证。

## 1. 概述

网卡能直接使用 `skb->data` 的数值吗？CPU 用虚拟地址访问数据，设备通过直接内存访问（Direct Memory Access，DMA）使用映射后的设备地址。下面跟踪 Linux 自带的 Intel `igb` 驱动，区分公共接口和这款驱动的环管理方法。

## 2. 描述符里放什么

描述符环（Descriptor Ring）是一组可循环使用的槽位。硬件从中取得缓冲区地址、长度等信息，并按设备约定回写完成状态。软件还保留每个槽位的映射记录和对象指针，以便回收。

| 资源 | `igb` 的做法 | 仍需保证 |
| --- | --- | --- |
| 收发描述符 | 用 `dma_alloc_coherent()` 获得 CPU 访问地址和设备地址 | 一致性内存仍需正确的读写顺序 |
| 发送数据 | 线性区用 `dma_map_single()`，页片段用 `skb_frag_dma_map()` | 方向为 `DMA_TO_DEVICE`，检查映射错误，完成或失败时配对撤销 |
| 接收数据 | 将页映射供设备写入，可复用已映射页 | CPU 读取与设备再次使用前按 DMA API 同步相应范围 |

`igb_probe()` 建立适配器与网络设备的关联。接口打开时，`__igb_open()` 准备收发资源并申请中断。`struct igb_ring` 中 `next_to_use` 跟踪软件下一处投放位置，`next_to_clean` 跟踪待清理位置。它们是软件游标，不能直接当成硬件当前正在访问的地址。

## 3. 沿所有权变化读两条路径

**发送。** `igb_xmit_frame_ring()` 检查可用空间。`igb_tx_map()` 映射数据并写描述符，使用 `dma_wmb()` 约束写入顺序，按批处理条件更新硬件尾指针。一个 skb 可占多个槽位。`igb_clean_tx_irq()` 检查本包末描述符的完成位，再回收关联资源。

**接收。** `igb_alloc_rx_buffers()` 补充缓冲并通知设备。`igb_clean_rx_irq()` 检查回写长度，非零后用 `dma_rmb()` 约束后续读取，再取接收缓冲。普通成功路径把整理后的 skb 交给 `napi_gro_receive()`。这里的长度判断是该驱动的约定。

**排错。** 若描述符可见但数据陈旧，分别检查所有权、屏障和缓存同步。若队列停住，先检查映射失败回退、完成位、清理游标和子队列唤醒。增加环深度不能修复遗漏的回收。

## 4. 内核源码索引与参考资料

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`drivers/net/ethernet/intel/igb/igb.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/intel/igb/igb.h?h=v6.1.194#n315)、[`drivers/net/ethernet/intel/igb/igb_main.c` 第 4083 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/intel/igb/igb_main.c?h=v6.1.194#n4083) | 环、队列向量和打开时的资源准备 |
| [`drivers/net/ethernet/intel/igb/igb_main.c` 第 6156 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/intel/igb/igb_main.c?h=v6.1.194#n6156)、[`drivers/net/ethernet/intel/igb/igb_main.c` 第 8201 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/intel/igb/igb_main.c?h=v6.1.194#n8201) | 发送映射、出错回退和完成回收 |
| [`drivers/net/ethernet/intel/igb/igb_main.c` 第 8838 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/intel/igb/igb_main.c?h=v6.1.194#n8838)、[`drivers/net/ethernet/intel/igb/igb_main.c` 第 9041 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/intel/igb/igb_main.c?h=v6.1.194#n9041) | 接收回写、同步与补环 |

地址空间、映射及一致性约束见 [Linux 6.1 DMA 映射指南](https://docs.kernel.org/6.1/core-api/dma-api-howto.html)。

## 5. 基础验证

在 [第 52 章](52-kernel-source-reading.md)的源码树查看 `igb_desc_unused()`。

```sh
sed -n '443,450p' drivers/net/ethernet/intel/igb/igb.h
```

用 8 个槽位做纸上演算，仅演示回绕，不设置真实环长。若 `next_to_clean=2`、`next_to_use=6`，**预期结果**为 `8 + 2 - 6 - 1 = 3` 个可用槽。投放两个槽后使用游标绕到 0，剩 1 个。公式预留一个槽，避免满和空使用同一对游标表示。

## 6. 本章小结

描述符、包数据和软件记录分别管理。投放时要说明设备何时可见，回收时要说明谁证明设备已经用完。

## 7. TODO

- [ ] 在有对应硬件的隔离主机记录环大小、队列停止及唤醒条件，对照发送完成计数。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](58-netlink-and-rtnetlink-internals.md) · [下一章](60-interrupts-softirqs-and-napi.md)
