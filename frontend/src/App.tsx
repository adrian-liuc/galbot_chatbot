import { FormEvent, useCallback, useEffect, useRef, useState } from 'react'

import { getConversations, getMessages, getProducts, streamChat } from './api'
import Markdown from './Markdown'
import type { Conversation, Message, Product } from './api'

const DEFAULT_SUGGESTIONS = [
  '如何初始化 GalbotRobot？',
  '如何读取头部相机的 RGB 数据？',
  '给出设置头部关节角度的 Python 示例',
]

// 按产品给不同的示例问题，覆盖运动控制、导航、双臂协同等不同能力，
// 而不是三条换个型号名字的关节设置问题——切换产品时看得出示例真的变了。
const PRODUCT_SUGGESTIONS: Record<string, string[]> = {
  g1: [
    '如何修改相机分辨率？',
    '如何检查关节是否正常？',
    '机器人比心的 demo 怎么做的？',
    '扬声器没声音怎么办？',
  ],
  s1: [
    '如何修改相机分辨率？',
    '如何检查关节是否正常？',
    '机器人比心的 demo 怎么做的？',
    '扬声器没声音怎么办？',
  ],
}

const emptyMessage = (role: Message['role'], content = ''): Message => ({ role, content })

function Thinking({ text }: { text: string }) {
  return (
    <div className="thinking">
      <span className="thinking-text">{text}</span>
    </div>
  )
}

export default function App() {
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [products, setProducts] = useState<Product[]>([])
  const [selectedProductId, setSelectedProductId] = useState<string | null>(null)
  const [productMenuOpen, setProductMenuOpen] = useState(false)
  const [currentId, setCurrentId] = useState<string | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [status, setStatus] = useState('正在理解问题...')
  const chatRef = useRef<HTMLElement>(null)
  const shouldStickBottom = useRef(true)
  const productMenuRef = useRef<HTMLDivElement>(null)
  const currentProduct = products.find((product) => product.id === selectedProductId) ?? null
  const suggestions = (currentProduct && PRODUCT_SUGGESTIONS[currentProduct.id]) ?? DEFAULT_SUGGESTIONS

  const refreshConversations = useCallback(async () => {
    try {
      setConversations(await getConversations())
    } catch {
      // The chat remains usable when history refresh fails.
    }
  }, [])

  const updateLastAssistant = useCallback((update: (message: Message) => Message) => {
    setMessages((current) => {
      const last = current.at(-1)
      if (!last || last.role !== 'assistant') return current
      return [...current.slice(0, -1), update(last)]
    })
  }, [])

  useEffect(() => {
    void refreshConversations()
    void getProducts().then((list) => {
      setProducts(list)
      setSelectedProductId((current) => current ?? list[0]?.id ?? null)
    })
  }, [refreshConversations])

  useEffect(() => {
    if (!shouldStickBottom.current) return
    requestAnimationFrame(() => {
      const chat = chatRef.current
      if (chat) chat.scrollTop = chat.scrollHeight
    })
  }, [messages])

  useEffect(() => {
    if (!productMenuOpen) return
    const closeIfOutside = (event: MouseEvent) => {
      if (!productMenuRef.current?.contains(event.target as Node)) {
        setProductMenuOpen(false)
      }
    }
    document.addEventListener('mousedown', closeIfOutside)
    return () => document.removeEventListener('mousedown', closeIfOutside)
  }, [productMenuOpen])

  const handleChatScroll = () => {
    const chat = chatRef.current
    if (!chat) return
    const distanceToBottom = chat.scrollHeight - chat.scrollTop - chat.clientHeight
    shouldStickBottom.current = distanceToBottom < 80
  }

  const openConversation = async (conversation: Conversation) => {
    setCurrentId(conversation.id)
    setSelectedProductId(conversation.product)
    setProductMenuOpen(false)
    setMessages(await getMessages(conversation.id))
  }

  const startNewConversation = () => {
    setCurrentId(null)
    setMessages([])
    setInput('')
  }

  const selectProduct = (id: string) => {
    if (loading) return
    if (id !== selectedProductId && currentId !== null) {
      // 切换产品 = 开一个新会话，而不是在老会话里混进另一个产品的上下文；
      // 旧会话留在历史里，没有被清掉。
      setCurrentId(null)
      setMessages([])
      setInput('')
    }
    setSelectedProductId(id)
    setProductMenuOpen(false)
  }

  const send = async (text = input) => {
    const message = text.trim()
    if (!message || loading || !selectedProductId) return

    setInput('')
    setLoading(true)
    setStatus('正在理解问题...')
    setProductMenuOpen(false)
    shouldStickBottom.current = true
    setMessages((current) => [
      ...current,
      emptyMessage('user', message),
      emptyMessage('assistant'),
    ])

    // 每个 SSE token 到达都会触发一次 setState，进而让 Markdown 把累积到目前为止的
    // 全部内容重新解析、重新高亮一遍——答案越长（尤其是代码块多的回答）单次渲染越贵，
    // 越往后越卡。这里把 token 先攒住，按帧合并成一次更新，减少渲染次数。
    let pendingDelta = ''
    let flushHandle: number | null = null

    const flushPendingDelta = () => {
      if (flushHandle !== null) {
        cancelAnimationFrame(flushHandle)
        flushHandle = null
      }
      if (!pendingDelta) return
      const chunk = pendingDelta
      pendingDelta = ''
      updateLastAssistant((last) => ({ ...last, content: last.content + chunk }))
    }

    const scheduleFlush = () => {
      if (flushHandle !== null) return
      flushHandle = requestAnimationFrame(flushPendingDelta)
    }

    try {
      await streamChat(message, currentId, selectedProductId, {
        meta: ({ conversation_id }) => setCurrentId(conversation_id),
        status: ({ content }) => setStatus(content),
        delta: ({ content }) => {
          pendingDelta += content
          scheduleFlush()
        },
        error: ({ message: error }) => {
          flushPendingDelta()
          updateLastAssistant((last) => ({
            ...last,
            content: last.content ? `${last.content}\n\n_${error}_` : error,
          }))
        },
      })
      flushPendingDelta()
      await refreshConversations()
    } catch (error) {
      flushPendingDelta()
      const detail = error instanceof Error ? error.message : '未知错误'
      updateLastAssistant((last) => ({
        ...last,
        content: last.content ? `${last.content}\n\n_请求失败：${detail}_` : `请求失败：${detail}`,
      }))
    } finally {
      setLoading(false)
    }
  }

  const submit = (event: FormEvent) => {
    event.preventDefault()
    void send()
  }

  return (
    <div className="layout">
      <aside>
        <div className="brand">
          <img className="brand-wordmark" src="/galbot-wordmark.png" alt="GALBOT" />
        </div>
        <button className="new-chat" onClick={startNewConversation}>＋ 新建会话</button>
        <div className="history-title">历史会话</div>
        <nav>
          {conversations.map((conversation) => (
            <button
              className={currentId === conversation.id ? 'active' : ''}
              key={conversation.id}
              onClick={() => void openConversation(conversation)}
            >
              <span>⌁</span>
              {conversation.title}
            </button>
          ))}
        </nav>
      </aside>

      <main>
        {products.length > 1 && (
          <div className="product-switch" ref={productMenuRef}>
            <button
              type="button"
              className="product-switch-trigger"
              disabled={loading}
              onClick={() => setProductMenuOpen((open) => !open)}
              title="切换会开始一个新会话，当前对话会保留在历史里"
            >
              {currentProduct?.label ?? '...'}
              <span className="product-switch-caret">▾</span>
            </button>
            {productMenuOpen && (
              <div className="product-menu">
                {products.map((product) => (
                  <button
                    type="button"
                    key={product.id}
                    className={product.id === selectedProductId ? 'active' : ''}
                    onClick={() => selectProduct(product.id)}
                  >
                    {product.label}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
        <section className="chat" ref={chatRef} onScroll={handleChatScroll}>
          {!messages.length && (
            <div className="welcome">
              <div className="hero-icon">
                <img src="/galbot-mark.png" alt="" />
              </div>
              <h1>你好，我是小盖</h1>
              <p>关于机器人二次开发、部署和控制的问题，都可以问我。</p>
              <div className="suggestions">
                {suggestions.map((suggestion) => (
                  <button key={suggestion} onClick={() => void send(suggestion)}>
                    {suggestion}<span>→</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((message, index) => {
            const isPending = loading && index === messages.length - 1 && !message.content
            return (
              <article className={`message ${message.role}`} key={message.id ?? index}>
                <div className="avatar">{message.role === 'user' ? '你' : '小盖'}</div>
                <div className="bubble">
                  {message.role === 'assistant'
                    ? message.content
                      ? (
                        <Markdown
                          content={message.content}
                          docsBaseUrl={currentProduct?.docs_base_url ?? ''}
                          imageBaseUrl={currentProduct?.image_base_url ?? ''}
                          manualBaseUrls={currentProduct?.manual_base_urls ?? {}}
                        />
                      )
                      : isPending
                        ? <Thinking text={status} />
                        : null
                    : <p>{message.content}</p>}
                </div>
              </article>
            )
          })}
        </section>

        <form className="composer" onSubmit={submit}>
          <div>
            <textarea
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && !event.shiftKey) {
                  event.preventDefault()
                  void send()
                }
              }}
              placeholder="输入开发问题，Shift + Enter 换行"
              rows={1}
            />
            <button disabled={!input.trim() || loading || !selectedProductId} aria-label="发送">↑</button>
          </div>
          <small>回答由 AI 生成，请以官方文档与实际 SDK 版本为准</small>
        </form>
      </main>
    </div>
  )
}
