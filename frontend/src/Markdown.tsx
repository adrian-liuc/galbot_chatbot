import { useDeferredValue, useEffect, useMemo, useRef } from 'react'
import hljs from 'highlight.js/lib/core'
import bash from 'highlight.js/lib/languages/bash'
import cpp from 'highlight.js/lib/languages/cpp'
import json from 'highlight.js/lib/languages/json'
import python from 'highlight.js/lib/languages/python'
import { marked } from 'marked'

const EXTERNAL_PROTOCOLS = new Set(['http:', 'https:', 'mailto:', 'tel:'])
const LANGUAGE_ALIASES: Record<string, string> = {
  c: 'cpp',
  'c++': 'cpp',
  py: 'python',
  sh: 'bash',
  shell: 'bash',
}
const SDK_DOC_BY_TITLE: Record<string, string> = {
  产品概述: 'overview',
  安装与配置: 'installation_and_configuration',
  系统要求: 'installation_system_requirements',
  术语说明: 'installation_terminology',
  版本兼容性检查: 'installation_version_compatibility',
  'PC端部署 - Ubuntu': 'installation_pc_ubuntu',
  'PC端部署 - WSL2': 'installation_pc_wsl2',
  'PC端部署 - VMWare': 'installation_pc_vmware',
  PC端部署: 'installation_pc_deployment',
  机器人端部署: 'installation_robot_deployment',
  Docker部署: 'installation_docker_deployment',
  'Docker 部署': 'installation_docker_deployment',
  入门教程: 'tutorials',
  'Python 示例': 'examples_python',
  'C++ 示例': 'examples_cpp',
  常规操作: 'routine_operations',
  故障排除: 'troubleshooting',
  'Galbot SDK 许可证': 'license',
}

hljs.registerLanguage('bash', bash)
hljs.registerLanguage('cpp', cpp)
hljs.registerLanguage('json', json)
hljs.registerLanguage('python', python)

const escapeHtml = (value: string) => value
  .replaceAll('&', '&amp;')
  .replaceAll('<', '&lt;')
  .replaceAll('>', '&gt;')
  .replaceAll('"', '&quot;')

function stripManualHash(href: string, manualBaseUrls: Record<string, string>) {
  const manualTargets = new Set(
    Object.values(manualBaseUrls).map((manualUrl) => {
      const url = new URL(manualUrl)
      url.hash = ''
      return url.toString()
    }),
  )
  const url = new URL(href)
  const hashless = new URL(url.toString())
  hashless.hash = ''
  return manualTargets.has(hashless.toString()) ? hashless.toString() : href
}

function sdkDocUrl(docsBaseUrl: string, path: string, fragment = '') {
  return docsBaseUrl ? `${docsBaseUrl}/${path}${fragment}` : '#'
}

function sdkDocFromLabel(label: string, docsBaseUrl: string) {
  const normalized = label.trim()
  const match = Object.entries(SDK_DOC_BY_TITLE).find(([title]) => normalized.includes(title))
  return match ? sdkDocUrl(docsBaseUrl, match[1]) : null
}

function resolveLocalAnchor(href: string, docsBaseUrl: string) {
  const fragment = href.toLowerCase()
  if (fragment.endsWith('-struct')) return sdkDocUrl(docsBaseUrl, 'api_cpp_reference', href)
  if (fragment.endsWith('-class')) return sdkDocUrl(docsBaseUrl, 'api_python_reference', href)
  return '#'
}

function resolveHref(href: string, label: string, docsBaseUrl: string, manualBaseUrls: Record<string, string>) {
  const sdkLabelUrl = sdkDocFromLabel(label, docsBaseUrl)

  // 页面里没有真实锚点可跳，原样放行只会把地址栏弄脏（见 #how-to-xxx 这类模型自引用链接），
  // 当成死链接处理，和其他解析失败的链接一致。
  if (href.startsWith('#')) return sdkLabelUrl ?? resolveLocalAnchor(href, docsBaseUrl)

  const documentLink = href.match(/^(?:\.\/)?([^#]+)\.md(#[^\s]*)?$/i)
  if (documentLink) {
    const segments = documentLink[1].split('/')
    if (segments.some((segment) => segment === '..')) return '#'
    // SDK 文档（zh/ 下）都是平铺的单层文件名；带路径分隔符的 .md 来自说明书一类
    // 本地整理的文档（见 chunker._doc_source），文件夹名对应官网的另一套地址（manualBaseUrls），
    // 不能套用 docsBaseUrl。说明书右侧小目录锚点不稳定，这里只保留跳转到说明书大目录。
    if (segments.length > 1) {
      if (sdkLabelUrl) return sdkLabelUrl
      const manualUrl = manualBaseUrls[segments[0]]
      if (!manualUrl) return '#'
      return manualUrl
    }
    // 没配置该产品的文档站地址时，宁可链接失效也不瞎拼一个跳转地址。
    if (!docsBaseUrl) return '#'
    const path = segments.join('/').replace(/\/index$/i, '')
    return `${docsBaseUrl}/${path}${documentLink[2] || ''}`
  }

  try {
    const url = new URL(href)
    if (!EXTERNAL_PROTOCOLS.has(url.protocol)) return '#'
    if (url.hostname === 'developer.galbot.com') {
      if (sdkLabelUrl) return sdkLabelUrl
      return stripManualHash(href, manualBaseUrls)
    }
    return EXTERNAL_PROTOCOLS.has(url.protocol) ? href : '#'
  } catch {
    return '#'
  }
}

function resolveImageSrc(src: string, imageBaseUrl: string) {
  // 绝对地址（外链图片）直接放行，协议不在白名单内的（如 javascript:）拒绝。
  try {
    const url = new URL(src)
    return EXTERNAL_PROTOCOLS.has(url.protocol) ? src : ''
  } catch {
    // 不是绝对 URL，按相对路径处理：后端入库前已经把图片路径统一改写成相对
    // "产品根目录"的路径（不管原文档用 ./image/xxx.png 还是 assets/xxx.jpg），
    // 这里只要拼上 image_base_url 即可，不用关心图片来自哪个子目录。
  }
  if (!imageBaseUrl) return ''
  const segments = src.replace(/^\.\//, '').split('/')
  if (segments.some((segment) => segment === '..' || segment === '')) return ''
  return `${imageBaseUrl}/${segments.map(encodeURIComponent).join('/')}`
}

// 渲染器按产品创建：不同产品的文档链接/图片要解析到不同的 base url，
// 不能用一个挂在模块作用域上的单例渲染器。
function createRenderer(docsBaseUrl: string, imageBaseUrl: string, manualBaseUrls: Record<string, string>) {
  const renderer = new marked.Renderer()

  renderer.code = ({ text, lang }) => {
    const requestedLanguage = (lang || '').trim().split(/\s+/)[0].toLowerCase()
    const candidate = LANGUAGE_ALIASES[requestedLanguage] || requestedLanguage
    const language = hljs.getLanguage(candidate) ? candidate : ''
    const highlighted = language
      ? hljs.highlight(text, { language }).value
      : hljs.highlightAuto(text).value

    return [
      '<div class="code-shell">',
      '<div class="code-toolbar">',
      `<span>${escapeHtml(requestedLanguage || 'text')}</span>`,
      '<button type="button" data-copy-code>复制</button>',
      '</div>',
      `<pre><code class="hljs${language ? ` language-${language}` : ''}">${highlighted}</code></pre>`,
      '</div>',
    ].join('')
  }

  renderer.link = function ({ href, title, tokens }) {
    const label = tokens.map((token) => 'text' in token ? String(token.text) : '').join('')
    const safeHref = resolveHref(href, label, docsBaseUrl, manualBaseUrls)
    const titleAttribute = title ? ` title="${escapeHtml(title)}"` : ''
    const isExternal = /^https?:/i.test(safeHref)
    const externalAttributes = isExternal ? ' target="_blank" rel="noopener noreferrer"' : ''
    return `<a href="${escapeHtml(safeHref)}"${titleAttribute}${externalAttributes}>${this.parser.parseInline(tokens)}</a>`
  }

  renderer.html = ({ text }) => escapeHtml(text)
  renderer.image = ({ href, title, text }) => {
    const safeSrc = resolveImageSrc(href, imageBaseUrl)
    if (!safeSrc) return escapeHtml(text)
    const titleAttribute = title ? ` title="${escapeHtml(title)}"` : ''
    return `<img src="${escapeHtml(safeSrc)}" alt="${escapeHtml(text)}"${titleAttribute} loading="lazy">`
  }
  return renderer
}

marked.setOptions({ gfm: true, breaks: true })

export default function Markdown({
  content,
  docsBaseUrl,
  imageBaseUrl,
  manualBaseUrls,
}: {
  content: string
  docsBaseUrl: string
  imageBaseUrl: string
  manualBaseUrls: Record<string, string>
}) {
  const rootRef = useRef<HTMLDivElement>(null)
  const deferredContent = useDeferredValue(content)
  const html = useMemo(
    () => marked.parse(deferredContent, { renderer: createRenderer(docsBaseUrl, imageBaseUrl, manualBaseUrls) }) as string,
    [deferredContent, docsBaseUrl, imageBaseUrl, manualBaseUrls],
  )

  useEffect(() => {
    const root = rootRef.current
    if (!root) return

    root.querySelectorAll<HTMLButtonElement>('[data-copy-code]').forEach((button) => {
      button.onclick = async () => {
        const code = button.closest('.code-shell')?.querySelector('code')?.textContent || ''
        try {
          await navigator.clipboard.writeText(code)
          button.textContent = '已复制'
        } catch {
          button.textContent = '复制失败'
        }
        window.setTimeout(() => { button.textContent = '复制' }, 1200)
      }
    })
  }, [html])

  return <div className="markdown" ref={rootRef} dangerouslySetInnerHTML={{ __html: html }} />
}
