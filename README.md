# 现代 Linux 网络

**Modern Linux Networking**  
基于 Linux 6.1.194 · 原理、源码、实验与路由器开发

以 Markdown 与 Git 维护的 Linux 网络技术书籍和个人知识库，覆盖协议原理、Linux 实现、内核源码、可复现实验与嵌入式路由器研发。

## 当前进度

**V0.3 技术原理扩写已完成。** 全书七篇 137 章。第六篇另含一篇现实网络专题，第七篇聚焦通用 Linux 路由器原理与产品验证。

各章用具体报文或状态变化解释机制。例如，[第 28 章](part03-layer3/28-fragmentation-pmtu-and-mss.md)从出口 MTU 算到接收端缺失的字节区间，[第 68 章](part05-kernel-networking/68-fib-and-ip-forwarding-internals.md)区分前缀树内回溯与跨表查找，[第 134 章](part07-embedded-router/134-firmware-partitions-and-reliable-upgrades.md)按断电时刻推演试启动与回退。书稿阶段、源码核对和实验验证分别记录，章节状态可用[书稿检查工具](scripts/README.md)统计。

查阅概念、命令和源码入口可从[附录](appendices/README.md)开始。[实验索引](labs/README.md)收录了 11 组实验步骤，Linux 网络与样机实验均未验证。源码核对和离线算例另见[版本基线](docs/version-baseline.md)。

## 阅读与编写入口

- [在线阅读：现代 Linux 网络](https://net.zhumouren.cn/)
- [全书目录](SUMMARY.md)
- [第 1 章：Linux 网络全景与全书学习路线](part01-fundamentals/01-linux-network-overview.md)
- [第 2 章：网络分层模型与数据包封装](part01-fundamentals/02-network-models-and-encapsulation.md)
- [第 3 章：Ethernet、IP、TCP 与 UDP 协议概览](part01-fundamentals/03-ethernet-ip-tcp-udp-overview.md)
- [从家庭网络到云服务器的 HTTPS 访问全程](part06-advanced-networking/topics/home-to-cloud-service-path.md)
- [全书编写主提示词](PROMPT.md)
- [AI 协作规则](AGENTS.md)
- [编写规范](docs/writing-guide.md)
- [版本基线](docs/version-baseline.md)
- [版本与修改记录](CHANGELOG.md)
- [V0.1 目录规划记录](docs/planning/outline-v0.1.md)

## 仓库结构

| 路径 | 用途 |
| --- | --- |
| `part01-fundamentals/` | 网络基础与实验方法 |
| `part02-layer2/` | 二层交换与链路组织 |
| `part03-layer3/` | IP 网络与路由机制 |
| `part04-linux-router/` | 软件路由器与网络服务 |
| `part05-kernel-networking/` | 网络子系统与内核实现 |
| `part06-advanced-networking/` | 代理、异地组网与高级数据平面 |
| `part07-embedded-router/` | 嵌入式路由器研发与产品工程 |
| `docs/` | 编写规范、技术基线与规划记录 |
| `templates/` | 章节与实验模板 |
| `appendices/` | 术语、命令与源码查询入口 |
| `diagrams/` | 独立维护的可编辑图源 |
| `labs/` | 实验说明、配置及专用脚本 |
| `examples/` | 可复用示例程序 |
| `scripts/` | 全书共用的维护工具 |
| `references/` | RFC、官方文档与项目索引 |
| `downloads/` | 本地查阅的第三方源码与发布归档，Git 和网站构建均忽略此目录 |
| `assets/` | 截图、插图及图源导出文件 |

章节文件名采用“全书章号-英文主题名.md”，例如 `01-linux-network-overview.md`、`16-linux-bridge.md`；章号至少两位，第 100 章起使用三位。章号和阅读顺序由 `SUMMARY.md` 维护，不按篇重新编号。每篇的 `README.md` 说明篇章定位，不重复完整目录。

## 本地检查

需要 Python 3.9 或更新版本，无第三方依赖。在仓库根目录运行：

```sh
python3 scripts/check_book.py
```

检查篇章标题、编号、状态、上下章导航、Markdown 相对链接目标及文本编码。外部链接、页面锚点、Mermaid 渲染和 Linux 实验不在此检查范围内。

网络实验应在隔离 Linux 环境中运行。书稿可以在 macOS 等系统编辑，编辑环境与实验环境分别记录，见[版本基线](docs/version-baseline.md)。

## 网站预览与发布

网站使用 pnpm 12.29.0 和 VitePress 2.0.0-alpha.21。在仓库根目录安装依赖后启动预览：

```sh
pnpm install --frozen-lockfile
pnpm docs:dev
```

网站已上线，可通过 [https://net.zhumouren.cn](https://net.zhumouren.cn) 正常访问。GitHub Pages 自动部署流程在推送到 `main` 时触发，VitePress 使用根路径 `/`。详细步骤、构建预览及排查方法见[网站部署说明](docs/site-deployment.md)。
