# 技术版本基线

## 基线与当前核对范围

全书最终内核分析基线固定为 **Linux 6.1.194**，属于 Linux 6.1.y 稳定分支。后续源码索引和分析统一使用稳定树 Tag `v6.1.194`。

| 对象 | 当前记录 | 状态与适用范围 |
| --- | --- | --- |
| 书稿 | V0.2 进行中 | 第 1—6 章知识笔记初稿，其余 136 章待编写 |
| Linux 内核版本 | **6.1.194** | 2026-12-11 按用户要求固定为全书最终基线 |
| 源码仓库 | `https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git` | Linux 稳定树，6.1.y 系列 |
| Git Tag | `v6.1.194` | 固定补丁版本，不跟随稳定分支 HEAD |
| 发布 Commit | `4560fa720c48d7341a248bbd0d722db71ba6b421` | 已按官方 `ChangeLog-6.1.194` 首个提交核对 |
| 第 1 章源码索引 | 稳定树 Tag `v6.1.194` | 链接已切换到固定 Tag；此前 `v6.1` 入口的补丁级内容待逐项复核，未下载、构建或运行内核 |
| 第 4、6 章源码索引 | 稳定树 Tag `v6.1.194` | 在线文件访问未成功，仅登记待核对入口；未据此分析调用关系、成员布局或默认行为 |
| 内核官方文档 | `docs.kernel.org/6.1/` | 6.1 系列辅助资料，不等同于 6.1.194 的逐项实现依据 |
| Linux man-pages | 在线页面标注 6.19 | 用于 Socket、TCP、UDP、Veth 与网络命名空间接口概念，不作为内核 6.1.194 源码依据 |
| iproute2、nftables、ethtool 等 | TODO：待实验环境确定后记录 | 第 4—6 章补充 ip-link、ip-address、ip-netns、ss 与 ethtool 在线手册；命令未运行，不宣称兼容性已验证 |
| tcpdump 与 iputils | 在线手册；实验安装版本待记录 | 第 2、3 章抓包及 Echo 观察参考，尚未运行 |
| Python Socket 文档 | 3.9 系列在线文档，查阅时页面标注 3.9.25 | 第 3 章 UDP 与第 4—6 章共用 TCP 示例的接口参考；Linux 实验中的 Python 版本待记录 |
| OpenWrt、FRRouting、代理与组网软件 | TODO：在对应章节开始前确定 | 分别记录版本，不由 Linux 版本推定 |
| 文档维护环境 | macOS（Darwin）；Python 3.9.6；Git 2.54.0 | 2026-12-11 读取，仅用于文档与本地检查 |
| Linux 实验环境 | 未建立；目标内核为 6.1.194 | 发行版、架构、实际内核、工具及功能配置待运行时记录 |
| 基础网络隔离实验 | `labs/network-basics/`，未验证 | 已编写双命名空间拓扑、TCP 状态与 Veth 链路观察步骤；语法检查不等于 Linux 运行验证 |

主线 `v6.1`、稳定树 `v6.1.194` 与厂商定制内核分别记录；其他版本的代码仅作对照，并注明与最终基线的差异。固定版本不代表已经完成源码分析或实验验证。

版本身份已通过 [kernel.org 官方变更记录](https://cdn.kernel.org/pub/linux/kernel/v6.x/ChangeLog-6.1.194)和[维护者源码镜像中的 Makefile](https://raw.githubusercontent.com/gregkh/linux/v6.1.194/Makefile)交叉核对。后者的 `VERSION`、`PATCHLEVEL`、`SUBLEVEL` 分别为 6、1、194。源码树页面的在线访问未成功，相关目录与头文件的补丁级复核仍保留为待办。

## 实验与源码记录规则

- 源码：仓库地址、主线/稳定分支/厂商分支、Tag 或 Commit，以及核对范围。
- 实验：发行版、CPU 架构、内核版本、工具版本、所需权限与内核功能、执行日期和验证状态。
- 性能：补充硬件、拓扑、负载、卸载与队列配置、测量口径和原始结果位置。
- 在线资料：记录可确认的文档版本及查阅日期；没有版本信息时明确未固定版本。

## 已使用资料

- [Linux 6.1 网络文档](https://docs.kernel.org/6.1/networking/index.html)
- [Linux 稳定树 `v6.1.194`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/?h=v6.1.194)
- [Linux 6.1.194 官方变更记录](https://cdn.kernel.org/pub/linux/kernel/v6.x/ChangeLog-6.1.194)
- [Linux 6.1.194 Makefile](https://raw.githubusercontent.com/gregkh/linux/v6.1.194/Makefile)
- [Socket 接口手册](https://man7.org/linux/man-pages/man7/socket.7.html)
- [网络命名空间手册](https://man7.org/linux/man-pages/man7/network_namespaces.7.html)

以上在线资料于 2026-12-11 查阅。进一步索引见[内核资料](../references/kernel.md)。
