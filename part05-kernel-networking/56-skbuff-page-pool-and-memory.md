# 第 56 章 `struct sk_buff`、Page Pool 与网络内存管理

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：采用同版内核源码和随附文档。
> 实验状态：只读源码与示例计算，未验证驱动回收行为。

## 1. 概述

一个包长 1500 字节，能直接从 `skb->data` 连续读 1500 字节吗？抓包路径拿到副本后，原路径能直接修改首部吗？这两个问题分别取决于数据布局和共享关系。

## 2. 一份元数据可以描述多段数据

套接字缓冲区（socket buffer，简称 skb）的 `struct sk_buff` 保存元数据。下图只表示逻辑布局，`tail` 和 `end` 的具体表示由构建条件决定。

```text
head         data             tail         end
| 头部余量   | 当前线性数据   | 尾部余量   | skb_shared_info
                                             ├─ frags[] 页片段
                                             └─ frag_list 其他 skb
```

`len` 是当前总数据长度，`data_len` 是非线性部分长度，`skb_headlen()` 返回两者之差。`truesize` 用于内存记账，不能当成线上帧长。解析前可用 `pskb_may_pull()` 确认所需前缀能在线性区访问，失败就停止解析。它可能改变存储位置，之后应重新取首部指针。

| 操作 | 哪部分可能共享 | 后果 |
| --- | --- | --- |
| `skb_get()` | 同一个 skb，`users` 增加 | 改元数据也会影响其他持有者 |
| `skb_clone()` | 新元数据与原对象共享数据，`dataref` 参与计数 | 即使 `users` 为 1，也不能断言数据独占 |
| `skb_cow_head()` | 按头部可写性和余量需要准备头部 | 先确保元数据可独立修改并检查返回值，不能据此任意改写页片段 |

## 3. 页池怎样拿回接收缓冲

页池（Page Pool）可供驱动重复利用接收页。`page_pool_alloc_pages()` 尝试从池内取页，不足时走分配路径。对于来源匹配的 skb，`skb_mark_for_recycle()` 设置回收标志。释放共享数据时，还要等相关引用消退。

在 `__page_pool_put_page()` 中，页引用计数为 1 且不属于紧急内存保留页时，才进入可复用分支。允许直接回收、处在软中断中且缓存有空间时可直接入缓存，否则还可尝试回收环。额外引用等情况会让页脱离池的管理。释放一个克隆并不意味着网卡可以立即覆盖该页。

## 4. 内核源码索引与参考资料

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`include/linux/skbuff.h` 第 2408 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/skbuff.h?h=v6.1.194#n2408)、[`include/linux/skbuff.h` 第 3674 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/linux/skbuff.h?h=v6.1.194#n3674) | 长度、拉入线性区、头部写时复制和回收标志 |
| [`net/core/skbuff.c` 第 766 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/skbuff.c?h=v6.1.194#n766)、[`net/core/skbuff.c` 第 1176 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/skbuff.c?h=v6.1.194#n1176) | 数据释放和克隆时的共享计数 |
| [`net/core/page_pool.c` 第 460 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/page_pool.c?h=v6.1.194#n460)、[`net/core/page_pool.c` 第 580 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/page_pool.c?h=v6.1.194#n580) | 页分配、直接回收、环和退回内存子系统 |

布局示意见 [Linux 6.1 的 sk_buff 文档](https://docs.kernel.org/6.1/networking/skbuff.html)。具体成员和分支以上表补丁版本为准。

## 5. 基础验证

在 [第 52 章](52-kernel-source-reading.md)的源码树核对以下条件，再做一次手算。

```sh
sed -n '2408,2411p' include/linux/skbuff.h
sed -n '592,606p' net/core/page_pool.c
```

设 `len=1500`、`data_len=1446`。**预期结果**为当前线性区只有 54 字节。需要访问前 60 字节时，还差 6 字节，必须先检查并准备。这个例子没有假设页能回到池内，回收条件要从另一段代码判断。

## 6. 本章小结

先算可连续访问的长度，再查要改动的部分是否共享，最后沿释放路径确认页的归属。

## 7. TODO

- [ ] 选用实际启用页池的接收驱动，补充从分配、DMA 同步到最后一个引用释放的记录。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](55-net-device-lifecycle.md) · [下一章](57-socket-sock-and-protocol-families.md)
