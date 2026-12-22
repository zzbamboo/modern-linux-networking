# 第 114 章 虚拟机网络、Virtio、Vhost 与 SR-IOV

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Virtio 1.2，Linux `v6.1.194` 的 Virtio-net 与 Vhost-net。
> 实验状态：未验证。

## 1. 概述

虚拟机里的网卡发出一帧后，谁读取描述符，谁把帧交给物理网卡？把虚拟设备协议、后端实现和硬件分配三个层次分开，抓包和 CPU 核算才有明确位置。本章看 Virtio 协议、Vhost 后端和 SR-IOV 三条路径。

## 2. 为什么需要区分协议、后端与硬件分配

虚拟化网络有三层可独立变化：Virtio 定义前后端如何交换缓冲区，Vhost 决定后端在用户空间还是内核执行，SR-IOV 决定是否把物理功能直通给客户机。混在一起会找不到包在哪、CPU 花在哪、防火墙是否覆盖。

## 3. Virtio-net 与后端的约定

Virtio 是半虚拟化设备接口。前端驱动与设备协商特性，使用虚拟队列（Virtqueue）交换缓冲区描述符和完成状态：以分离式环为例，驱动发布可用描述符，设备处理后更新已用环，通知可以抑制或批量处理，**通知次数不等于包数**。

发送时客户机交出待发缓冲；接收时客户机预先提供可写缓冲，后端填入数据并通知。Linux 客户机可从 `start_xmit()` 和 `virtnet_poll()` 观察两端；队列对数量、分段与校验和能力要按实际协商结果理解。

## 4. 三条典型路径

| 数据路径 | 谁处理队列 | 在哪里继续找包 |
| --- | --- | --- |
| Virtio-net 与用户空间后端 | 虚拟机监控程序等用户进程 | 后端、TAP、宿主网桥或路由 |
| Virtio-net 与 Vhost-net | 宿主内核加速虚拟队列与后端套接字之间的数据传递 | `handle_tx()`、`handle_rx()` 及关联的宿主设备 |
| 单根 I/O 虚拟化（SR-IOV） | 物理功能（PF）管理虚拟功能（VF），客户机可用 VF 驱动 | VF 队列、设备内交换和物理端口 |

直通 VF 时，常规宿主 TAP 观察点可能不再覆盖该流量；评估设备分配还要核对 DMA 隔离、硬件过滤、迁移支持与资源回收。不能假定所有路径都经过同一宿主防火墙。

### 从收发环找到第一处缺失

假设客户机 A 发送一帧到宿主 TAP：Virtio 前端先发布 TX 描述符，后端读取数据并返回完成，帧随后由 TAP 输入进入宿主网络。后端用用户进程时可在该进程观察调度与队列，切到 Vhost-net 后同一逻辑路径主要由内核后端处理。回程需要客户机事先发布可写 RX 缓冲，否则宿主口有包也不代表客户机获得描述符。

| 已观察到的变化 | 随后的证据 |
| --- | --- |
| 客户机 virtqueue 完成，宿主站点不可达 | 关联 TAP、网桥或路由、过滤和物理出口 |
| 宿主回程有帧，客户机服务无数据 | 后端套接字、客户机 RX 缓冲、Virtio 特性与上层监听 |
| 改成 VF 直通后 TAP 无通信 | VF 的队列、设备转发配置和端口统计 |

## 5. 局限

- **Virtqueue 完成 ≠ 端到端送达**：只表示这一侧缓冲可回收。
- **直通绕过宿主观察点**：TAP 抓包不再覆盖，防火墙也可能不经过。
- **VF 直通有额外门槛**：IOMMU 隔离、迁移支持、资源回收都要核对。

## 6. 基础验证

在已有的隔离虚拟机中，用 `ethtool -i eth0` 查客户机驱动。根据虚拟机配置在宿主找到对应 TAP 或 VF，分别用 `ip -s link` 读取一次受控传输前后的增量。**预期结果**为 TAP 路径可在对应宿主接口看到反向收发关系，直通时应改查 VF 和硬件统计。本实验未运行。

## 7. 本章小结

Virtio 定义前后端交换方式，Vhost 改变后端执行位置，SR-IOV 改变设备分配和观测边界。

## 8. TODO

- [ ] 比较相同来宾负载下的队列协商、宿主线程 CPU 时间与物理口实际帧数。

## 9. 参考资料

- 项目与工具 · [Virtio 1.2 规范](https://docs.oasis-open.org/virtio/virtio/v1.2/virtio-v1.2.html)、[ethtool(8)](https://man7.org/linux/man-pages/man8/ethtool.8.html)、[`ip-link.8.in`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0)。
- Linux `v6.1.194` · [`drivers/net/virtio_net.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/virtio_net.c?h=v6.1.194#n1712)、[`drivers/vhost/net.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/vhost/net.c?h=v6.1.194#n979)、[`Documentation/PCI/pci-iov-howto.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/PCI/pci-iov-howto.rst?h=v6.1.194)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](113-macvlan-ipvlan-and-open-vswitch.md) · [下一章](115-multiqueue-steering-and-cpu-affinity.md)
