# 第 126 章 Phylib、Phylink 与链路管理

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：Linux `v6.1.194` 的 Phylib、Phylink 和 MediaTek MAC 回调，iproute2 `v6.1.0`。
> 实验状态：未验证，未采集链路事件。

## 1. 概述

`ip link` 显示接口已由管理员启用，仍可能没有载波。判断下一步该查谁，先要知道链路状态来自外部 PHY、固定配置，还是串行接口上的带内信息。本章看 Phylib 与 Phylink 如何分工管理链路状态。

## 2. 定位与设计目标

一条以太网链路的「载波」可能来自三种来源：外部 PHY 的协商、固定链路配置、串行接口（SGMII 等）的带内状态。Phylib 负责 PHY 设备本身的管理，Phylink 负责把 MAC、PHY、PCS 和可选模块协调成一个统一的链路状态，交给 MAC 驱动。设计目标是让驱动不用关心状态来自哪里，只需按 Phylink 的解析结果配置 MAC。

## 3. 软硬件分工与数据路径

PHY 库（Phylib）管理 PHY 设备、协商和状态变化：`phy_state_machine()` 在相应状态调用 `phy_check_link_status()`，后者用 `phy_read_status()` 更新信息。Phylink 协调 MAC、PHY、物理编码子层（PCS）及可选模块，把解析结果交给 MAC 驱动。

| `phylink_resolve()` 的模式 | 主要状态来源 | 首先核对 |
| --- | --- | --- |
| `MLO_AN_PHY` | 来自 PHY 的状态 | 总线、协商能力与对端 |
| `MLO_AN_FIXED` | `phylink_get_fixed_state()` | 固定参数和可选的链路指示信号 |
| `MLO_AN_INBAND` | MAC 或 PCS 的带内状态 | 串行两端设置，若同时连接 PHY，还要检查其链路 |

### 追到 MAC 回调

以 MediaTek 驱动为例，在 `mtk_add_mac()` 中看 `phylink_create()` 和 `mtk_phylink_ops`；打开设备时 `mtk_open()` 调用 `phylink_of_phy_connect()` 和 `phylink_start()`，固定模式可以没有挂接的 PHY；关闭时看 `phylink_stop()` 与 `phylink_disconnect_phy()`。

解析到链路建立后，`phylink_link_up()` 向 MAC 的 `mac_link_up` 回调传入接口、速率、双工和流控信息。若涉及速率匹配，要分别记录介质速率与 MAC 侧速率。链路事件可异步处理，不宜把上述入口拼成一条同步调用栈。

## 4. 关键状态与生命周期

链路状态是一个异步状态机：面板口拔线 → PHY 失链 → Phylib 检测状态变化 → Phylink 更新端口载波和 MAC 配置。各环节之间有时间差。

### 按三个层次观察拔插

面板口已置为管理启用时，拔线会使介质侧 PHY 失链；PHY 状态改变后，链路管理才会更新端口载波和 MAC 配置。若 CPU 口采用固定链路，主机 MAC 仍可维持载波。插回后即使面板口已恢复载波，地址解析、租约、转发表和上游路由仍有各自的恢复时间。用同一时间线记录管理状态、载波及首个稳定应答，才能定位延迟落在哪一段。

## 5. 观测、调试与验证入口

在有独立控制台的隔离板上启动 `ip monitor link`，另开终端分别查看 `ip -d link show` 和面板口、主机口的 `ethtool` 状态。只对空闲测试 LAN 口拔插一次网线，记录对端和本端的恢复顺序。

**预期结果**是外部 PHY 链路变化可反映在对应面板口，而固定 CPU 链路可能保持原状态。

## 6. 边界与失败模式

- **带内 vs 外部 PHY 是两条路径**：写了 `phy-mode = "sgmii"` 只说明串行接口类型，是否采用带内状态还要核对 `managed = "in-band-status"` 及驱动支持；不能把外部网线的协商与芯片间控制字混为一次协商。
- **带内与 PHY 相与**：在本版带内状态分支，存在 PHY 时会把两侧的链路布尔值相与；外部 PHY 报正常而 PCS 无法确认串行连接时，仍可能判定链路未建立。
- **恢复时间分层**：载波恢复不等于业务恢复，地址解析、租约、转发表、上游路由各有恢复时间。

## 7. 基础验证

按上面的观测方法拔插一次空闲测试 LAN 口，记录对端和本端恢复顺序。恢复原接线，确认载波与测试业务恢复，按 Ctrl+C 停止监视。本实验未验证。

## 8. 本章小结

把状态来源、解析模式和 MAC 回调连起来读。载波建立后，再查[第 124 章](124-ethernet-mac-driver-and-dma-debugging.md)的收发路径和[第 127 章](127-dsa-and-bridge-vlan-integration.md)的端口策略。

## 9. TODO

- [ ] 比较固定 CPU 口与带内 PCS 板型，记录首次启动和重新协商的事件次序。

## 10. 参考资料

- Linux `v6.1.194` · [`drivers/net/phy/phy.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/phy/phy.c?h=v6.1.194#n1180)、[`drivers/net/phy/phylink.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/phy/phylink.c?h=v6.1.194#n1311)、[`drivers/net/phy/phylink.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/phy/phylink.c?h=v6.1.194#n1244)、[`Documentation/networking/sfp-phylink.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/networking/sfp-phylink.rst?h=v6.1.194)、[`drivers/net/ethernet/mediatek/mtk_eth_soc.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/mediatek/mtk_eth_soc.c?h=v6.1.194#n655)、[`drivers/net/ethernet/mediatek/mtk_eth_soc.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/ethernet/mediatek/mtk_eth_soc.c?h=v6.1.194#n3914)。
- 工具 · [ethtool(8)](https://man7.org/linux/man-pages/man8/ethtool.8.html)、[`ip-link.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-link.8.in?h=v6.1.0)、[`ip-monitor.8`](https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/man/man8/ip-monitor.8?h=v6.1.0)。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](125-phy-mdio-and-interface-timing.md) · [下一章](127-dsa-and-bridge-vlan-integration.md)
