# 现代 Linux 网络

**Modern Linux Networking**  
基于 Linux 6.1.194 · 原理、源码、实验与路由器开发

以 Markdown 与 Git 维护的 Linux 网络技术书籍和个人知识库，覆盖协议原理、Linux 实现、内核源码、可复现实验与嵌入式路由器研发。

## 当前进度

**V0.3 技术原理扩写已完成。** 全书七篇 137 章。第六篇另含一篇现实网络专题，第七篇聚焦通用 Linux 路由器原理与产品验证。

各章用具体报文或状态变化解释机制。例如，[第 28 章](part03-layer3/28-fragmentation-pmtu-and-mss.md)从出口 MTU 算到接收端缺失的字节区间，[第 68 章](part05-kernel-networking/68-fib-and-ip-forwarding-internals.md)区分前缀树内回溯与跨表查找，[第 134 章](part07-embedded-router/134-firmware-partitions-and-reliable-upgrades.md)按断电时刻推演试启动与回退。书稿阶段、源码核对和实验验证分别记录，章节状态可用[书稿检查工具](scripts/check_book.py)统计。

查阅概念、命令和源码入口可从[附录](appendices/README.md)开始。[实验索引](labs/README.md)收录了 11 组实验步骤，Linux 网络与样机实验均未验证。源码核对范围见[参考资料](references/README.md)，离线算例与验证状态见对应章节和实验说明。

## 阅读与编写入口

- [在线阅读：现代 Linux 网络](https://net.zhumouren.cn/)
- [全书目录](SUMMARY.md)
- [第 1 章：Linux 网络全景与全书学习路线](part01-fundamentals/01-linux-network-overview.md)
- [第 2 章：网络分层模型与数据包封装](part01-fundamentals/02-network-models-and-encapsulation.md)
- [第 3 章：Ethernet、IP、TCP 与 UDP 协议概览](part01-fundamentals/03-ethernet-ip-tcp-udp-overview.md)
- [从家庭网络到云服务器的 HTTPS 访问全程](part06-advanced-networking/topics/home-to-cloud-service-path.md)
- [AI 协作规则](AGENTS.md)
- [编写规范](docs/writing-guide.md)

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
| `docs/` | 编写规范与网站部署说明 |
| `templates/` | 实验模板；章节结构见编写规范 |
| `appendices/` | 术语、命令与源码查询入口 |
| `labs/` | 实验说明、配置及专用脚本 |
| `examples/` | 可复用示例程序 |
| `scripts/` | 全书共用的维护工具 |
| `references/` | RFC、官方文档与项目索引 |
| `downloads/` | 本地查阅的第三方源码与发布归档，Git 和网站构建均忽略此目录 |
| `assets/` | 截图、插图、可编辑图源及导出图片 |

章节文件名采用“全书章号-英文主题名.md”，例如 `01-linux-network-overview.md`、`16-linux-bridge.md`；章号至少两位，第 100 章起使用三位。章号和阅读顺序由 `SUMMARY.md` 维护，不按篇重新编号。每篇的 `README.md` 说明篇章定位，不重复完整目录。

## 本地检查

需要 Python 3.9 或更新版本，无第三方依赖。在仓库根目录运行：

```sh
python3 scripts/check_book.py
```

工具从 [SUMMARY.md](SUMMARY.md) 读取章序，检查七篇及各章的标题、归属、连续章号、文件名前缀和正文标题层级。章末的全书目录、本篇说明、上一章和下一章须指向正确文件，包括跨篇跳转。

每章按唯一的状态行计入 V0.2 初稿或 V0.3 原理扩写统计；缺失、占位、未知或重复状态会报错。具体写法见[编写规范](docs/writing-guide.md)。统计只反映书稿进度，实验验证情况见[实验索引](labs/README.md)。

工具还检查 Markdown 文件的 UTF-8 编码、LF 换行、文件末尾换行和内联相对链接的文件目标。代码围栏内的示例不参与链接和状态判断；参考式链接应转为编写规范约定的内联链接。

检查不验证外部链接、页面锚点或技术论述，不渲染 Mermaid，也不运行 Linux 网络命令。全书共用维护工具放在 `scripts/`，实验专用脚本保存在对应的 `labs/<topic>/`。

网络实验应在隔离 Linux 环境中运行。书稿可以在 macOS 等系统编辑，实际实验环境按[第 5 章](part01-fundamentals/05-network-lab-environment.md)记录。

## 网站预览与发布

网站使用 pnpm 12.29.0 和 VitePress 2.0.0-alpha.21。在仓库根目录安装依赖后启动预览：

```sh
pnpm install --frozen-lockfile
pnpm docs:dev
```

网站已上线，可通过 [https://net.zhumouren.cn](https://net.zhumouren.cn) 正常访问。GitHub Pages 自动部署流程在推送到 `main` 时触发，VitePress 使用根路径 `/`。详细步骤、构建预览及排查方法见[网站部署说明](docs/site-deployment.md)。
