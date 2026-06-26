import { FormEvent, useCallback, useEffect, useRef, useState } from 'react'
import type { CSSProperties } from 'react'

import {
  clearToken,
  getConversations,
  getMe,
  getMessages,
  getProducts,
  streamChat,
  submitFeedback,
} from './api'
import Login from './Login'
import Markdown from './Markdown'
import type { Conversation, Message, Product } from './api'

const DEFAULT_SUGGESTIONS = [
  'G1 如何开箱开机？',
  'G1 如何进行网络配置？',
  '遥操主从臂设备怎么安装？',
  '遥操机器人的具体步骤',
]

const PRODUCT_SUGGESTIONS: Record<string, string[]> = {
  g1: [
    'G1 如何开箱开机？',
    'G1 如何进行网络配置？',
    '遥操主从臂设备怎么安装？',
    '遥操机器人的具体步骤',
    '抓取放置物体怎么实现？',
    '急停按钮怎么用？',
  ],
  s1: [
    'S1 如何开箱开机？',
    '如何获取激光雷达数据？',
    '如何检查关节是否正常？',
    '如何修改相机分辨率？',
  ],
}

const productLabel = (product: Product) => {
  if (product.id === 'g1') return 'G1/TM01'
  if (product.id === 's1') return 'S1'
  return product.label
}

const emptyMessage = (role: Message['role'], content = ''): Message => ({ role, content })

function Thinking({ text }: { text: string }) {
  return (
    <div className="thinking">
      <span className="thinking-text">{text}</span>
    </div>
  )
}

function FeedbackButtons({
  messageId,
  feedback,
  onVote,
}: {
  messageId: number
  feedback?: 1 | -1
  onVote: (messageId: number, vote: 1 | -1) => void
}) {
  return (
    <div className="feedback">
      <button
        className={`feedback-btn up${feedback === 1 ? ' active' : ''}`}
        title="有帮助"
        aria-label="有帮助"
        onClick={() => onVote(messageId, 1)}
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M7 22H4.6A2.6 2.6 0 0 1 2 19.4v-7.8A2.6 2.6 0 0 1 4.6 9H7" />
          <path d="M7 22V9l4.7-6.1A2 2 0 0 1 15.3 4l-.9 5h4.8a2.8 2.8 0 0 1 2.7 3.5l-1.7 6.8A3.6 3.6 0 0 1 16.7 22H7Z" />
        </svg>
        <span>有帮助</span>
      </button>
      <button
        className={`feedback-btn down${feedback === -1 ? ' active' : ''}`}
        title="没帮助"
        aria-label="没帮助"
        onClick={() => onVote(messageId, -1)}
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M17 2h2.4A2.6 2.6 0 0 1 22 4.6v7.8a2.6 2.6 0 0 1-2.6 2.6H17" />
          <path d="M17 2v13l-4.7 6.1A2 2 0 0 1 8.7 20l.9-5H4.8a2.8 2.8 0 0 1-2.7-3.5l1.7-6.8A3.6 3.6 0 0 1 7.3 2H17Z" />
        </svg>
        <span>没帮助</span>
      </button>
    </div>
  )
}

function FeedbackThanks() {
  const confetti = [
    ['-16px', '-18px', '#96f2c2'],
    ['0', '-24px', '#ffd166'],
    ['18px', '-16px', '#8ec5ff'],
    ['26px', '0', '#ff8fab'],
    ['10px', '18px', '#c7a6ff'],
    ['-12px', '16px', '#5ee7df'],
    ['-24px', '0', '#ffcf5a'],
  ]

  return (
    <div className="feedback-thanks" role="status">
      <span className="feedback-confetti" aria-hidden="true">
        {confetti.map(([x, y, color], index) => (
          <i
            key={`${x}-${y}`}
            style={{
              '--x': x,
              '--y': y,
              '--confetti-color': color,
              '--delay': `${index * 24}ms`,
            } as CSSProperties}
          />
        ))}
      </span>
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M20 6 9 17l-5-5" />
      </svg>
      <span>感谢反馈</span>
    </div>
  )
}

export default function App() {
  const [user, setUser] = useState<{ username: string } | null | undefined>(undefined)
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [products, setProducts] = useState<Product[]>([])
  const [selectedProductId, setSelectedProductId] = useState<string | null>(null)
  const [currentId, setCurrentId] = useState<string | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [feedbackThanks, setFeedbackThanks] = useState<Record<number, boolean>>({})
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [status, setStatus] = useState('正在理解问题...')
  const chatRef = useRef<HTMLElement>(null)
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const shouldStickBottom = useRef(true)
  const feedbackTimers = useRef<Record<number, number>>({})
  const currentProduct = products.find((product) => product.id === selectedProductId) ?? null
  const suggestions = (currentProduct && PRODUCT_SUGGESTIONS[currentProduct.id]) ?? DEFAULT_SUGGESTIONS

  // ── Auth ──────────────────────────────────────────────────────────────────

  useEffect(() => {
    getMe()
      .then((me) => setUser(me))
      .catch(() => setUser(null))
  }, [])

  useEffect(() => {
    const handler = () => setUser(null)
    window.addEventListener('auth-required', handler)
    return () => window.removeEventListener('auth-required', handler)
  }, [])

  const handleLogin = (username: string) => setUser({ username })

  const handleLogout = () => {
    clearToken()
    setUser(null)
    setConversations([])
    setMessages([])
    setCurrentId(null)
  }

  // ── Data loading ──────────────────────────────────────────────────────────

  const refreshConversations = useCallback(async () => {
    getConversations().then(setConversations).catch(() => undefined)
  }, [])

  useEffect(() => {
    if (!user) return
    void refreshConversations()
    void getProducts().then((list) => {
      setProducts(list)
      setSelectedProductId((current) => current ?? list[0]?.id ?? null)
    })
  }, [user, refreshConversations])

  // ── Scroll ────────────────────────────────────────────────────────────────

  const updateLastAssistant = useCallback((update: (message: Message) => Message) => {
    setMessages((current) => {
      const last = current.at(-1)
      if (!last || last.role !== 'assistant') return current
      return [...current.slice(0, -1), update(last)]
    })
  }, [])

  useEffect(() => {
    if (!shouldStickBottom.current) return
    requestAnimationFrame(() => {
      const chat = chatRef.current
      if (chat) chat.scrollTop = chat.scrollHeight
    })
  }, [messages])

  useEffect(() => {
    return () => {
      Object.values(feedbackTimers.current).forEach(window.clearTimeout)
    }
  }, [])

  useEffect(() => {
    const textarea = textareaRef.current
    if (!textarea) return
    const maxHeight = 52
    textarea.style.height = 'auto'
    textarea.style.height = `${Math.min(textarea.scrollHeight, maxHeight)}px`
    textarea.style.overflowY = textarea.scrollHeight > maxHeight ? 'auto' : 'hidden'
  }, [input])

  const handleChatScroll = () => {
    const chat = chatRef.current
    if (!chat) return
    const distanceToBottom = chat.scrollHeight - chat.scrollTop - chat.clientHeight
    shouldStickBottom.current = distanceToBottom < 80
  }

  // ── Navigation ────────────────────────────────────────────────────────────

  const openConversation = async (conversation: Conversation) => {
    setCurrentId(conversation.id)
    setSelectedProductId(conversation.product)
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
      setCurrentId(null)
      setMessages([])
      setInput('')
    }
    setSelectedProductId(id)
  }

  // ── Feedback ──────────────────────────────────────────────────────────────

  const handleVote = async (messageId: number, vote: 1 | -1) => {
    const msg = messages.find((m) => m.id === messageId)
    const voteArg = vote === 1 ? 'up' : 'down'

    setMessages((current) =>
      current.map((m) =>
        m.id === messageId ? { ...m, feedback: vote } : m,
      ),
    )
    setFeedbackThanks((current) => ({ ...current, [messageId]: true }))
    window.clearTimeout(feedbackTimers.current[messageId])
    feedbackTimers.current[messageId] = window.setTimeout(() => {
      setFeedbackThanks((current) => {
        const next = { ...current }
        delete next[messageId]
        return next
      })
      delete feedbackTimers.current[messageId]
    }, 1800)

    await submitFeedback(messageId, voteArg).catch(() => {
      // revert on error
      setMessages((current) =>
        current.map((m) => (m.id === messageId ? { ...m, feedback: msg?.feedback } : m)),
      )
      window.clearTimeout(feedbackTimers.current[messageId])
      delete feedbackTimers.current[messageId]
      setFeedbackThanks((current) => {
        const next = { ...current }
        delete next[messageId]
        return next
      })
    })
  }

  // ── Chat ──────────────────────────────────────────────────────────────────

  const send = async (text = input) => {
    const message = text.trim()
    if (!message || loading || !selectedProductId) return

    setInput('')
    setLoading(true)
    setStatus('正在理解问题...')
    shouldStickBottom.current = true
    setMessages((current) => [
      ...current,
      emptyMessage('user', message),
      emptyMessage('assistant'),
    ])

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
        done: ({ message_id }) => {
          flushPendingDelta()
          if (message_id != null) {
            updateLastAssistant((last) => ({ ...last, id: message_id }))
          }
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

  // ── Render ────────────────────────────────────────────────────────────────

  if (user === undefined) return null

  if (user === null) return <Login onLogin={handleLogin} />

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
              {conversation.title}
            </button>
          ))}
        </nav>
        <div className="sidebar-user">
          <span className="sidebar-user-name">{user.username}</span>
          <button className="sidebar-logout" onClick={handleLogout}>退出</button>
        </div>
      </aside>

      <main>
        {products.length > 1 && (
          <div className="product-switch" aria-label="选择产品">
            {products.map((product) => (
              <button
                type="button"
                key={product.id}
                className={product.id === selectedProductId ? 'active' : ''}
                disabled={loading}
                onClick={() => selectProduct(product.id)}
                title="切换会开始一个新会话，当前对话会保留在历史里"
              >
                {productLabel(product)}
              </button>
            ))}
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
                    <span>{suggestion}</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((message, index) => {
            const isLastMessage = index === messages.length - 1
            const isPending = loading && isLastMessage && !message.content
            const showFeedback =
              message.role === 'assistant' &&
              message.content &&
              message.id != null &&
              (!loading || !isLastMessage)

            return (
              <article className={`message ${message.role}`} key={message.id ?? index}>
                <div className="bubble">
                  {message.role === 'assistant'
                    ? message.content
                      ? (
                        <>
                          <Markdown
                            content={message.content}
                            docsBaseUrl={currentProduct?.docs_base_url ?? ''}
                            imageBaseUrl={currentProduct?.image_base_url ?? ''}
                            manualBaseUrls={currentProduct?.manual_base_urls ?? {}}
                          />
                          {showFeedback && feedbackThanks[message.id!] && <FeedbackThanks />}
                          {showFeedback && !message.feedback && !feedbackThanks[message.id!] && (
                            <FeedbackButtons
                              messageId={message.id!}
                              feedback={message.feedback}
                              onVote={handleVote}
                            />
                          )}
                        </>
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
              ref={textareaRef}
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
