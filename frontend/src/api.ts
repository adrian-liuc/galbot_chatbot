export type Message = {
  id?: number
  role: 'user' | 'assistant'
  content: string
  feedback?: 1 | -1
}

export type Conversation = {
  id: string
  title: string
  product: string
  created_at: string
  updated_at: string
}

export type Product = {
  id: string
  label: string
  docs_base_url: string
  image_base_url: string | null
  manual_base_urls: Record<string, string>
}

export type AuthResult = {
  token: string
  username: string
}

type StreamEvents = {
  meta: { conversation_id: string }
  status: { content: string }
  delta: { content: string }
  done: { message_id?: number }
  error: { message: string }
}

type StreamHandlers = {
  [Event in keyof StreamEvents]?: (data: StreamEvents[Event]) => void
}

// ── Token storage ─────────────────────────────────────────────────────────────

export const getToken = () => localStorage.getItem('token')
export const setToken = (token: string) => localStorage.setItem('token', token)
export const clearToken = () => localStorage.removeItem('token')

function authHeaders(): Record<string, string> {
  const token = getToken()
  return token ? { Authorization: `Bearer ${token}` } : {}
}

function onUnauthorized() {
  clearToken()
  window.dispatchEvent(new CustomEvent('auth-required'))
}

// ── Fetch helpers ─────────────────────────────────────────────────────────────

async function json<T>(url: string): Promise<T> {
  const response = await fetch(url, { headers: authHeaders() })
  if (response.status === 401) {
    onUnauthorized()
    throw new Error('未登录')
  }
  if (!response.ok) throw new Error('请求失败')
  return response.json() as Promise<T>
}

async function post<T>(url: string, body: unknown): Promise<T> {
  const response = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...authHeaders() },
    body: JSON.stringify(body),
  })
  if (response.status === 401) {
    onUnauthorized()
    throw new Error('未登录')
  }
  if (!response.ok) {
    const data = await response.json().catch(() => null)
    throw new Error(data?.detail || '请求失败')
  }
  return response.json() as Promise<T>
}

// ── Auth API ──────────────────────────────────────────────────────────────────

export const login = (username: string, password: string) =>
  post<AuthResult>('/api/auth/login', { username, password })

export const register = (username: string, password: string) =>
  post<AuthResult>('/api/auth/register', { username, password })

export const getMe = () => json<{ username: string }>('/api/auth/me')

// ── App API ───────────────────────────────────────────────────────────────────

export const getConversations = () => json<Conversation[]>('/api/conversations')

export const getProducts = () => json<Product[]>('/api/products')

export const getMessages = (id: string) =>
  json<Message[]>(`/api/conversations/${encodeURIComponent(id)}/messages`)

export const submitFeedback = (messageId: number, vote: 'up' | 'down' | 'clear') =>
  post<{ ok: boolean }>(`/api/messages/${messageId}/feedback`, { vote })

export async function streamChat(
  message: string,
  conversationId: string | null,
  product: string,
  handlers: StreamHandlers,
) {
  const response = await fetch('/api/chat/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...authHeaders() },
    body: JSON.stringify({ message, conversation_id: conversationId, product }),
  })

  if (response.status === 401) {
    onUnauthorized()
    throw new Error('未登录')
  }

  if (!response.ok || !response.body) {
    const body = await response.json().catch(() => null)
    throw new Error(body?.detail || '请求失败')
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { value, done } = await reader.read()
    if (done) break

    buffer += decoder.decode(value, { stream: true })
    const blocks = buffer.split('\n\n')
    buffer = blocks.pop() || ''

    for (const block of blocks) {
      const event = block.match(/^event: (.+)$/m)?.[1] as keyof StreamEvents | undefined
      const data = block.match(/^data: (.+)$/m)?.[1]
      if (!event || !data) continue

      const handler = handlers[event]
      if (handler) handler(JSON.parse(data))
    }
  }
}
