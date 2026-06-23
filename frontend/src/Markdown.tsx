import { useDeferredValue, useEffect, useMemo, useRef } from 'react'
import hljs from 'highlight.js/lib/core'
import bash from 'highlight.js/lib/languages/bash'
import cpp from 'highlight.js/lib/languages/cpp'
import json from 'highlight.js/lib/languages/json'
import python from 'highlight.js/lib/languages/python'
import { marked } from 'marked'

const DOCS_BASE_URL = 'https://developer.galbot.com/docs/SDK/1.9.0/g1/zh'
const EXTERNAL_PROTOCOLS = new Set(['http:', 'https:', 'mailto:', 'tel:'])
const LANGUAGE_ALIASES: Record<string, string> = {
  c: 'cpp',
  'c++': 'cpp',
  py: 'python',
  sh: 'bash',
  shell: 'bash',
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

function resolveHref(href: string) {
  if (href.startsWith('#')) return href

  const documentLink = href.match(/^(?:\.\/)?([^#]+)\.md(#[^\s]*)?$/i)
  if (documentLink) {
    const segments = documentLink[1].split('/')
    if (segments.some((segment) => segment === '..')) return '#'
    const path = segments.join('/').replace(/\/index$/i, '')
    return `${DOCS_BASE_URL}/${path}${documentLink[2] || ''}`
  }

  try {
    const url = new URL(href)
    return EXTERNAL_PROTOCOLS.has(url.protocol) ? href : '#'
  } catch {
    return '#'
  }
}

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
  const safeHref = resolveHref(href)
  const titleAttribute = title ? ` title="${escapeHtml(title)}"` : ''
  const externalAttributes = /^https?:/i.test(safeHref)
    ? ' target="_blank" rel="noopener noreferrer"'
    : ''
  return `<a href="${escapeHtml(safeHref)}"${titleAttribute}${externalAttributes}>${this.parser.parseInline(tokens)}</a>`
}

renderer.html = ({ text }) => escapeHtml(text)
renderer.image = ({ text }) => escapeHtml(text)

marked.setOptions({ gfm: true, breaks: true, renderer })

export default function Markdown({ content }: { content: string }) {
  const rootRef = useRef<HTMLDivElement>(null)
  const deferredContent = useDeferredValue(content)
  const html = useMemo(() => marked.parse(deferredContent) as string, [deferredContent])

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
