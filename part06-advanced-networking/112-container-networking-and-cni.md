# 第 112 章 容器网络、网络命名空间组合与 CNI

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：容器网络接口规范 `spec-v1.1.0`，Kubernetes 参考在线网络模型，iproute2 `v6.1.0`。
> 实验状态：未验证。

## 1. 概述

启动一个容器，看到其中有 `eth0` 和默认路由——创建它们的可能是多个协作组件。先确定运行时准备了什么、插件返回了什么，再沿实际转发路径寻找故障。本章看一个 Pod 共享哪些状态，以及 CNI 如何描述一次接入。

## 2. 为什么需要 CNI 与命名空间组合

容器需要隔离的网络视图，又需要与外界互通。网络命名空间提供隔离，Veth/网桥/路由提供接线，而 CNI 用一套标准协议把这些「怎么接线」的动作交给可插拔的插件，使运行时与网络实现解耦。代价是排障时要分清「接入契约」与「数据面转发」两回事。

## 3. 一个 Pod 共享哪些状态

Linux 网络命名空间隔离设备、地址、路由和端口空间，见[第 8 章](../part01-fundamentals/08-network-namespaces.md)。典型 Kubernetes Pod 中的多个容器共享一个网络命名空间，可以通过回环通信，也会竞争同一监听地址和端口——共享网络不意味着共享所有进程或文件系统。

在常见的 Veth 方案里，一端移入 Pod、另一端留在宿主机，可接网桥或走三层转发；跨节点还需底层可达、路由发布或[第 80 章](80-layer2-tunnels-and-overlay.md)的封装。服务虚拟地址、网络策略和集群 DNS 各有实现，仅凭接口创建成功无法证明它们都已就绪。

## 4. CNI 如何描述一次接入

容器网络接口（CNI）约定运行时和插件的调用方式：运行时通过环境变量提供操作、容器标识、目标命名空间和接口名等信息，通过标准输入传递 JSON 配置，插件按协议返回结果或错误。

| 阶段 | 需要保留的依据 |
| --- | --- |
| `ADD` | 依序配置接口和地址，地址管理（IPAM）可委托子插件，后续插件通过 `prevResult` 接收前序结果 |
| `CHECK` | 在适用且启用时检查已配置资源是否仍符合先前结果 |
| `DEL` | 按链逆序释放资源，能处理重复删除和命名空间已消失的情况 |

若地址已分配而后续插件失败，运行时仍需组织清理；命名空间销毁可以删除接口，却不能代替外部地址池释放。

### 宿主端接线成功后再查哪一跳

以带 IPAM 的桥接插件为例：运行时提供目标网络命名空间与接口名，插件创建 Veth，把一端放进 Pod、另一端接入宿主网桥，再按返回结果设置地址与路由。Pod 发往远端 Pod 时，先依自己的路由到宿主端或本地二层目的；跨主机路由与封装由具体网络实现负责，CNI 规范给出的是接入契约。

链式删除按逆序调用；`CNI_NETNS` 在 `DEL` 中可以缺省，插件仍需释放能识别的外部资源。接口已消失但地址池仍占用时，优先对照容器标识、调用结果和 IPAM 状态。

## 5. 局限

- **接入成功 ≠ 网络就绪**：服务虚拟地址、网络策略、集群 DNS 各有独立实现。
- **清理要兜底**：部分建立的接入、重复删除、命名空间已消失都要能处理。
- **CNI 只定义接入契约**：跨节点路由与封装不在此规范内。

## 6. 基础验证

复用[基础隔离实验](../labs/network-basics/README.md)。在建链后分别执行 `sudo ip -n mln-a -d link show` 和 `sudo ip -n mln-b -d link show`，再从 A 端查询 `sudo ip -n mln-a route get 192.0.2.2`。**预期结果**为每端各有自己的设备视图，A 经 `mln-a0` 到达 B。这只演示隔离和接线，未调用 CNI 或启动 Kubernetes。本实验未运行。

## 7. 本章小结

CNI 管理接入生命周期，数据平面承担持续转发。排障既要查插件返回的资源，也要查接口以外的路由、地址池和服务状态。

## 8. TODO

- [ ] 在隔离运行时模拟插件链中途失败，检查重复 DEL 后的地址池与宿主端残留。

## 9. 参考资料

- 项目与工具 · [CNI 规范 spec-v1.1.0](https://github.com/containernetworking/cni/blob/spec-v1.1.0/SPEC.md)、[Kubernetes 集群网络模型](https://kubernetes.io/docs/concepts/cluster-administration/networking/)、[`ip-netns.8.in`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-netns.8.in?h=v6.1.0)、[`ip-link.8.in`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](111-ebpf-network-applications.md) · [下一章](113-macvlan-ipvlan-and-open-vswitch.md)
