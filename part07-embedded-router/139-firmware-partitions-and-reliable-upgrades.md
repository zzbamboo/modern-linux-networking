# 第 139 章 固件构建、分区设计与可靠升级

> 状态：V0.2 知识笔记初稿。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：OpenWrt `v24.10.0` MT7622 镜像规则，U-Boot `v2024.10` 文档，RFC 9019 与 RFC 9124，Python 3.9.6。
> 实验状态：已执行离线容量断言，未验证写入、断电恢复或启动回退。

## 1. 概述

新镜像能装进闪存，是升级的必要条件之一。还要保证写入中断后有可启动的系统，启动失败后能选回旧版本，旧版本还能读懂保留的数据。

## 2. 先算每个分区能放什么

沿[第 125 章](125-openwrt-packages-and-firmware.md)的构建记录，逐项核对板型、启动介质、内核、设备树、根文件系统、签名和镜像封装。对原始闪存要考虑擦除粒度、坏块与管理开销，对块设备要核对分区边界和实际写入长度。出厂校准数据和每机身份单独保护。

以下为假设的双槽位（A/B）布局，用 MiB 表示容量。假设扣除介质管理开销后有 128 MiB 可分配，引导及恢复区、设备数据区与持久配置区分别占 12、4、16 MiB。剩余空间均分，槽位大小向下对齐到 1 MiB。

```python
mib = 1 << 20
usable = 128 * mib
reserved = (12 + 4 + 16) * mib
slot = (usable - reserved) // (2 * mib) * mib
assert slot == 48 * mib
assert 47 * mib + 512 * 1024 <= slot
assert 48 * mib + 1 > slot
```

这是容量边界算例，不对应 BPI-R64 的真实分区。应比较包含头部、签名和填充的最终写入长度。下载包的压缩大小不能替代它。

## 3. 从写入到确认

| 阶段 | 本例的持久状态 | 中断后的处理 |
| --- | --- | --- |
| 校验与写入 | A 已确认，B 不可选 | 校验签名、兼容标识、更新序列和摘要，写完回读前仍启动 A |
| 准备试启动 | B 完整，记录候选槽及有限重试次数 | 元数据需要可判定的新旧副本，损坏时仍能定位最后确认槽 |
| 试启动 | B 运行，A 与旧配置仍保留 | 检查根文件系统、关键驱动、管理通道和转发，失败或超时后按授权策略回到 A |
| 确认 | B 成为已确认版本 | 完成兼容的数据迁移，再按策略回收旧副本 |

启动选择记录自身也可能在写入时断电。可用带代次和校验的冗余记录，在新副本完整前保留旧副本。配置采用版本化副本，避免 B 首次启动就把共享配置改成 A 无法解析的格式。防降级策略与授权回退窗口要一起设计，提前提高不可逆的最低允许版本可能封死恢复路径。

## 4. 区分现成机制与产品设计

U-Boot 启用 `CONFIG_BOOTCOUNT_LIMIT` 并设置 `bootlimit` 后，在启动计数**超过**限制时可执行 `altbootcmd`。计数如何保存、备用命令怎样选槽、何时由系统清零都需要平台配套。签名验证还依赖受保护的可信公钥和实际执行的校验链。

OpenWrt 此版 `sysupgrade` 的 `-T` 分支在检查后退出，不进入后面的系统升级调用。镜像检查、保留配置、A/B 试启动是不同能力。不能据此推断任意 OpenWrt 板型都有双槽回退。

## 5. 基础验证

用 Python 3 运行容量算例，无需清理。另在引导状态模拟器中，分别在写入未完成、候选记录写到一半、首次启动未确认、确认完成四处模拟重启。**预期结果**是每次都能选出符合版本策略的完整镜像及配套配置。复位模拟器快照，整个练习无需写入真实设备。

## 6. 本章小结

可靠升级同时保护镜像、启动选择记录和配置。只有新版本能独立提供规定服务，旧版本的恢复责任才可以解除。

## 7. TODO

- [ ] 对实际存储介质核对写入原子性、重试计数持久化和恢复入口的供电条件。

## 8. 参考资料

- 固件更新 · [RFC 9019](https://www.rfc-editor.org/rfc/rfc9019.html)、[RFC 9124](https://www.rfc-editor.org/rfc/rfc9124.html)。
- U-Boot `v2024.10` · [U-Boot 启动计数](https://docs.u-boot.org/en/v2024.10/api/bootcount.html)、[U-Boot 验证启动](https://docs.u-boot.org/en/v2024.10/usage/fit/verified-boot.html)。
- OpenWrt `v24.10.0` · [`target/linux/mediatek/image/mt7622.mk`](https://raw.githubusercontent.com/openwrt/openwrt/v24.10.0/target/linux/mediatek/image/mt7622.mk)、[`package/base-files/files/sbin/sysupgrade`](https://raw.githubusercontent.com/openwrt/openwrt/v24.10.0/package/base-files/files/sbin/sysupgrade)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](138-configuration-state-and-remote-operations.md) · [下一章](140-router-security-credentials-and-reliability.md)
