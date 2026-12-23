import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import { api } from '../services/api'
import type { City, Profile } from '../types'
import { useAuth } from './AuthContext'

const KEY = 'twiggy.city'
const stored = () => { try { return localStorage.getItem(KEY) } catch { return null } }

interface Ctx {
  cities: City[]
  status: 'loading' | 'ready' | 'error'
  city: string          // the city the app is currently showing
  setCity: (city: string) => Promise<void>   // saves to the profile when signed in
  reload: () => void
}
const Context = createContext<Ctx | null>(null)

/** Cities come from GET /api/cities (the database). Nothing about them is hardcoded in the UI. */
export function CityProvider({ children }: { children: ReactNode }) {
  const { user, setUser } = useAuth()
  const [cities, setCities] = useState<City[]>([])
  const [status, setStatus] = useState<Ctx['status']>('loading')
  const [guest, setGuest] = useState<string | null>(stored)
  const [version, setVersion] = useState(0)

  useEffect(() => {
    let live = true
    setStatus('loading')
    api<City[]>('/api/cities').then(c => { if (live) { setCities(c); setStatus('ready') } }).catch(() => live && setStatus('error'))
    return () => { live = false }
  }, [version])

  const city = user?.city ?? (guest && cities.some(c => c.city === guest) ? guest : cities[0]?.city ?? '')

  const setCity = useCallback(async (next: string) => {
    if (user) {
      const { id: _i, email: _e, ...fields } = user
      setUser(await api<Profile>('/api/profile', 'PUT', { ...fields, city: next }))  // server resets stale coordinates
    } else {
      setGuest(next)
      try { localStorage.setItem(KEY, next) } catch { /* storage blocked */ }
    }
  }, [user, setUser])

  return <Context.Provider value={{ cities, status, city, setCity, reload: () => setVersion(v => v + 1) }}>{children}</Context.Provider>
}

export const useCity = () => useContext(Context)!
