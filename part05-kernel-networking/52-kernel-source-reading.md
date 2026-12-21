# 第 52 章 Linux 6.1.194 网络源码组织、构建与阅读方法

> 状态：V0.3 技术原理已完善。
> 内核基线：Linux 6.1.194，稳定树 Tag `v6.1.194`。
> 软件与文档版本：采用同版内核源码和随附文档。
> 实验状态：已核对发布包和源码。Linux 编译与启动未验证。

## 1. 概述

从网卡收到一个 IPv4 帧，为什么搜索 `ip_rcv(` 很难找到调用者？网络核心按报文类型查表，处理函数可能只以函数指针的形式出现。读源码要同时查**编译条件、注册位置和运行时分派**。本章用这个问题建立后续各章的阅读方法。

## 2. 先定位版本和目录

本篇使用[稳定树发布提交](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/commit/?id=4560fa720c48d7341a248bbd0d722db71ba6b421)。使用 Git 工作树时，对照 `git rev-parse HEAD` 和 `git rev-parse 'v6.1.194^{commit}'`，再检查本地改动。使用发布包时，按[版本基线](../docs/version-baseline.md)核对归档摘要和顶层 `Makefile`。本篇复核的 `linux-6.1.194.tar.xz` 的 SHA-256 为 `d89a1bde5bb55bd15cb2a25403b71b16f34df137108280469c69323ba3ab155b`。厂商同名版本另记补丁集。

| 要回答的问题 | 从哪里读 |
| --- | --- |
| 用户程序能传递什么 | `include/uapi/linux/` 的用户空间接口定义，再找内核解析和校验 |
| 包、设备和协议对象是什么 | `include/linux/` 和 `include/net/` 的结构、内联函数和配置分支 |
| 谁把包交给协议 | `drivers/net/` 的具体驱动、`net/core/` 的公共路径和 `net/ipv4/` 等协议目录 |
| 代码会进入哪种构建 | `Kconfig` 定义选项和依赖，`Makefile` 决定目标，输出目录的 `.config` 记录选择 |

## 3. 从构建目标追到回调

1. 在 `net/Kconfig` 查 `INET`。符号在构建中写作 `CONFIG_INET`，选中后进入 `ipv4/`。其中 `obj-y` 包括 `ip_input.o` 和 `af_inet.o`。其他三态选项还可能生成模块，需另查是否加载。
2. 从 `ip_input.c` 的 `ip_rcv()` 反查 `af_inet.c`。`ip_packet_type` 把 `ETH_P_IP` 与单包回调 `ip_rcv`、批量回调 `ip_list_rcv` 关联。`inet_init()` 用 `dev_add_pack()` 发布这项注册。
3. 回到 [第 61 章](61-packet-receive-path.md)，区分按类型交付、批量交付和被设备接收处理程序提前消费。单包断点没有命中时，先检查选择了哪条分支。

阅读笔记可写成“在什么条件下，谁持有哪个对象，下一步由哪个字段决定，失败时谁释放”。这比只列出函数出现的先后顺序更容易复核。

### 把支持条件和实际执行分开

| 手上的证据 | 能确定什么 | 下一步核对 |
| --- | --- | --- |
| 发布包含 `ip_input.c` | 这个版本提供 IPv4 接收实现 | 查 `CONFIG_INET`，确认它是否进入目标构建 |
| 配置为 `CONFIG_INET=y` | IPv4 子目录的内建目标参与构建 | 查 `inet_init()` 注册的回调及其生效条件 |
| 配置为 `CONFIG_VETH=m` | 同版 `drivers/net/Makefile` 把 `veth.o` 作为模块目标 | 核对模块已构建、可供运行内核加载，并确认有 Veth 实例 |
| 入口事件有 IPv4 skb | 该位置观察到了报文 | 用设备、协议和后续事件区分单包、列表及提前接管 |

源码树回答版本中有哪些实现，输出目录回答本次按什么配置构建，运行机器回答现在加载了什么。两个构建都可能显示 `6.1.194`，但采用不同配置或附带补丁。对照实验时同时保留提交或发布包身份、`.config`、实际 `uname -r` 和发行版补丁记录。

## 4. 内核源码索引与参考资料

| Linux `v6.1.194` | 阅读重点 |
| --- | --- |
| [`Makefile`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Makefile?h=v6.1.194#n2)、[`Documentation/admin-guide/README.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/admin-guide/README.rst?h=v6.1.194#n131) | 版本分量、独立输出目录和默认配置 |
| [`net/Kconfig`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/Kconfig?h=v6.1.194#n71)、[`net/Makefile`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/Makefile?h=v6.1.194#n17)、[`net/ipv4/Makefile`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/Makefile?h=v6.1.194#n6) | 从配置符号追到编译单元 |
| [`drivers/net/Kconfig`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/Kconfig?h=v6.1.194#n404)、[`drivers/net/Makefile`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/Makefile?h=v6.1.194#n33) | Veth 的三态配置与构建目标 |
| [`net/ipv4/af_inet.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/af_inet.c?h=v6.1.194#n1957)、[`net/ipv4/ip_input.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/net/ipv4/ip_input.c?h=v6.1.194#n566) | 类型表、注册与接收入口 |

版本依据见 [Linux 6.1.194 变更记录](https://cdn.kernel.org/pub/linux/kernel/v6.x/ChangeLog-6.1.194)与[官方 SHA-256 清单](https://cdn.kernel.org/pub/linux/kernel/v6.x/sha256sums.asc)。

## 5. 基础验证

以下各章的源码检索均从**解压后的内核源码根目录**执行，只读，无需特权和清理。先找一对注册与使用证据。

```sh
grep -nE '^(VERSION|PATCHLEVEL|SUBLEVEL) =' Makefile
grep -nE 'CONFIG_INET\)|ip_input\.o' net/Makefile net/ipv4/Makefile
grep -nE '^config VETH|CONFIG_VETH' drivers/net/Kconfig drivers/net/Makefile
grep -nE 'ip_packet_type|= ip_(list_)?rcv,' net/ipv4/af_inet.c
```

**预期结果**为版本分量 6、1、194，并能定位两个回调与注册处。再在自有隔离 Linux 虚拟机的区分大小写文件系统上重新解压干净发布包。按[编译依赖说明](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/process/changes.rst?h=v6.1.194)准备本机工具链。在源码根目录以普通用户执行下列命令，任一步失败即停止。

```sh
out=$(mktemp -d) || exit 1
printf '%s\n' "$out"
make O="$out" defconfig &&
grep -x 'CONFIG_INET=y' "$out/.config" &&
make O="$out" -j2 net/ipv4/ip_input.o &&
test -s "$out/net/ipv4/ip_input.o"
```

**预期结果**为启用 IPv4 的配置在输出目录生成目标文件。若默认配置未选中 `INET`，先用同一 `O=` 运行 `menuconfig` 调整并复查。需要完整构建时再运行 `make O="$out" -j2`。记录架构、编译器、配置、目标与退出状态，保留所需日志后仅移除本次打印的临时目录。这里不安装或启动新内核。

## 6. 本章小结

从构建条件确认代码是否存在，从注册表确认谁能接收报文，最后用运行时观察确认实际路径。

## 7. TODO

- [ ] 在隔离 Linux 上保留一次单目标构建日志，对照默认配置与实验内核配置的差异。

[全书目录](../SUMMARY.md) · [本篇说明](README.md) · [上一章](../part04-linux-router/51-linux-router-integration-lab.md) · [下一章](53-network-context-locking-and-rcu.md)
