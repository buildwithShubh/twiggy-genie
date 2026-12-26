import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import { adminApi, adminTokenStore } from '../services/api'
import type { AdminUser } from '../types/admin'

interface Admin {
  admin: AdminUser | null
  loading: boolean
  signIn: (email: string, password: string) => Promise<void>
  signOut: () => Promise<void>
}
const Context = createContext<Admin | null>(null)

/** The administrator session. Separate from the customer session: own token, own storage key, own logout event. */
export function AdminProvider({ children }: { children: ReactNode }) {
  const [admin, setAdmin] = useState<AdminUser | null>(null)
  const [loading, setLoading] = useState(Boolean(adminTokenStore.get()))

  useEffect(() => {
    const expired = () => { adminTokenStore.set(null); setAdmin(null) }
    window.addEventListener('twiggy:admin-logout', expired)
    if (adminTokenStore.get()) adminApi<AdminUser>('/api/admin/me').then(setAdmin).catch(() => adminTokenStore.set(null)).finally(() => setLoading(false))
    return () => window.removeEventListener('twiggy:admin-logout', expired)
  }, [])

  const signIn = useCallback(async (email: string, password: string) => {
    const result = await adminApi<{ token: string; admin: AdminUser }>('/api/admin/login', 'POST', { email, password })
    adminTokenStore.set(result.token)
    setAdmin(result.admin)
  }, [])

  const signOut = useCallback(async () => {
    await adminApi('/api/admin/logout', 'POST').catch(() => {})
    adminTokenStore.set(null)
    setAdmin(null)
  }, [])

  return <Context.Provider value={{ admin, loading, signIn, signOut }}>{children}</Context.Provider>
}

export const useAdmin = () => useContext(Context)!
