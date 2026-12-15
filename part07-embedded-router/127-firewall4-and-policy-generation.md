# 第 127 章 firewall4、防火墙区域与策略生成

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：OpenWrt `v24.10.0`，`mediatek/mt7622` 目标采用带发行版补丁的 Linux 6.6.73，firewall4 `18fc0ead`，清单含 nftables-json 1.1.1。
> 实验状态：未验证，未执行规则检查或加载。

## 1. 概述

访客可以上网，却也能打开路由器管理页。先分别追踪这两次访问。发往路由器本机的连接走输入路径，跨网段的访问走转发路径，同一网桥里的二层互访还可能在交换芯片内完成。

## 2. 把区域翻译成流量方向

防火墙区域（Zone）把若干逻辑网络或设备归到一组策略。以本版上游默认配置为阅读样本，`wan` 区域同时列出 `wan` 和 `wan6` 两个网络，另有从 `lan` 到 `wan` 的 `forwarding` 节。产品可以替换默认配置。

| 请求 | 看哪一处 | 还要排除什么 |
| --- | --- | --- |
| 访客访问网关管理页 | 来源区域的 `input` 与明确放行规则 | 服务是否还监听其他地址或 IPv6 |
| 访客访问外网 | `forward`、源区域到目的区域的授权 | 路由、回程、地址转换 |
| 网关自己请求上游 DNS | `output` 及目的区域 | 解析器选择、策略路由 |
| 两台访客终端互访 | 无线隔离、桥和 VLAN | 是否根本没经过三层网关 |

`masq` 控制 IPv4 地址伪装。它不会授予转发权限。IPv6 另查 `masq6` 和原生前缀的回程。已有连接可能先被状态规则接受，修改授权后需要分别测试新旧连接。

## 3. 从 UCI 到内核

`fw4.uc` 从 `network.interface` 获取接口信息，优先使用 `l3_device`，再看 `device`。`parse_zone()` 和 `parse_forwarding()` 处理区域与方向。`ruleset.uc` 把这些对象组织为 `inet fw4` 表下的基础链、分区链和转换链。具体规则匹配顺序见[第 40 章](../part04-linux-router/40-nftables.md)。

`fw4 print` 渲染候选规则，`fw4 check` 调用 nft 的检查模式。当前内核中的表要另读。多 WAN 切换时，逻辑区域可以保持不变，设备匹配集合却需要更新。

## 4. 基础验证

在已隔离的 OpenWrt 样机上以管理员身份只读对照。先确认没有其他配置发布任务。

```sh
ubus call network.interface dump
fw4 print
fw4 check
nft list table inet fw4
```

从一条允许上网的转发配置追到实际入接口和目标区域，另查同来源访问本机的输入链。用[样机实验](../labs/router-validation/README.md)的正、反例验证。**预期结果**是允许上网与拒绝访问管理服务可以同时成立。检查通过只说明候选规则通过检查。结束测试请求，保留原策略，不执行清表。

## 5. 本章小结

先判断流量是否到达三层，再核对逻辑区域、当前设备集合、生成规则与实际行为。任一层过期都可能让配置看起来正确。

## 6. TODO

- [ ] 保存一次拨号重连前后的设备集合差异，补测 IPv6 管理入口与已建流的撤销时机。

## 7. 参考资料

- OpenWrt `v24.10.0` · [`package/network/config/firewall4/Makefile`](https://raw.githubusercontent.com/openwrt/openwrt/v24.10.0/package/network/config/firewall4/Makefile)、[MT7622 软件清单](https://downloads.openwrt.org/releases/24.10.0/targets/mediatek/mt7622/openwrt-24.10.0-mediatek-mt7622.manifest)。
- firewall4 `18fc0ead` · [默认配置](https://raw.githubusercontent.com/openwrt/firewall4/18fc0ead19faf06b8ce7ec5be84957278e942dfa/root/etc/config/firewall)、[firewall4 区域解析](https://raw.githubusercontent.com/openwrt/firewall4/18fc0ead19faf06b8ce7ec5be84957278e942dfa/root/usr/share/ucode/fw4.uc)、[规则模板](https://raw.githubusercontent.com/openwrt/firewall4/18fc0ead19faf06b8ce7ec5be84957278e942dfa/root/usr/share/firewall4/templates/ruleset.uc)、[fw4 入口](https://raw.githubusercontent.com/openwrt/firewall4/18fc0ead19faf06b8ce7ec5be84957278e942dfa/root/sbin/fw4)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](126-uci-ubus-netifd-and-procd.md) · [下一章](128-device-tree-networking.md)
