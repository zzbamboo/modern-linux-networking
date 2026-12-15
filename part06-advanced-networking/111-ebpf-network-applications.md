# 第 111 章 eBPF 网络观测、负载均衡与安全应用

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：采用 Linux `v6.1.194` 随树 BPF 文档与实现。
> 实验状态：未验证。

## 1. 概述

一个服务有两个本地监听实例，需要按租户分配新连接，还要知道请求在哪一层被拒绝。选挂点时先列出决策需要的信息。网卡能尽早看到包，本地监听选择则能直接关联服务实例。

## 2. 把需求映射到挂点

| 任务 | 适合的观察或决策点 | 局限 |
| --- | --- | --- |
| 按设备和协议统计到达量 | XDP、TC 入口 | 计数单位受挂接位置、聚合和重定向影响 |
| 统计 TCP 重传事件 | 内核 TCP 跟踪点 | 看到的是发送端行为，无法单独确定丢包位置 |
| 在本机实例间选择接收者 | `SK_LOOKUP` 配合套接字表 | 作用于相应的查找阶段，已有连接不随表更新迁移 |
| 限制网络访问 | 按策略在设备或套接字相关挂点执行 | 包头很难直接表示用户身份，需定义身份来源和缺失时的处理 |

## 3. 从服务表到稳定选择

假设一个服务键包含租户、地址族、目的地址、协议和端口。控制程序先把已就绪的监听套接字放入表，再发布可用实例集合。查找程序根据请求键选择候选，用 `bpf_sk_assign()` 提交合适的套接字。实例下线时先停止分配新连接，让已有连接排空，再回收引用。

远端负载均衡还需决定改写、封装或直接返回的路径，维护反向可达性与连接一致性。仅修改查表结果无法保证同一流的后续包仍到达原后端。

## 4. 让失败也能被观察

高频计数可使用每 CPU Map 汇总，低频异常可经环形缓冲区（Ring Buffer）输出。记录策略版本、挂点、动作和失败理由即可。另计写入缓冲区失败次数，避免把事件通道丢失当作业务丢包。

## 5. 基础验证

在已有的隔离双监听测试服务中，保持一条旧连接，标记其中一个实例停止接收新连接，再发一组新请求。**预期结果**为新请求只进入可用实例，旧连接可继续排空。对照服务日志、查找计数和失败计数。恢复测试实例，结束连接。验证器通过与实际授权结果须分别记录。

## 6. 本章小结

先把业务问题对应到可用上下文，再定义状态更新顺序和失败证据。统计本身的采集损失也要计量。

## 7. TODO

- [ ] 补齐无可用后端、策略切换和事件缓冲不足三种失败路径的验收记录。

## 8. 参考资料

- Linux `v6.1.194` · [`Documentation/bpf/prog_sk_lookup.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/bpf/prog_sk_lookup.rst?h=v6.1.194)、[`Documentation/bpf/map_hash.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/bpf/map_hash.rst?h=v6.1.194)、[`Documentation/bpf/ringbuf.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/bpf/ringbuf.rst?h=v6.1.194)、[`include/trace/events/tcp.h`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/include/trace/events/tcp.h?h=v6.1.194#n98)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](110-tc-socket-bpf-and-sockmap.md) · [下一章](112-container-networking-and-cni.md)
