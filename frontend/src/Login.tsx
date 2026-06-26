import { FormEvent, useState } from 'react'
import { login, register, setToken } from './api'

type Props = {
  onLogin: (username: string) => void
}

export default function Login({ onLogin }: Props) {
  const [isRegister, setIsRegister] = useState(false)
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    const u = username.trim()
    const p = password.trim()
    if (!u || !p) return
    setLoading(true)
    setError('')
    try {
      const result = isRegister ? await register(u, p) : await login(u, p)
      setToken(result.token)
      onLogin(result.username)
    } catch (err) {
      setError(err instanceof Error ? err.message : '操作失败')
    } finally {
      setLoading(false)
    }
  }

  const switchMode = () => {
    setIsRegister((v) => !v)
    setError('')
  }

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="auth-logo">
          <img src="/galbot-mark.png" alt="Galbot" />
        </div>
        <h1 className="auth-title">小盖开发助手</h1>
        <p className="auth-subtitle">内测版本 · 仅供内部使用</p>

        <form onSubmit={submit}>
          <div className="auth-field">
            <input
              type="text"
              placeholder="用户名"
              value={username}
              autoComplete="username"
              onChange={(e) => setUsername(e.target.value)}
            />
          </div>
          <div className="auth-field">
            <input
              type="password"
              placeholder={isRegister ? '密码（至少 6 位）' : '密码'}
              value={password}
              autoComplete={isRegister ? 'new-password' : 'current-password'}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>
          {error && <div className="auth-error">{error}</div>}
          <button
            type="submit"
            className="auth-submit"
            disabled={loading || !username.trim() || password.trim().length < 6}
          >
            {loading ? '请稍候...' : isRegister ? '注册' : '登录'}
          </button>
        </form>

        <div className="auth-toggle">
          {isRegister ? '已有账号？' : '还没有账号？'}
          <button type="button" onClick={switchMode}>
            {isRegister ? '去登录' : '去注册'}
          </button>
        </div>
      </div>
    </div>
  )
}
