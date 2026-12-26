const BASE = import.meta.env.VITE_API_URL ?? ''

/** Customer and administrator sessions are kept apart: separate storage keys, separate logout events. */
function store(key: string) {
  return {
    get: (): string | null => { try { return localStorage.getItem(key) } catch { return null } },
    set: (value: string | null) => {
      try { value ? localStorage.setItem(key, value) : localStorage.removeItem(key) } catch { /* storage blocked */ }
    },
  }
}
export const tokenStore = store('twiggy.token')
export const adminTokenStore = store('twiggy.admin_token')

export class ApiError extends Error {
  constructor(public code: string, message: string, public status: number) { super(message) }
}

function client(tokens: ReturnType<typeof store>, logoutEvent: string) {
  async function request(path: string, init: RequestInit = {}): Promise<Response> {
    const token = tokens.get()
    let response: Response
    try {
      response = await fetch(BASE + path, {
        ...init,
        headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      })
    } catch (error) {
      if ((error as Error).name === 'AbortError') throw error
      throw new ApiError('OFFLINE', 'Cannot reach the server. Check your connection and try again.', 0)
    }
    if (!response.ok) {
      const body = await response.json().catch(() => null)
      const message = body?.error?.message ?? body?.detail?.[0]?.msg ?? 'Something went wrong.'
      if (response.status === 401 && token) window.dispatchEvent(new Event(logoutEvent))
      throw new ApiError(body?.error?.code ?? 'ERROR', message, response.status)
    }
    return response
  }

  async function call<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
    const response = await request(path, { method, body: body === undefined ? undefined : JSON.stringify(body) })
    return (response.status === 204 ? undefined : await response.json()) as T
  }
  return { request, call }
}

const customer = client(tokenStore, 'twiggy:logout')
const admin = client(adminTokenStore, 'twiggy:admin-logout')
const request = customer.request

export const api = customer.call
/** Administrator API client. Uses only the admin token, never the customer one. */
export const adminApi = admin.call

/** Read a Server-Sent Events response that needs an Authorization header. */
export async function stream<T>(path: string, onEvent: (event: T) => void, body?: unknown, signal?: AbortSignal) {
  const response = await request(path, { method: body ? 'POST' : 'GET', body: body ? JSON.stringify(body) : undefined, signal })
  const reader = response.body!.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  for (;;) {
    const { done, value } = await reader.read()
    if (done) return
    buffer += decoder.decode(value, { stream: true })
    const parts = buffer.split('\n\n')
    buffer = parts.pop() ?? ''
    for (const part of parts) if (part.startsWith('data: ')) onEvent(JSON.parse(part.slice(6)) as T)
  }
}
