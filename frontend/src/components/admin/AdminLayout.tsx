import { useEffect, useState } from 'react'
import { Navigate, NavLink, Outlet, useLocation } from 'react-router-dom'
import { useAdmin } from '../../context/AdminContext'
import { Loading } from '../ui'

const I = (d: string) => <svg viewBox="0 0 24 24" className="size-5 shrink-0" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d={d} /></svg>
const NAV = [
  { to: '/admin', end: true, label: 'Dashboard', icon: I('M3 12l9-8 9 8M5 10v10h5v-6h4v6h5V10') },
  { to: '/admin/orders', label: 'Orders', icon: I('M6 2l-2 4v14a2 2 0 002 2h12a2 2 0 002-2V6l-2-4zM4 6h16M16 10a4 4 0 01-8 0') },
  { to: '/admin/restaurants', label: 'Restaurants', icon: I('M4 21V9l8-6 8 6v12M9 21v-6h6v6') },
  { to: '/admin/dishes', label: 'Dishes', icon: I('M3 13h18a9 9 0 00-18 0zM2 17h20M12 4V2') },
  { to: '/admin/customers', label: 'Customers', icon: I('M17 21v-2a4 4 0 00-4-4H7a4 4 0 00-4 4v2M10 11a4 4 0 100-8 4 4 0 000 8zM21 21v-2a4 4 0 00-3-3.9M16 3.1a4 4 0 010 7.8') },
  { to: '/admin/mcp', label: 'MCP Management', icon: I('M15 7h3a5 5 0 010 10h-3M9 17H6A5 5 0 016 7h3M8 12h8') },
  { to: '/admin/analytics', label: 'Analytics', icon: I('M3 3v18h18M7 15l4-4 3 3 5-6') },
  { to: '/admin/settings', label: 'Settings', icon: I('M12 15a3 3 0 100-6 3 3 0 000 6zM19.4 15a1.7 1.7 0 00.3 1.8l.1.1a2 2 0 11-2.8 2.8l-.1-.1a1.7 1.7 0 00-1.8-.3 1.7 1.7 0 00-1 1.5V21a2 2 0 11-4 0v-.1a1.7 1.7 0 00-1.1-1.5 1.7 1.7 0 00-1.8.3l-.1.1a2 2 0 11-2.8-2.8l.1-.1a1.7 1.7 0 00.3-1.8 1.7 1.7 0 00-1.5-1H3a2 2 0 110-4h.1a1.7 1.7 0 001.5-1.1 1.7 1.7 0 00-.3-1.8l-.1-.1a2 2 0 112.8-2.8l.1.1a1.7 1.7 0 001.8.3H9a1.7 1.7 0 001-1.5V3a2 2 0 114 0v.1a1.7 1.7 0 001 1.5 1.7 1.7 0 001.8-.3l.1-.1a2 2 0 112.8 2.8l-.1.1a1.7 1.7 0 00-.3 1.8V9a1.7 1.7 0 001.5 1H21a2 2 0 110 4h-.1a1.7 1.7 0 00-1.5 1z') },
]

export default function AdminLayout() {
  const { admin, loading, signOut } = useAdmin()
  const [open, setOpen] = useState(false)
  const location = useLocation()
  useEffect(() => setOpen(false), [location.pathname])
  if (loading) return <div className="p-8"><Loading /></div>
  if (!admin) return <Navigate to="/admin/login" replace state={{ from: location.pathname }} />

  const link = ({ isActive }: { isActive: boolean }) =>
    `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${isActive ? 'bg-white/10 text-white shadow-[inset_3px_0_0_#b8945a]' : 'text-navy-200 hover:bg-white/5 hover:text-white'}`

  const sidebar = (
    <div className="flex h-full flex-col bg-navy-900 text-white">
      <div className="flex items-center gap-2.5 border-b border-white/10 px-5 py-5">
        <img src="/brand/mark-dark.svg" alt="" className="size-9" />
        <div className="leading-tight"><p className="font-display text-lg font-semibold">Twiggy <span className="text-saffron">Genie</span></p><p className="text-[11px] uppercase tracking-[0.2em] text-navy-400">Admin console</p></div>
      </div>
      <nav aria-label="Admin" className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
        {NAV.map(n => <NavLink key={n.to} to={n.to} end={n.end} className={link}>{n.icon}{n.label}</NavLink>)}
      </nav>
      <div className="border-t border-white/10 p-4">
        <p className="truncate text-sm font-medium">{admin.full_name}</p>
        <p className="mb-3 truncate text-xs text-navy-400">{admin.email}</p>
        <button className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium text-navy-200 transition hover:bg-white/5 hover:text-white" onClick={signOut}>
          {I('M9 21H5a2 2 0 01-2-2V5a2 2 0 012-2h4M16 17l5-5-5-5M21 12H9')}Logout
        </button>
      </div>
    </div>
  )

  return (
    <div className="min-h-screen bg-navy-50 lg:grid lg:grid-cols-[256px_1fr]">
      <a href="#admin-main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded-md focus:bg-white focus:px-3 focus:py-2">Skip to content</a>
      <aside className="sticky top-0 hidden h-screen lg:block">{sidebar}</aside>
      <header className="sticky top-0 z-30 flex items-center gap-3 border-b-2 border-saffron bg-navy-900 px-4 py-3 text-white lg:hidden">
        <button aria-label="Open menu" aria-expanded={open} className="rounded p-1 hover:bg-white/10" onClick={() => setOpen(true)}>{I('M4 6h16M4 12h16M4 18h16')}</button>
        <span className="font-display text-lg font-semibold">Twiggy <span className="text-saffron">Genie</span> <span className="text-xs font-sans uppercase tracking-widest text-navy-400">Admin</span></span>
      </header>
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Admin menu">
          <div className="absolute inset-0 bg-navy-900/60" onClick={() => setOpen(false)} />
          <div className="absolute inset-y-0 left-0 w-72 max-w-[85vw] shadow-2xl">{sidebar}</div>
        </div>
      )}
      <main id="admin-main" className="min-w-0 px-4 py-6 sm:px-6 lg:px-8 lg:py-8 2xl:px-12"><Outlet /></main>
    </div>
  )
}
