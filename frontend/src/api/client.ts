import type { AgentEvent, ConfirmPayload, FileInfo, UserInfo, Voucher } from './types'

const USER_KEY = 'vouchersmith_user'
export const API_BASE = import.meta.env.VITE_API_BASE ?? ''

// ---------- 当前用户（登录不签发 token，只保存用户信息） ----------
export function getStoredUser(): UserInfo | null {
  try {
    const raw = localStorage.getItem(USER_KEY)
    return raw ? (JSON.parse(raw) as UserInfo) : null
  } catch {
    return null
  }
}

export function storeUser(user: UserInfo | null) {
  if (user) localStorage.setItem(USER_KEY, JSON.stringify(user))
  else localStorage.removeItem(USER_KEY)
}

export class ApiError extends Error {
  status: number
  detail: unknown
  constructor(status: number, message: string, detail: unknown) {
    super(message)
    this.status = status
    this.detail = detail
  }
}

function detailToMessage(detail: unknown, fallback: string): string {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return detail.map((d) => (typeof d === 'string' ? d : (d?.msg ?? JSON.stringify(d)))).join('；')
  if (detail && typeof detail === 'object') {
    const d = detail as Record<string, unknown>
    if (typeof d.message === 'string') return d.message
    if (typeof d.msg === 'string') return d.msg
    if (Array.isArray(d.errors)) return (d.errors as string[]).join('；')
  }
  return fallback
}

export async function api<T>(path: string, init: RequestInit & { noAuth?: boolean } = {}): Promise<T> {
  const { noAuth, ...rest } = init
  const headers = new Headers(rest.headers ?? {})
  if (!noAuth) {
    const user = getStoredUser()
    if (user) headers.set('X-User-Id', String(user.id))
  }
  if (rest.body && !(rest.body instanceof FormData)) headers.set('Content-Type', 'application/json')
  const res = await fetch(`${API_BASE}${path}`, { ...rest, headers })
  if (res.status === 204) return undefined as T
  const text = await res.text()
  let data: unknown = null
  try {
    data = text ? JSON.parse(text) : null
  } catch {
    data = text
  }
  if (!res.ok) {
    throw new ApiError(res.status, detailToMessage(data, `请求失败 (${res.status})`), data)
  }
  return data as T
}

export async function login(username: string, password: string): Promise<UserInfo> {
  return api<UserInfo>('/api/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
    noAuth: true,
  })
}

export async function uploadFile(file: File, sessionId?: number): Promise<FileInfo> {
  const form = new FormData()
  form.append('file', file)
  if (sessionId) form.append('session_id', String(sessionId))
  return api<FileInfo>('/api/files', { method: 'POST', body: form })
}

// ---------- SSE ----------
export async function streamChat(
  path: string,
  body: unknown,
  onEvent: (event: AgentEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const user = getStoredUser()
  const headers: Record<string, string> = { 'Content-Type': 'application/json', Accept: 'text/event-stream' }
  if (user) headers['X-User-Id'] = String(user.id)
  const res = await fetch(`${API_BASE}${path}`, { method: 'POST', headers, body: JSON.stringify(body), signal })
  if (!res.ok || !res.body) {
    const text = await res.text().catch(() => '')
    let detail: unknown = text
    try {
      detail = JSON.parse(text)
    } catch {
      /* ignore */
    }
    throw new ApiError(res.status, detailToMessage(detail, `请求失败 (${res.status})`), detail)
  }
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    let idx: number
    while ((idx = buffer.indexOf('\n\n')) !== -1) {
      const block = buffer.slice(0, idx)
      buffer = buffer.slice(idx + 2)
      for (const line of block.split('\n')) {
        if (line.startsWith('data:')) {
          const payload = line.slice(5).trim()
          if (!payload) continue
          try {
            onEvent(JSON.parse(payload) as AgentEvent)
          } catch {
            /* ignore malformed */
          }
        }
      }
    }
  }
}

export type { AgentEvent, ConfirmPayload, FileInfo, Voucher }
