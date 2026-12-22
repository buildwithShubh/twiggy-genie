import { Link, NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

/** Brand lockup. "full" includes the tagline and suits large placements; the compact form suits the header. */
export function Logo({ light = false, full = false, className = '' }: { light?: boolean; full?: boolean; className?: string }) {
  if (full)
    return <img src={`/brand/logo-${light ? 'dark' : 'light'}.svg`} alt="Twiggy Genie: food, ordered by conversation" className={`h-14 w-auto ${className}`} />
  return (
    <Link to="/" aria-label="Twiggy Genie home" className={`flex items-center gap-2.5 font-display text-xl font-semibold ${light ? 'text-white' : 'text-navy-900'} ${className}`}>
      <img src={`/brand/mark-${light ? 'dark' : 'light'}.svg`} alt="" className="size-9" />
      <span>Twiggy <span className="text-saffron">Genie</span></span>
    </Link>
  )
}

export default function Layout() {
  const { user, signOut } = useAuth()
  const link = ({ isActive }: { isActive: boolean }) =>
    `whitespace-nowrap px-3 py-1.5 text-sm font-medium tracking-wide ${isActive ? 'border-b border-saffron text-white' : 'text-navy-200 hover:text-white'}`
  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-20 border-b-2 border-saffron bg-navy-900">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3">
          <Logo light />
          {user && (
            <nav className="order-last flex w-full gap-1 overflow-x-auto md:order-none md:w-auto md:flex-1">
              <NavLink to="/chat" className={link}>Ask Genie</NavLink>
              <NavLink to="/restaurants" className={link}>Restaurants</NavLink>
              <NavLink to="/cart" className={link}>Cart</NavLink>
              <NavLink to="/orders" className={link}>Orders</NavLink>
              <NavLink to="/profile" className={link}>Profile</NavLink>
            </nav>
          )}
          <div className="ml-auto flex items-center gap-2">
            {user
              ? <button className="btn-ghost" onClick={signOut}>Log out</button>
              : <><Link className="px-2 text-sm font-medium text-white" to="/login">Log in</Link><Link className="btn-ghost" to="/signup">Sign up</Link></>}
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6"><Outlet /></main>
    </div>
  )
}
