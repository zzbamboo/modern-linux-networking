# VitePress 预览与 GitHub Pages 部署

书稿直接从仓库根目录构建为静态网站。Markdown 文件保留原有位置和相对链接，`README.md` 在构建时映射为各目录的 `index.html`；网站侧栏自动读取 [SUMMARY.md](../SUMMARY.md)，不另行维护章序。网站中的程序、配置和锁文件链接指向 GitHub 上的对应源码，发布前需一并推送。

## 当前线上状态

在线阅读：[现代 Linux 网络](https://net.zhumouren.cn/)。VitePress 使用域名根路径 `/`，访问时无需添加仓库名。

2026-12-14，用户确认上述地址已可通过 HTTPS 正常访问本项目。下文保留本地预览、发布和域名配置步骤，供后续维护参考。

## 工具版本与本地预览

项目沿用用户已安装的 **pnpm 12.29.0、VitePress 2.0.0-alpha.21**，依赖版本记录在 [package.json](../package.json) 和 [pnpm-lock.yaml](../pnpm-lock.yaml)。Node.js 要求为 22.12.0 或更新版本，GitHub Actions 配置使用 Node.js 24。

`npm install -g pnpm` 安装全局包管理器；`pnpm add -D vitepress@next` 安装执行命令所在项目的依赖。在其他项目中安装 VitePress，不会自动为本项目创建依赖声明。pnpm 的共享存储可以复用相同版本的已下载包，但各项目仍需自己的依赖声明和本地链接。

在本仓库根目录运行：

```sh
# 首次克隆后安装锁定依赖；已有 node_modules 时可以直接启动。
pnpm install --frozen-lockfile
pnpm docs:dev
```

按终端输出访问本地网址，默认地址为 `http://localhost:5173/`。停止服务使用 `Ctrl+C`。

发布前检查并预览构建产物：

```sh
python3 scripts/check_book.py
pnpm docs:build
pnpm docs:preview
```

预览默认地址为 `http://localhost:4173/`。构建目录为 `.vitepress/dist/`，依赖、缓存和构建产物均不提交到 Git。构建不执行正文中的 Linux 网络实验。

当前配置提供中文导航、本地全文搜索、篇章侧栏、页内目录和 Mermaid 图表渲染；书稿中的原始图源保持一份。

## Mermaid 图表

VitePress 默认将 Mermaid 围栏作为代码块显示，需要额外接入渲染。本项目固定使用 Mermaid 12.4.1，通过 [Markdown 配置](../.vitepress/config.mjs)将语言标识为 `mermaid` 的代码块交给主题中的 `MermaidDiagram` 组件；其他代码块沿用原有渲染。

正文继续使用标准 Mermaid 围栏，无须修改已有图源：

````md
```mermaid
flowchart LR
    A[Markdown 图源] --> B[网页中的 SVG 图表]
```
````

组件仅在浏览器挂载后按需加载 Mermaid，避免静态构建访问 DOM；站内切换章节和切换深浅主题时重新渲染。图表渲染失败时保留源码并显示错误信息。渲染依赖随网站构建，不需要访问外部 CDN；禁用 JavaScript 时显示源码。

更新依赖和网站配置后，重新启动 `pnpm docs:dev`；检查发布版本时运行 `pnpm docs:build` 与 `pnpm docs:preview`。构建通过只验证打包与静态生成，图形、中文标签和主题效果还需在浏览器中检查，可用第 1—3、6 章的流程图和第 4 章的 TCP 握手时序图验证。

2026-12-14 验证记录：本地静态构建与书稿检查通过，用户手动确认 Mermaid 已正常渲染；未单独记录全部图表、站内导航及深浅主题切换的逐项验收结果。

2026-12-15 从本地构建的章节页面提取 25 份 Mermaid 图源，在无界面 Chrome 中用项目锁定的 Mermaid 12.4.1 分别按默认和深色主题渲染。50 次均生成带 `viewBox` 的 SVG。此次检查覆盖图源和渲染器，未逐图检查视觉布局或模拟站内切页。

## GitHub Pages 首次发布

以下步骤用于首次发布或重新配置。

1. 打开仓库 [Settings → Pages](https://github.com/zzbamboo/modern-linux-networking/settings/pages)，在 **Build and deployment → Source** 中选择 **GitHub Actions**。
2. 检查并提交本次网站配置，将提交推送到 `main`。需要纳入版本管理的文件包括 `.vitepress/config.mjs`、`.github/workflows/deploy-pages.yml`、`package.json`、`pnpm-lock.yaml`、`.gitignore` 以及本次配套文档。
3. 在仓库 [Actions](https://github.com/zzbamboo/modern-linux-networking/actions) 中查看 **Deploy VitePress to GitHub Pages**。流程依次安装依赖、检查书稿、构建网站、上传静态产物并部署；也可以通过 **Run workflow** 手动触发。
4. 完成下节自定义域名绑定并部署成功后，访问 [现代 Linux 网络在线阅读](https://net.zhumouren.cn/)，检查首页和章节页面。

GitHub 的构建环境独立于本机，需要自行安装 pnpm 和锁定依赖。流程使用 GitHub 提供的 `GITHUB_TOKEN` 和 Pages 部署权限，无须额外配置个人访问令牌，也无须手工维护 `gh-pages` 分支。

后续推送到 `main` 会自动重新构建与发布。仓库是否能启用 Pages 取决于仓库可见性及账号方案，具体见 [GitHub Pages 官方说明](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)。

## 单独绑定 net.zhumouren.cn

目标是分别使用 `blog.zhumouren.cn` 访问 Blog、`net.zhumouren.cn` 访问本书。GitHub Pages 支持为各仓库单独设置自定义域名；如果 Blog 使用的是用户站点仓库，它的域名可能被其他项目站点默认继承，在本仓库设置独立域名即可覆盖这种继承。参见 [GitHub 自定义域名与多仓库规则](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/about-custom-domains-and-github-pages#using-a-custom-domain-across-multiple-repositories)。

需要重新绑定域名时，按以下顺序配置：

1. 打开**本仓库** [Settings → Pages](https://github.com/zzbamboo/modern-linux-networking/settings/pages)，保持 Source 为 **GitHub Actions**。在 **Custom domain** 中填写 `net.zhumouren.cn` 并保存，不带 `https://` 或路径。此时 DNS 检查可能尚未通过。
2. 打开 `zhumouren.cn` 的 DNS 解析后台，新增以下记录；Blog 继续使用原有的 `blog` 解析记录和仓库域名绑定。

   | 类型 | 主机记录 | 记录值 | TTL |
   | --- | --- | --- | --- |
   | CNAME | `net` | `zzbamboo.github.io` | 默认或自动 |

   某些 DNS 后台要求完整主机名，此时填写 `net.zhumouren.cn`。记录值只填写 `zzbamboo.github.io`，不带协议和仓库路径，也不填写 Blog 的自定义域名。若 `net` 已有冲突的 A、AAAA 或 CNAME 记录，应先按实际用途处理冲突。
3. 本项目的 [VitePress 配置](../.vitepress/config.mjs)已改为 `base: '/'`，对应 `https://net.zhumouren.cn/`。将本次配置与说明提交、推送到 `main`，等待 Actions 部署成功。
4. 等待 Pages 的 DNS 检查与 HTTPS 证书签发完成后，勾选 **Enforce HTTPS**，再访问 `https://net.zhumouren.cn/`。DNS 传播和 HTTPS 选项就绪可能需要等待，GitHub 官方说明最长可能各需 24 小时。

DNS 的 CNAME 负责将域名解析到 GitHub；Pages 中的 Custom domain 负责将域名绑定到当前仓库。因此，两个站点的 DNS 即使同指向 `zzbamboo.github.io`，仍可以展示各自仓库的内容。本仓库采用自定义 Actions 发布，GitHub 官方明确说明这种方式不要求 `CNAME` 文件，域名应在 Pages 设置中绑定。配置依据见 [GitHub 子域名设置说明](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site#configuring-a-subdomain)。

可以在本机查询 DNS：

```sh
dig +short CNAME net.zhumouren.cn
```

预期结果为 `zzbamboo.github.io.`；本文未记录实际 DNS 查询输出，线上访问确认见[当前线上状态](#当前线上状态)。

## 路径配置与排查

[VitePress 配置](../.vitepress/config.mjs)中的 `base` 已设置为 `/`，对应自定义域名 `https://net.zhumouren.cn/`。访问时无需添加仓库名。若以后撤销独立域名，改用 `https://zzbamboo.github.io/modern-linux-networking/` 这类项目子路径，应将 `base` 恢复为 `/modern-linux-networking/` 并重新构建。

| 现象 | 检查位置 |
| --- | --- |
| 首页 404 | Pages 的 Source 是否为 GitHub Actions；部署是否成功；本仓库的 Custom domain 是否为 `net.zhumouren.cn` |
| 页面没有样式或脚本加载失败 | `base` 是否与实际发布路径一致 |
| 访问后进入 Blog | 是否在本仓库单独绑定域名；DNS 的 `net` 记录是否指向 `zzbamboo.github.io`；浏览器是否缓存旧重定向 |
| HTTPS 尚不可用 | DNS 检查是否通过；Pages 证书是否签发完成；Enforce HTTPS 是否已可选 |
| 更新后网页未变化 | 改动是否已推送到 `main`；最新部署是否完成 |
| Mermaid 仍显示源码或报错 | 是否安装锁定依赖并重启开发服务；围栏语言是否为 `mermaid`；浏览器脚本是否加载成功；图表旁的错误提示是否指出语法问题；线上是否已重新部署 |
| 构建失败 | Actions 的安装、书稿检查或构建步骤日志；先在本地运行相同命令 |

配置依据：[VitePress 部署指南](https://vitepress.dev/guide/deploy)、[路由与重写](https://vitepress.dev/guide/routing)、[GitHub Pages 自定义工作流](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)、[GitHub Pages 自定义域名](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site)。首次查阅日期：2026-12-11；自定义域名规则于 2026-12-14 核对。

Mermaid 接入依据：[VitePress Markdown 扩展](https://vitepress.dev/guide/markdown#advanced-configuration)、[默认主题扩展](https://vitepress.dev/guide/extending-default-theme)、[SSR 兼容说明](https://vitepress.dev/guide/ssr-compat)和 [Mermaid API 用法](https://mermaid.js.org/config/usage.html#api-usage)，于 2026-12-14 查阅。依赖版本由锁文件固定。

[项目首页](../README.md) · [全书目录](../SUMMARY.md)
