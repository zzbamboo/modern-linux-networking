# 第 126 章 UCI、ubus、netifd 与 procd 网络管理

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：OpenWrt `v24.10.0`，`mediatek/mt7622` 目标采用带发行版补丁的 Linux 6.6.73，组件提交见文末。
> 实验状态：未验证，仅核对服务脚本与组件源码。

## 1. 概述

管理界面已经保存 WAN 配置，设备却没有默认路由。要区分配置有没有保存、网络管理程序有没有读取、接入协议有没有完成，以及内核是否真的有一条可用路由。

## 2. 谁在维护哪一层

| 组件 | 职责 | 跟踪入口 |
| --- | --- | --- |
| 统一配置接口（UCI） | 按配置包、节、选项读写配置，区分暂存和提交 | `/etc/config/network`、`uci changes network` |
| 系统消息总线（ubus） | 为对象和方法提供进程间调用，也可传递事件 | 列对象、查方法、读状态 |
| 网络接口守护进程（netifd） | 管理设备、逻辑接口和协议状态 | `network.interface.wan` 的 `status` |
| 进程管理器（procd） | 管理服务实例、执行命令和重启策略 | `/etc/init.d/network` 中的实例声明 |

举例说，`wan` 可以是逻辑接口名，底层设备可以是以太网口，而完成 PPPoE 拨号后承载 IP 的三层设备可以是另一个名称。把逻辑名直接交给抓包工具，可能找不到设备，也可能抓到不同层次的流量。

## 3. 保存、重载和上线

1. UCI 命令行对变更调用 `uci_save()` 暂存，`commit` 路径调用 `uci_commit()`。读取 UCI 时可能合并尚未提交的变更。
2. 该版网络启动脚本通过 procd 声明执行 `/sbin/netifd` 并设置 `respawn`。其 `reload_service()` 调用 `ubus call network reload`。保存配置和请求重载是两个动作。
3. netifd 的 `config_init_all()` 组织设备和接口配置加载。`netifd_dump_status()` 按运行状态输出 `available`、`up` 等字段，三层设备尚未就绪时可能看不到 `l3_device`。进程存活无法替代租约、地址与回程检查。

## 4. 基础验证

在自有隔离样机的本地控制台，用实际的逻辑接口名替换 `wan`。状态和暂存内容可能含敏感信息，只在本地查看。

```sh
uci changes network
uci -q get network.wan.proto
ubus list 'network.interface.*'
ubus call network.interface.wan status
ip address show
ip route show
ip -6 route show
```

**预期结果**是能把协议配置、三层设备和双栈路由对应起来。接口可用却未上线时追协议事件，已有地址却选错出口时再查[第 31 章](../part03-layer3/31-policy-routing-and-fwmark.md)的规则和多路由表。只读操作，无需重载或清理。

## 5. 本章小结

从配置键追到总线对象，再追到内核设备。每一层都有自己的成功条件，管理端应按[第 138 章](138-configuration-state-and-remote-operations.md)记录最终业务是否恢复。

## 6. TODO

- [ ] 对照静态、DHCP 和 PPPoE 三种接入，记录断线重连期间各状态字段的出现时机。

## 7. 参考资料

- OpenWrt `v24.10.0` · [`package/network/config/netifd/files/etc/init.d/network`](https://raw.githubusercontent.com/openwrt/openwrt/v24.10.0/package/network/config/netifd/files/etc/init.d/network)、[MT7622 软件清单](https://downloads.openwrt.org/releases/24.10.0/targets/mediatek/mt7622/openwrt-24.10.0-mediatek-mt7622.manifest)。
- 配置与总线 · [UCI `16ff0bad` 命令处理](https://raw.githubusercontent.com/openwrt/uci/16ff0badbde7e17ec3bd1f827ffe45922956cf86/cli.c)、[ubus `afa57cce` 客户端](https://raw.githubusercontent.com/openwrt/ubus/afa57cce0aff82f4a7a0e509d4387ebc23dd3be7/cli.c)。
- 接口与进程 · [netifd `ea01ed41` 配置加载](https://raw.githubusercontent.com/openwrt/netifd/ea01ed41f3212ecbe000422f3c122a01b93fe874/config.c)、[netifd 接口状态](https://raw.githubusercontent.com/openwrt/netifd/ea01ed41f3212ecbe000422f3c122a01b93fe874/ubus.c)、[procd `42d39376` 服务实例](https://raw.githubusercontent.com/openwrt/procd/42d3937654508b04da64969f9d764ac2ec411904/service/instance.c)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](125-openwrt-packages-and-firmware.md) · [下一章](127-firewall4-and-policy-generation.md)
