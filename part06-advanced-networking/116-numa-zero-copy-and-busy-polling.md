# 第 116 章 网络内存、NUMA、零拷贝与 Busy Polling

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Linux `v6.1.194` 的套接字选项、TCP 发送与 NAPI 实现。
> 实验状态：未验证。

## 1. 概述

应用把一块缓冲区交给网络栈以后，什么时候能再次写入？这个问题连接了内存放置、复制、完成通知和轮询。减少一次复制可能同时增加页面持有时间和回收压力。

## 2. 从网卡到应用的内存位置

在非一致内存访问（NUMA）机器上，网卡所在节点、接收队列 CPU、页面分配节点和消费线程可能不同。远端内存访问与缓存行迁移会影响成本。结合[第 56 章](../part05-kernel-networking/56-skbuff-page-pool-and-memory.md)的页池回收和[第 115 章](115-multiqueue-steering-and-cpu-affinity.md)的队列分布，先记录谁分配、谁修改、谁归还。

PCI 设备对应的 `numa_node` 若为 `-1`，表示节点未知。不能直接按节点 0 做亲和性配置。虚拟网卡也可能没有对应 PCI 属性。

## 3. 零拷贝发送的回收约定

普通复制发送允许在成功复制的范围内重用应用缓冲。启用 `SO_ZEROCOPY` 后，应用可为相应发送请求加 `MSG_ZEROCOPY`。内核可能持有用户页，也可能回退到复制。成功返回的字节数只表示接受了多少数据。

1. 为成功的非空零拷贝发送记录编号和对应缓冲范围，处理部分写入。
2. 通过 `recvmsg(MSG_ERRQUEUE)` 读取错误队列，检查来源并解析 `ee_info` 至 `ee_data` 的完成编号范围，注意合并与回绕。
3. 只回收已完成且没有其他请求引用的内存。`SO_EE_CODE_ZEROCOPY_COPIED` 提示复制回退。完成通知允许重用内存，无法证明对端已收到数据。

## 4. 忙轮询换取了什么

忙轮询（Busy Polling）允许符合条件的接收者在一定预算内主动轮询，尝试减少等待唤醒的时间。查看 `SO_BUSY_POLL` 处理和 `napi_busy_loop()`，结合设备与 NAPI 上下文判断是否适用。CPU 被占用时可能挤压同核其他任务。

## 5. 基础验证

在已有物理测试机上，读取 `cat /sys/class/net/eth0/device/numa_node`，按实际设备替换。固定包长与请求速率，在支持两种发送模式的测试程序中分别记录成功发送、回收通知范围、复制回退和 CPU 时间。**预期结果**为一个通知可覆盖多次发送。测试忙轮询时保持发送模式不变。排空通知并关闭测试套接字，不改全局参数。

## 6. 本章小结

把数据接受、缓冲可重用和远端确认分开记录。零拷贝与忙轮询需要和 NUMA 位置、页面寿命及 CPU 预算一起评估。

## 7. TODO

- [ ] 用跨主机单向传输对比不同写入长度，记录页面持有时间和每字节 CPU 成本。

## 8. 参考资料

- Linux `v6.1.194` · [`Documentation/ABI/testing/sysfs-bus-pci`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/ABI/testing/sysfs-bus-pci?h=v6.1.194#n362)、[`Documentation/networking/msg_zerocopy.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/msg_zerocopy.rst?h=v6.1.194)、[`net/ipv4/tcp.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/tcp.c?h=v6.1.194#n1238)、[`net/core/sock.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/sock.c?h=v6.1.194#n1399)、[`net/core/dev.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/core/dev.c?h=v6.1.194#n6364)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](115-multiqueue-steering-and-cpu-affinity.md) · [下一章](117-dpdk-vpp-and-userspace-dataplanes.md)
