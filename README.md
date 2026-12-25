# 现代 Linux 网络

[在线阅读](https://net.zhumouren.cn/) · [全书目录](SUMMARY.md) · [GitHub 仓库](https://github.com/zzbamboo/modern-linux-networking)

《现代 Linux 网络》是我整理计算机网络原理与 Linux 网络技术的个人知识库。全书从协议如何封装和传输数据讲起，结合 **Linux 6.1.194** 内核源码分析数据包的接收、转发与发送过程，再通过可复现的网络实验验证这些机制。

## 全书结构

| 篇目 | 内容 |
| --- | --- |
| [第一篇 计算机网络基础](docs/01-network-fundamentals/README.md) | 网络分层、封装、TCP/IP 协议族和各层协议 |
| [第二篇 Linux 网络与内核网络子系统](docs/02-linux-networking/README.md) | 网络设备、收发包路径、协议栈、路由、Netfilter 和流量控制 |
| [第三篇 Linux 高级网络](docs/03-advanced-networking/README.md) | 高级路由、代理与隧道、容器网络、负载均衡和可编程网络 |
| [第四篇 Linux 网络实验](docs/04-network-labs/README.md) | 实验环境、操作步骤和结果验证 |

## 文档维护

正文放在 `docs/` 下。网站侧栏和翻页顺序由 [SUMMARY.md](SUMMARY.md) 生成。新增、移动或重命名章节时，同步更新目录中的标题、链接和层级。

- 每级从 `01` 重新编号。目录和文件名使用小写英文，单词之间用连字符分隔。目录首页使用 `README.md`。
- `SUMMARY.md` 每级缩进两个空格。章、节的目录标题带编号，页面一级标题省略编号。例如，`01-ethernet.md` 的目录标题为「01 Ethernet：以太网协议」，页面标题为「Ethernet：以太网协议」。
- Mermaid 图直接写在文章的 `mermaid` 代码块中。图片和其他图表源文件放在 `assets/`，示例代码放在 `examples/`，实验脚本和配置放在 `labs/`。本地参考源码放在 `downloads/`，该目录不纳入 Git 和网站构建。

## 网站预览与发布

网站使用 VitePress。建议与 GitHub Actions 保持一致，使用 Node.js 24 和 pnpm 12.29.0。在仓库根目录安装依赖并启动开发服务器。

```sh
pnpm install --frozen-lockfile
pnpm docs:dev
```

打开终端显示的本地地址即可预览。修改 Markdown 文件并保存后，页面会自动更新。

发布前可依次检查目录、构建静态网站并预览构建结果。

```sh
pnpm check
pnpm docs:build
pnpm docs:preview
```

`pnpm check` 调用 [scripts/check_book.py](scripts/check_book.py)，核对目录层级、编号、文件链接和一级标题。只有这一步需要 Python 3，无需安装第三方 Python 包。

推送到 `main` 分支后，[GitHub Actions](.github/workflows/deploy-pages.yml) 会自动检查目录并构建网站。检查和构建通过后，将 `.vitepress/dist/` 发布到 GitHub Pages。
