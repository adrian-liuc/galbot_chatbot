import { FormEvent, useCallback, useEffect, useRef, useState } from 'react'

import { getConversations, getMessages, streamChat } from './api'
import Markdown from './Markdown'
import type { Conversation, Message } from './api'

const suggestions = [
  '如何初始化 GalbotRobot？',
  '如何读取头部相机的 RGB 数据？',
  '给出设置头部关节角度的 Python 示例',
]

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
  const [currentId, setCurrentId] = useState<string | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [status, setStatus] = useState('正在理解问题...')
  const chatRef = useRef<HTMLElement>(null)
  const shouldStickBottom = useRef(true)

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
  }, [refreshConversations])

  useEffect(() => {
    if (!shouldStickBottom.current) return
    requestAnimationFrame(() => {
      const chat = chatRef.current
      if (chat) chat.scrollTop = chat.scrollHeight
    })
  }, [messages])

  const handleChatScroll = () => {
    const chat = chatRef.current
    if (!chat) return
    const distanceToBottom = chat.scrollHeight - chat.scrollTop - chat.clientHeight
    shouldStickBottom.current = distanceToBottom < 80
  }

  const openConversation = async (id: string) => {
    setCurrentId(id)
    setMessages(await getMessages(id))
  }

  const startNewConversation = () => {
    setCurrentId(null)
    setMessages([])
    setInput('')
  }

  const send = async (text = input) => {
    const message = text.trim()
    if (!message || loading) return

    setInput('')
    setLoading(true)
    setStatus('正在理解问题...')
    shouldStickBottom.current = true
    setMessages((current) => [
      ...current,
      emptyMessage('user', message),
      emptyMessage('assistant'),
    ])

    try {
      await streamChat(message, currentId, {
        meta: ({ conversation_id }) => setCurrentId(conversation_id),
        status: ({ content }) => setStatus(content),
        delta: ({ content }) => updateLastAssistant((last) => ({
          ...last,
          content: last.content + content,
        })),
        error: ({ message: error }) => updateLastAssistant((last) => ({
          ...last,
          content: error,
        })),
      })
      await refreshConversations()
    } catch (error) {
      const detail = error instanceof Error ? error.message : '未知错误'
      updateLastAssistant((last) => ({ ...last, content: `请求失败：${detail}` }))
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
              onClick={() => void openConversation(conversation.id)}
            >
              <span>⌁</span>
              {conversation.title}
            </button>
          ))}
        </nav>
      </aside>

      <main>
        <section className="chat" ref={chatRef} onScroll={handleChatScroll}>
          {!messages.length && (
            <div className="welcome">
              <div className="hero-icon">
                <img src="/galbot-mark.png" alt="" />
              </div>
              <h1>你好，我是小盖</h1>
              <p>关于 G1 开发、部署和控制的问题，都可以问我。</p>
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
                <div className="avatar">{message.role === 'user' ? '你' : 'G1'}</div>
                <div className="bubble">
                  {message.role === 'assistant'
                    ? message.content
                      ? <Markdown content={message.content} />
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
              placeholder="输入 G1 开发问题，Shift + Enter 换行"
              rows={1}
            />
            <button disabled={!input.trim() || loading} aria-label="发送">↑</button>
          </div>
          <small>回答由 AI 生成，请以 G1 官方文档与实际 SDK 版本为准</small>
        </form>
      </main>
    </div>
  )
}
