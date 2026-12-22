# 第 58 章 Netlink、Rtnetlink 与网络配置接口实现

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：iproute2 `v6.1.0`，实际安装版本待记录。
> 实验状态：Linux 实验未验证。

## 1. 概述

监听链路变化时经常看到 `RTM_NEWLINK`。它可能表示新设备、已有设备属性变化，也可能只是一次查询的回复。需要结合消息方向、标志、序号和接收方式解释这个名字。[第 12 章](../part01-fundamentals/12-netlink-fundamentals.md)介绍了用户端的收发约定。

## 2. 把命令还原成消息

路由 Netlink（Rtnetlink）使用 `NETLINK_ROUTE`。链路请求通常由 `nlmsghdr`、`ifinfomsg` 和对齐的属性组成。头部给出类型、标志和序号，固定部分可带接口索引，属性表达名称、MTU 等。创建虚拟设备时还可用 `IFLA_LINKINFO` 中的 `IFLA_INFO_KIND` 标识类型。

| 用户意图 | 消息和分派 | 如何读结果 |
| --- | --- | --- |
| 查询一个接口 | `RTM_GETLINK` 单项处理走 `rtnl_getlink()` | 数据回复可用 `RTM_NEWLINK` |
| 列举接口 | 带 `NLM_F_DUMP` 的查询走 `rtnl_dump_ifinfo()` | 收齐多段回复，检查 `NLMSG_DONE` 的状态以及 `NLM_F_DUMP_INTR` |
| 创建或修改 | iproute2 的 `ip link add` 与 `set` 均可发 `RTM_NEWLINK` | 创建路径带 `NLM_F_CREATE` 和 `NLM_F_EXCL`，修改已有接口不带这组标志 |

## 3. 从接收到通知

`rtnetlink_rcv()` 把缓冲区交给 `netlink_rcv_skb()` 逐条处理。`rtnetlink_rcv_msg()` 检查消息类别、必要权限和处理程序。普通非查询操作要通过 `CAP_NET_ADMIN` 检查。分派时区分单次操作 `doit` 和分段导出 `dumpit`，不同注册项的加锁方式也可不同。

修改一块已有设备时，`__rtnl_newlink()` 可进入 `do_setlink()`。收到请求确认（ACK）时，`NLMSG_ERROR` 的错误码为 0 表示成功，负值表示失败。订阅端收到的是另一条异步消息。管理程序应按发送方和序号匹配回复，导出被打断或发现丢失时重新查询，避免把通知当作完整快照。

### 用一次 MTU 更新区分三种证据

进程向路由 Netlink 提交带接口索引和 `IFLA_MTU` 的修改请求。`do_setlink()` 调用设备层验证并修改 MTU。请求方要求 `NLM_F_ACK` 时，用对应序号的确认判断请求结果。若订阅者收到链路组通知，它看到的是设备状态报告。同一接口稍后再次变化时，要用查询结果刷新状态。

单条链路请求可以携带多个属性。`do_setlink()` 会按代码中的次序处理，例如先改 MTU，后面再尝试重命名或设置别名。若后面的操作失败，先前生效的属性可能保留。排查时保留错误码，按实际支持情况读取扩展确认（Extended ACK），再用查询核对各属性当前值。

导出通常跨多个回复缓冲区。读取程序应收齐同一请求的分段消息，看完成消息中的状态和中断标志。遇到导出中断或通知丢失时，用新的查询重建视图。跨命名空间管理时还需确认套接字和目标对象所在空间以及相应权限，不能只靠接口索引匹配。

### 为什么不能把一次转储的所有回复逐条当通知

一个管理器请求接口列表，内核可能分多条 `RTM_NEWLINK` 返回，每条消息仍是一个设备的描述。在看到这次请求对应的 `NLMSG_DONE` 之前，缺少某设备的记录只表示还没收全。若列表在枚举期间发生变化且回复指示 `NLM_F_DUMP_INTR`，用这份结果去推断“缺席的设备都已删除”就可能错误删除本地缓存。

维护副本时可把同一序号的分段结果存入临时集合，核对结束消息、错误和中断状态后再决定是否替换。异步链路通知要单独关联对象，还要处理转储与通知交错的时间窗，发生缺口时重新获取并对账。发起配置的一方需要 ACK，维护全量视图的一方需要完整转储，两者的完成条件在协议头中不同。[Linux `v6.1.194` 的 Netlink 消息标志](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/netlink.h?h=v6.1.194#n59)

## 4. 内核源码索引与参考资料

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`include/uapi/linux/netlink.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/netlink.h?h=v6.1.194#n49)、[`include/uapi/linux/if_link.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/if_link.h?h=v6.1.194#n298)、[`include/uapi/linux/rtnetlink.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/uapi/linux/rtnetlink.h?h=v6.1.194#n28) | 标志、属性与消息类型 |
| [`net/netlink/af_netlink.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netlink/af_netlink.c?h=v6.1.194#n2498)、[`net/core/rtnetlink.c` 第 6060 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/rtnetlink.c?h=v6.1.194#n6060) | 消息遍历、权限、导出和单次操作 |
| [`net/core/rtnetlink.c` 第 3480 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/rtnetlink.c?h=v6.1.194#n3480)、[`net/core/rtnetlink.c` 第 6267 行](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/rtnetlink.c?h=v6.1.194#n6267) | 新建与更新分支、链路类处理器注册 |
| [`do_setlink()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/rtnetlink.c?h=v6.1.194#n2715)、[`netlink_dump_done()`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/netlink/af_netlink.c?h=v6.1.194#n2151) | 属性修改顺序和导出完成消息 |

用户端对照 iproute2 `v6.1.0` 的 [do_iplink()](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/ip/iplink.c?h=v6.1.0#n1812)。

## 5. 基础验证

复用[基础网络隔离实验](../labs/network-basics/README.md)的“接口状态观察”。先让 A 监听链路通知，再在 B 关闭和恢复对端，各做一次 A 端接口查询，对照通知与查询中的接口索引。

**预期结果**为已有接口可连续出现状态通知，查询仍能找到同一接口。若先改后监听，查询仍可读到当前状态，监听端不会补发过去的变化。停止监听后按实验页清理。该观察没有抓取原始 Netlink 报文，类型与标志需对照源码。

## 6. 本章小结

`RTM_NEWLINK` 既可以出现在配置请求中，也可以出现在转储回复和组播通知中。内核按消息类型和请求条件选择修改或查询，用户程序按发送方、序号、标志及结束状态还原交互。解析出一条接口属性，并不等于确认本次修改已经执行或接口列表已经收全。

## 7. TODO

- [ ] 保存一次单项查询和一次分段导出的原始报文，标出序号、结束消息和错误码。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](57-socket-sock-and-protocol-families.md) · [下一章](59-network-driver-dma-and-rings.md)
