import { copyFileSync } from 'node:fs'
import { join, posix } from 'node:path'
import { defineConfig } from 'vitepress'
import { bookSidebar } from './sidebar.mjs'

const repository = 'https://github.com/zzbamboo/modern-linux-networking'

export default defineConfig({
  lang: 'zh-CN',
  title: '现代 Linux 网络',
  description: '计算机网络协议、Linux 网络子系统、内核源码分析与可复现的网络实验。源码版本为 Linux 6.1.194。',
  // 自定义域名 https://net.zhumouren.cn/ 使用域名根路径。
  base: '/',
  lastUpdated: true,
  srcExclude: ['AGENTS.md', 'downloads/**', 'assets/**', 'labs/**', 'examples/**', 'scripts/**'],

  // 保留 GitHub 使用的 README.md，构建时映射为网站目录首页。
  rewrites: path => path.replace(/(^|\/)README\.md$/, '$1index.md'),
  buildEnd({ root, outDir }) {
    copyFileSync(join(root, 'CNAME'), join(outDir, 'CNAME'))
  },
  vite: {
    server: { watch: { ignored: ['**/downloads/**'] } },
    plugins: [{
      name: 'book-summary',
      apply: 'serve',
      // 目录也是站点配置的输入，修改时让 VitePress 重新加载导航。
      configureServer({ config }) {
        config.vitepress.configDeps.push(posix.join(config.vitepress.srcDir, 'SUMMARY.md'))
      },
    }],
  },

  markdown: {
    config(md) {
      const renderFence = md.renderer.rules.fence
      md.renderer.rules.fence = (tokens, index, options, env, renderer) => {
        const token = tokens[index]
        if (token.info.trim().split(/\s+/)[0] === 'mermaid') {
          const source = md.utils.escapeHtml(JSON.stringify(token.content))
          return `<MermaidDiagram :source="${source}" />\n`
        }
        return renderFence(tokens, index, options, env, renderer)
      }

      const renderLink = md.renderer.rules.link_open
      md.renderer.rules.link_open = (tokens, index, options, env, renderer) => {
        const token = tokens[index]
        const href = token.attrGet('href')
        if (href && !/^(?:[a-z][a-z\d+.-]*:|\/\/)/i.test(href)) {
          token.attrSet('href', href.replace(/(^|\/)README\.md(?=[?#]|$)/, '$1index.md'))
          // 程序和配置文件链接到 GitHub，复用仓库中唯一一份源码。
          if (/\.(?:py|sh|mjs|json|ya?ml)$/.test(href)) {
            const source = posix.normalize(posix.join(posix.dirname(env.relativePath), href))
            token.attrSet('href', `${repository}/blob/main/${source}`)
          }
        }
        return renderLink(tokens, index, options, env, renderer)
      }
    },
  },

  themeConfig: {
    nav: [
      { text: '首页', link: '/' },
      { text: '全书目录', link: '/SUMMARY' },
      { text: '部署说明', link: '/#网站预览与发布' },
    ],
    sidebar: bookSidebar(),
    socialLinks: [{ icon: 'github', link: repository }],
    outline: { level: [2, 3], label: '本页目录' },
    docFooter: { prev: '上一篇', next: '下一篇' },
    lastUpdated: { text: '最后更新于' },
    sidebarMenuLabel: '全书目录',
    returnToTopLabel: '返回顶部',
    darkModeSwitchLabel: '外观',
    search: { provider: 'local' },
    editLink: {
      pattern: `${repository}/edit/main/:path`,
      text: '在 GitHub 上编辑此页',
    },
  },
})
