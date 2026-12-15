# 第 136 章 hostapd、wpa_supplicant 与 Wi-Fi 路由器功能

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：OpenWrt `v24.10.0` 的 hostap 包采用上游提交 `5ace39b0` 并带发行版改动，角色说明参照项目在线文档。
> 实验状态：未验证，未实测认证、无线并发或访客隔离。

## 1. 概述

手机已经连接访客无线网，仍可能拿不到地址。另一个常见现象是可以访问外网，却意外连到了家庭存储。前者沿接入流程排查，后者沿网络边界排查。

## 2. AP 端和站点端分别管理什么

`hostapd` 在接入点侧管理无线网络、站点接入和认证。`wpa_supplicant` 在站点侧选择网络并参与认证与密钥协商。路由器作为无线客户端连接上级 AP 时也可以承担站点角色。两种角色能否共享一块无线设备，先查[第 135 章](135-cfg80211-and-mac80211.md)。

以受保护的无线网络为例，发现网络、认证与关联、密钥可用、数据端口授权是不同的检查点。具体顺序和消息随认证方式变化。看到服务集标识（SSID）只能说明客户端发现了网络。数据端口可用后，地址获取、域名解析和网关策略还要分别工作。

## 3. 把访客网络接入路由器

1. 记录每个基本服务集（BSS）对应的无线接口、网桥或 VLAN。不同 SSID 若仍接在同一二层域，不能仅靠改名隔离。
2. 独立核对地址池、IPv6 前缀、路由通告及 DNS 服务。允许必要的网关服务，管理入口另设权限。
3. 分开验证同一 AP 上两个站点、不同 AP 的访客、有线内网和网关本机。单个 BSS 内的站点隔离不能涵盖其余路径，见[第 127 章](127-firewall4-and-policy-generation.md)。
4. 若上行也是无线 STA，先明确走三层路由还是有两端支持的二层扩展。普通三地址站点接入不能直接假定可透明传递任意下游源 MAC。

在该版 OpenWrt 中，`wpad` 可组合 AP 和站点功能，实际构建变体及控制工具见[第 125 章](125-openwrt-packages-and-firmware.md)。避免在同一接口再手工启动一套管理进程。

## 4. 基础验证

在授权、隔离且已配置的测试网络上用两个测试终端。AP 侧按真实接口执行 `iw dev wlan0 station dump`，站点侧用 `iw dev wlan0 link`。若安装了控制客户端且控制套接字可访问，再查 `wpa_cli -i wlan0 status`。记录关联、授权、获取地址和首次访问测试服务的先后。

**预期结果**是访客能使用指定的 DHCP、DNS 和外网测试服务，不能访问受限管理服务。先由授权终端证明目标服务可用，再测试拒绝，IPv4 和 IPv6 分开记录。测试后断开并移除临时网络配置，报告中隐去真实终端标识。

## 5. 本章小结

无线接入成功只是第一层。把每个 BSS 映射到桥、地址服务和访问策略，才能检验访客、家庭与无线回程之间的边界。

## 6. TODO

- [ ] 测量无线回程重连期间的 AP 可用性，区分信道切换、重新认证和重新获取地址的耗时。

## 7. 参考资料

- 项目与接口文档 · [hostapd 项目说明](https://w1.fi/hostapd/)、[wpa_supplicant 项目说明](https://w1.fi/wpa_supplicant/)、[控制接口](https://w1.fi/wpa_supplicant/devel/ctrl_iface_page.html)、[Linux Wireless 的 iw 使用说明](https://wireless.docs.kernel.org/en/latest/en/users/documentation/iw.html)。
- OpenWrt `v24.10.0` · [`package/network/services/hostapd/Makefile`](https://raw.githubusercontent.com/openwrt/openwrt/v24.10.0/package/network/services/hostapd/Makefile)、[MT7622 软件清单](https://downloads.openwrt.org/releases/24.10.0/targets/mediatek/mt7622/openwrt-24.10.0-mediatek-mt7622.manifest)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](135-cfg80211-and-mac80211.md) · [下一章](137-proxy-vpn-and-offload-integration.md)
