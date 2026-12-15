# 第 48 章 网关高可用、VRRP 与故障收敛

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：VRRPv3 按 [RFC 9568](https://www.rfc-editor.org/rfc/rfc9568.html)，Linux 配置示例参考 FRR `stable-10.2`。
> 实验状态：未验证。

## 1. 概述

[第 46 章](46-multi-wan-and-failover.md)处理一台网关的多个出口。如果整台网关掉电，客户端仍会把下一包交给原来的下一跳。虚拟路由器冗余协议（Virtual Router Redundancy Protocol，VRRP）允许同一链路上的多台设备接管共同的网关身份。

## 2. 主机眼里只有一个网关

把[第 37 章](37-linux-router-architecture.md)的 LAN 扩展成共享以太网段。以下是独立规划，不能把两个网关都直接配置成同一个常驻地址。

| 对象 | 示例 | 作用 |
| --- | --- | --- |
| 路由器 R1、R2 的实际地址 | `192.0.2.252`、`192.0.2.253` | 各自的接口与管理身份 |
| 虚拟 IP（VIP） | `192.0.2.254` | A 配置的下一跳 |
| 虚拟路由器标识（VRID） | 十进制 42 | 在相应链路和地址族中区分实例 |
| IPv4 虚拟 MAC | `00:00:5e:00:01:2a` | 末字节为 VRID 的十六进制值 |

活动路由器（Active）负责转发并周期发送通告。备份路由器（Backup）监视通告。IPv4 和 IPv6 实例分别运行，IPv6 的虚拟 MAC 使用 `00:00:5e:00:02` 前缀，地址列表首项为链路本地地址。使用 RA 的终端还要核对实际选择的默认路由器身份。

在标准组播模式下，IPv4 通告发往 `224.0.0.18`，IPv6 通告发往 `ff02::12`。两者都使用 IP 协议号 112，IPv4 的 TTL 和 IPv6 的 Hop Limit 均应为 255。抓包时按接口、地址族和 VRID 分组，再比较优先级与通告间隔。

## 3. 备用多久才接手

正常选举中优先级高者优先，地址拥有者使用 255。活动节点用优先级 0 表示退出。对突然停止发送通告的情形，按规范使用上次收到的活动通告间隔 `I` 和**本地备份优先级** `P` 计算。

```text
Skew_Time = (256 - P) × I / 256
Active_Down_Interval = 3 × I + Skew_Time
```

例如 R1 优先级 150、R2 优先级 128，通告间隔为 100 厘秒。以 R2 最后一次接受有效通告为起点，偏移为 50 厘秒，超时间隔为 350 厘秒。若 R2 收到优先级 0 的退出通告，则将等待时间缩短为偏移量。正常恢复后是否抢占还受抢占设置和地址拥有者身份影响。

这 3.5 秒只描述突然失去通告的计时条件。实际故障可能发生在两次通告之间，后续还有接管、转发表更新和业务重试。

## 4. 接管后仍可能丢包

1. 新活动节点从新端口使用虚拟 MAC 发送报文，交换机需要更新[第 17 章](../part02-layer2/17-bridge-fdb.md)的转发数据库（FDB）。检查免费 ARP 或非请求邻居通告及端口学习。终端保存的虚拟 MAC 可以不变。
2. 备用设备还须具备可用的上游路由、返回路径和相同的访问控制。只有 WAN 故障而 LAN 通告仍在时，应另行设计健康检查与优先级联动。
3. VRRP 不复制[第 41 章](41-conntrack-and-flow-marks.md)的连接跟踪、NAT 映射和应用状态。新连接恢复时，旧连接仍可能断开。若通告被隔断，两侧还可能同时认为自己应该转发。

## 5. Linux 与 FRR 的实现边界

[RFC 9568](https://www.rfc-editor.org/rfc/rfc9568.html) 取代 RFC 5798。FRR 10.2 手册仍以 RFC 5798 和 Master 术语描述 VRRPv3，要求在 FRR 之外准备带虚拟 MAC 的 macvlan 设备，用 `protodown` 控制备份状态。该手册还说明未实现 `Accept_Mode`。诊断时应测试**经虚拟下一跳转发**的业务，单独探测 VIP 无法证明这一点。

## 6. 基础核验

在自有、已配置双机的隔离 LAN 上，分别检查两个节点，假设承载接口名为 `lan0`。只观察已有的计划切换，不改设备角色。

```sh
sudo vtysh -c 'show vrrp'
ip -d link show
sudo tcpdump -n -e -v -i lan0 'ip proto 112 or arp'
```

在客户端持续向受控对端发起有序探测，分别记下最后有效通告、首次新活动通告、虚拟 MAC 首次从新端口出现、首个成功回包。**预期结果**为稳定时一个实例只有一个活动转发者，切换后客户端网关地址不变。分开报告最后失败到首次成功的区间与探测间隔。用 `Ctrl+C` 停止抓包和探测，无配置需要撤销。

## 7. 本章小结

用通告判断角色，用二层学习判断帧到哪里，用新旧业务分别判断恢复程度。计时公式不能代替端到端测量。

## 8. TODO

- [ ] 对照主动退出、突然失联和仅 WAN 失败，补记两台设备的角色与旧 NAT 会话结果。

## 9. 参考资料

- [RFC 9568](https://www.rfc-editor.org/rfc/rfc9568.html) 的第 5—8 节覆盖报文、状态机和定时器。FRR 10.2 的 [VRRP 手册](https://docs.frrouting.org/en/stable-10.2/vrrp.html) 说明 macvlan、角色控制和功能限制。
- iproute2 `v6.1.0` 的 [ip-link(8)](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0) 与 [tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html)用于观察链路和通告。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](47-dynamic-routing-and-frr.md) · [下一章](49-ipv6-router-and-transition.md)
