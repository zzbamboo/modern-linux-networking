# 第 5 章 Linux 网络实验环境与版本基线

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`；版本身份见[内核资料](../references/kernel.md)。
> 软件与文档版本：在线 iproute2、tcpdump、ethtool 等手册；实验安装版本尚未确定。
> 实验状态：未建立 Linux 运行环境；本章命令与关联实验均未验证。

## 1. 概述

同一条命令在一台机器上能创建 Veth，在另一台机器上却返回 `Operation not permitted`。即使两边安装了相同版本的 `ip`，执行进程的权限、运行的内核和挂载环境也可能不同。先确定实验依赖哪些边界，再讨论报文现象，才能复现和定位差异。

内核版本身份与源码核对范围见[内核资料](../references/kernel.md)，工具和独立软件版本见[项目资料](../references/projects.md)。本章说明如何记录实际实验环境及其与目标基线的差异。当前 macOS 文档维护环境只能用于编辑和检查书稿，不能作为 Linux 6.1.194 的实验结果。

## 2. 基本概念

| 概念 | 含义 |
| --- | --- |
| 目标基线 | 书稿分析和预期验证所依据的版本；本书内核固定为 Linux 6.1.194 |
| 实际环境 | 本次运行的发行版、架构、内核构建、配置、工具和权限，必须另行记录 |
| 隔离环境 | 本书以专用 Linux 虚拟机承载实验内核，再用命名空间划分节点。前者决定能否更换内核，后者决定一条命令会改变哪组接口与路由 |
| 控制台 | 不依赖实验网络的登录路径，用于恢复配置和观察故障 |
| 验证状态 | 区分未验证、实际观察与预期结果；语法和文档检查不等于网络实验 |

实验还应区分“能运行”“机制符合预期”和“性能达到某个水平”。一次连通测试不能证明转发、双栈、隔离或吞吐量都正确。

## 3. 工作原理：分层建立环境

### 3.1 虚拟机、容器与网络命名空间

| 方式 | 内核归属与用途 | 局限 |
| --- | --- | --- |
| Linux 虚拟机（Virtual Machine，VM） | 启动自己的客户机内核，适合固定内核、保留快照与恢复控制台 | 虚拟网卡、宿主机调度会影响性能和硬件现象 |
| Linux 容器 | 通常共享承载它的 Linux 内核，便于分发用户空间工具 | 更换容器镜像不等于更换内核；网络权限可能受限 |
| 网络命名空间（Network Namespace） | 在同一内核中划分接口、路由、Socket 端口等资源，轻量模拟多个节点 | 不隔离内核版本，也不提供完整的文件系统和进程隔离 |

本书基础实验采用“专用 Linux VM → 两个网络命名空间 → 一对 Veth”的最小结构。命名空间隔离范围见 [network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html)，Veth 成对连接模型见 [veth(4)](https://man7.org/linux/man-pages/man4/veth.4.html)。

macOS 上的容器通常运行在额外的 Linux VM 中。需要记录的是承载实验进程的 Linux 内核，而非 macOS 版本或容器发行版名称。不同 CPU 架构也必须单独记录，不能只写“Linux”。

### 3.2 管理网络与实验网络

管理网络只承担登录、下载和控制台接入。基础实验接口均放入专用命名空间，既不接入宿主机物理接口，也不依赖默认路由、NAT 或公网服务。实验中的示例网段使用 [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html) 的文档地址，不能把它们当作公网可路由地址。

需要安装工具或准备内核时，先在 VM 中完成，再保存快照并建立实验拓扑。发行版包管理方式不同，本章按工具能力列出需求，不给出适用于所有系统的安装命令。安装或自行构建目标内核不在这个最小实验中自动执行，构建方法在[第 52 章](../part05-kernel-networking/52-kernel-source-reading.md)展开。

### 3.3 从搭建结果判断故障在哪一层

1. 记录实际版本、权限与拓扑，确认资源名称未被占用。
2. 建立最小配置，先验证接口与地址，再验证协议和应用。
3. 在明确的命名空间与接口观察，保存命令、抓包位置及实际结果。
4. 一次改变一个条件，对照前后的差异。
5. 停止进程、清理专属资源，确认管理路径和实验资源状态。

如果内核不是 6.1.194，仍可将运行结果作为版本对照，但必须注明差异，不能回填为基线验证。仅有 `uname -r` 也不足以证明源码相同：发行版和厂商可能保留额外补丁，应同时保留内核包版本、来源、构建配置和可获得的源码 Commit。

以直连实验为例，创建命名空间需要内核支持以及创建空间、绑定挂载的权限。进入成功后，`ip link add … type veth` 才会进一步验证路由 Netlink 接口和 Veth 设备类型是否可用。最后，Echo 请求才会验证两端的配置与数据路径。记录最先失败的步骤和它的错误，后续步骤的结果才有解释依据。

| 已到达的步骤 | 只改变或核对一个条件 | 下一条证据 |
| --- | --- | --- |
| 工具启动，创建空间失败 | 检查命令是否运行在目标客户机，以及该环境能否创建网络空间和执行绑定挂载 | 重新列举命名入口，确认目标空间出现 |
| 两个空间存在，创建 Veth 失败 | 检查 Veth 内核配置、模块是否可用及设备管理权限 | 在两边分别查询端点，核对对端关系 |
| 接口和地址都存在，Echo 失败 | 核对两端管理状态和载波，再检查路由与邻居 | 将 [第 6 章](06-network-interfaces-and-devices.md)的断链对照作为参照，并用[第 13 章](13-network-observation-and-packet-capture.md)的方法查找请求在哪一侧消失 |

### 3.4 为什么同一台实验机上的第二轮结果会不同

两轮都在 A 发起一次到 B 的单跳请求。第一轮从空邻居表开始，计时包含询问下一跳、收到应答以及随后 IP 包往返。紧接着再发，已有可用映射便可直接封装。若只保留第二轮较短的耗时，无法用它比较两种虚拟化方式的转发开销。这里变的是初始状态，运行内核和工具版本都可以完全相同。

可以把实验条件拆成三列记录。拓扑列写接口所属命名空间和地址，初态列写启动前已有的路由、邻居及相关规则，操作列写唯一刻意改变的条件。研究冷启动就分别创建等价的独立拓扑；研究稳态就分别预热，再从同一事件开始计时。这样即使复测者的接口编号不同，仍能重建相同的因果条件。邻居状态的具体含义见[第 26 章](../part03-layer3/26-arp-ndp-and-neighbors.md)。

## 4. Linux 实现概览：工具与环境记录

### 4.1 检查工具与权限

| 能力 | 工具或条件 | 最小实验中的用途 |
| --- | --- | --- |
| 链路、地址、路由和命名空间 | iproute2：`ip`、`ss` | 建立拓扑、观察状态与 Socket |
| 连通性 | iputils：`ping` | 检查直连 IPv4 路径 |
| 抓包 | tcpdump 与 libpcap | 观察 TCP 建连和关闭 |
| 驱动与特性查询 | ethtool | 第 6 章可选的物理网卡观察 |
| TCP 应用 | Python 3 | 不依赖外部服务的最小客户端与服务端 |
| 权限与内核能力 | `sudo`/root、网络命名空间、Veth、IPv4 | 创建隔离资源、配置链路与抓包 |

`ip netns` 涉及命名空间和挂载操作，受限容器中仅授予网络管理能力也可能不够；本实验使用专用 VM 中的 `sudo`。`Operation not permitted` 应先检查权限和运行环境；不支持某设备类型时，检查内核配置与模块。工具版本与功能支持不能从内核版本推定，命令语义参考 [ip-netns(8)](https://man7.org/linux/man-pages/man8/ip-netns.8.html)和 [ip-link(8)](https://man7.org/linux/man-pages/man8/ip-link.8.html)。

在目标 Linux VM 中记录以下只读信息；各工具不存在时如实记录，再按发行版方法准备所需软件：

```sh
date -u '+%Y-%m-%dT%H:%M:%SZ'
cat /etc/os-release
uname -r
uname -m
cat /proc/version
id
ip -Version
ss -V
ping -V
tcpdump --version
ethtool --version
python3 --version
```

内核配置可从实际环境提供的 `/boot/config-<内核 release>` 或 `/proc/config.gz` 等位置读取，也可能不对运行环境开放。不要仅因文件缺失就判定未启用功能，需结合内核构建记录和实际创建结果判断。

### 4.2 直连实验的内核配置索引

2026-12-15 按 Linux `v6.1.194` 发布包核对以下配置定义。实际虚拟机是否启用这些选项、能否加载模块以及发行版补丁差异仍需单独记录。

| 观察对象 | 源码入口 | 核对内容 |
| --- | --- | --- |
| 网络命名空间 | [`init/Kconfig`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/init/Kconfig?h=v6.1.194#n1268) | `CONFIG_NET_NS` 位于命名空间选项组内，依赖 `CONFIG_NET` |
| Veth 设备对 | [`drivers/net/Kconfig`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/Kconfig?h=v6.1.194#n404) | `CONFIG_VETH` 为三态选项。若编译成模块，还要检查目标系统能否加载 |
| IPv4 通信 | [`net/Kconfig`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/Kconfig?h=v6.1.194#n71) | `CONFIG_INET` 对应 TCP/IP 网络支持 |
| 接口抓包 | [`net/packet/Kconfig`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/packet/Kconfig?h=v6.1.194) | `CONFIG_PACKET` 提供包套接字。直连可用时仍需单独确认抓包能力和权限 |

### 4.3 记录实际环境

每个实验沿用[实验模板](../templates/lab.md)，至少填写以下记录：

| 项目 | 应记录的内容 |
| --- | --- |
| 时间与位置 | 执行日期、VM/主机标识、操作者权限 |
| 内核身份 | 实际 release、源码或软件包来源、Tag/Commit、配置与补丁差异 |
| 用户空间 | 发行版、架构、工具及依赖版本 |
| 拓扑 | 命名空间、接口、地址、路由及资源归属 |
| 观察 | 完整命令、所在节点、抓包接口、预期与实际差异 |
| 退出条件 | 进程停止、配置恢复、专属资源清理结果 |

做对照时，每条记录写明修改前的观测、唯一改动、修改后的观测和恢复结果。以关闭 B 的 Veth 为例，预期顺序是 A 原先可达 B、关闭 B 后 A 失去载波、恢复 B 后再次可达。这个序列比单独保存一份失败的 `ping` 输出更容易区分链路依赖与初始配置错误。实际日志按实验取得的结果填写。

## 5. 基础实验：两个隔离节点直连

按[基础网络隔离实验](../labs/network-basics/README.md)建立两个命名空间和一对 Veth，配置文档地址后执行直连 Echo 测试。这里先按步骤使用相关工具，[第 7 章](07-iproute2-and-network-configuration.md)、[第 8 章](08-network-namespaces.md)和[第 9 章](09-veth-dummy-loopback.md)再解释其配置模型。

完成标准包括两端接口、地址和直连路由均可查询，Echo 收到应答，以及清理后实验名称和进程均已消失。拓扑创建、检查、失败诊断和清理命令统一见实验目录。

验证状态：**未验证**。当前仓库没有可用的 Linux 6.1.194 实验运行记录。文档检查只覆盖书稿结构和相对链接，不会创建命名空间、修改网络配置或执行探测。

## 6. 本章小结

可复现实验需要同时固定技术目标、记录实际环境并定义观察与清理方法。虚拟机承担内核和系统边界，命名空间承担轻量网络拓扑；它们解决不同层次的问题。

## 7. TODO

- [ ] 准备能够启动 Linux 6.1.194 的专用 VM，记录内核来源、配置和构建身份。
- [ ] 填写第一份实际环境记录，运行并清理最小直连实验。
- [x] 核对直连实验的命名空间、Veth 与 IPv4 配置入口。
- [ ] 在[双栈转发](../labs/dual-stack-routing/README.md)和[故障注入](../labs/traffic-control/README.md)实验中记录新增能力与版本要求。
- [ ] 性能实验开始前补充 CPU、虚拟化方式、队列、卸载和负载记录。

## 8. 参考资料

- [network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html)：网络资源隔离范围；在线 man-pages 6.19。
- [ip-netns(8)](https://man7.org/linux/man-pages/man8/ip-netns.8.html)、[ip-link(8)](https://man7.org/linux/man-pages/man8/ip-link.8.html)、[veth(4)](https://man7.org/linux/man-pages/man4/veth.4.html)：命名空间与虚拟链路接口。
- [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html)：IPv4 文档地址。
- [Linux 内核和系统接口索引](../references/kernel.md)、[用户空间项目资料](../references/projects.md)：版本身份与工具资料入口。

协议和接口资料于 2026-12-11 查阅，内核配置定义于 2026-12-15 核对，2026-12-18 补核包套接字和命名空间准备条件。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](04-tcp-connections-and-congestion-control.md) · [下一章](06-network-interfaces-and-devices.md)
