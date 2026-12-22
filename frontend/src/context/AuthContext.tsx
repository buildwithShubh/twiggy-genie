import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import { api, tokenStore } from '../services/api'
import type { Profile } from '../types'

interface Auth {
  user: Profile | null
  loading: boolean
  signIn: (path: 'login' | 'register', body: unknown) => Promise<void>
  signOut: () => Promise<void>
  setUser: (user: Profile) => void
}

const Context = createContext<Auth | null>(null)
const forget = () => { tokenStore.set(null); try { sessionStorage.clear() } catch { /* ignore */ } }

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Profile | null>(null)
  const [loading, setLoading] = useState(Boolean(tokenStore.get()))

  useEffect(() => {
    const expired = () => { forget(); setUser(null) }
    window.addEventListener('twiggy:logout', expired)
    if (tokenStore.get()) api<Profile>('/api/profile').then(setUser).catch(() => {}).finally(() => setLoading(false))
    return () => window.removeEventListener('twiggy:logout', expired)
  }, [])

  const signIn = useCallback(async (path: 'login' | 'register', body: unknown) => {
    const result = await api<{ token: string; user: Profile }>(`/api/auth/${path}`, 'POST', body)
    tokenStore.set(result.token)
    setUser(result.user)
  }, [])

  const signOut = useCallback(async () => {
    await api('/api/auth/logout', 'POST').catch(() => {})
    forget()
    setUser(null)
  }, [])

  return <Context.Provider value={{ user, loading, signIn, signOut, setUser }}>{children}</Context.Provider>
}

export const useAuth = () => useContext(Context)!
