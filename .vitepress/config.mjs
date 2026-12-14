import { readFileSync } from 'node:fs'
import { posix } from 'node:path'
import { defineConfig } from 'vitepress'

const repository = 'https://github.com/zzbamboo/modern-linux-networking'

function pageLink(path) {
  return `/${path.replace(/(^|\/)README\.md$/, '$1index.md')}`
    .replace(/\.md$/, '.html')
    .replace(/index\.html$/, '')
}

// SUMMARY.md 是章序的唯一维护入口，网站侧栏直接读取同一份目录。
function bookSidebar() {
  const summary = readFileSync(new URL('../SUMMARY.md', import.meta.url), 'utf8')
  const sidebar = []
  let group

  for (const line of summary.split('\n')) {
    const entry = /^(  )?- \[([^\]]+)\]\(([^)]+\.md)\)$/.exec(line)
    if (!entry) continue

    const [, nested, label, path] = entry
    const item = { text: label.replace(/`/g, ''), link: pageLink(path) }
    if (nested) {
      group.items ??= []
      group.collapsed = true
      group.items.push(item)
    } else {
      group = item
      sidebar.push(group)
    }
  }

  return sidebar
}

export default defineConfig({
  lang: 'zh-CN',
  title: '现代 Linux 网络',
  description: '基于 Linux 6.1.194 的网络原理、源码、实验与路由器开发知识笔记',
  // 自定义域名 https://net.zhumouren.cn/ 使用域名根路径。
  base: '/',
  lastUpdated: true,
  // 本地下载的第三方源码可能包含 Markdown，不作为书稿页面构建。
  srcExclude: ['downloads/**'],

  // 保留 GitHub 使用的 README.md，构建时映射为网站目录首页。
  rewrites: (path) => path.replace(/(^|\/)README\.md$/, '$1index.md'),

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
      { text: '版本基线', link: '/docs/version-baseline' },
      { text: '部署说明', link: '/docs/site-deployment' },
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
