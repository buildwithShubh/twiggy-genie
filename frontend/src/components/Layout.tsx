import { Link, NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import CitySelect from './CitySelect'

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

// Optional links, configured at build time (VITE_SOCIAL_*). Nothing is shown for a network that is not configured.
const env = import.meta.env
const SOCIAL = [['Instagram', env.VITE_SOCIAL_INSTAGRAM], ['X', env.VITE_SOCIAL_X], ['LinkedIn', env.VITE_SOCIAL_LINKEDIN], ['GitHub', env.VITE_SOCIAL_GITHUB]]
  .filter((s): s is [string, string] => Boolean(s[1]))

function Footer() {
  const { user } = useAuth()
  const col = 'space-y-2 text-sm text-navy-200'
  const a = 'hover:text-white focus-visible:text-white'
  return (
    <footer className="mt-12 border-t-2 border-saffron bg-navy-900 text-white">
      <div className="mx-auto grid max-w-[1760px] gap-8 px-4 py-10 sm:px-6 lg:px-10 2xl:px-14 sm:grid-cols-2 lg:grid-cols-4">
        <div className="space-y-3">
          <Logo light />
          <p className="text-sm text-navy-200">Order food by talking to an assistant. Your allergies and budget are enforced by the server, every time.</p>
          {SOCIAL.length > 0 && (
            <ul className="flex flex-wrap gap-3 text-sm">{SOCIAL.map(([n, href]) => <li key={n}><a className={`underline ${a}`} href={href} target="_blank" rel="noopener noreferrer">{n}</a></li>)}</ul>
          )}
        </div>
        <nav aria-label="Company"><h2 className="mb-3 text-base font-semibold text-saffron">Company</h2>
          <ul className={col}><li><Link className={a} to="/about">About Twiggy Genie</Link></li><li><Link className={a} to="/contact">Contact</Link></li><li><Link className={a} to="/help">Help and FAQ</Link></li></ul></nav>
        <nav aria-label="Explore"><h2 className="mb-3 text-base font-semibold text-saffron">Explore</h2>
          <ul className={col}>
            <li><Link className={a} to={user ? '/restaurants' : '/signup'}>Restaurants</Link></li>
            <li><Link className={a} to={user ? '/chat' : '/signup'}>Ask Genie</Link></li>
            <li><Link className={a} to={user ? '/profile' : '/login'}>{user ? 'Profile' : 'Log in'}</Link></li>
          </ul></nav>
        <div><h2 className="mb-3 text-base font-semibold text-saffron">Need a hand?</h2>
          <p className="text-sm text-navy-200">Ask Genie, or read the <Link className="underline hover:text-white" to="/help">help page</Link> for allergies, budgets and ordering by chat.</p></div>
      </div>
      <p className="border-t border-navy-600 py-4 text-center text-xs text-navy-400">© {new Date().getFullYear()} Twiggy Genie. A demonstration project; no real orders are delivered.</p>
    </footer>
  )
}

export default function Layout() {
  const { user, signOut } = useAuth()
  const link = ({ isActive }: { isActive: boolean }) =>
    `whitespace-nowrap px-3 py-1.5 text-sm font-medium tracking-wide ${isActive ? 'border-b border-saffron text-white' : 'text-navy-200 hover:text-white'}`
  return (
    <div className="flex min-h-screen flex-col">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded-md focus:bg-white focus:px-3 focus:py-2">Skip to content</a>
      <header className="sticky top-0 z-20 border-b-2 border-saffron bg-navy-900">
        <div className="mx-auto flex max-w-[1760px] flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3 sm:px-6 lg:px-10 2xl:px-14 sm:px-6 lg:px-10 2xl:px-14">
          <Logo light />
          {user && (
            <nav aria-label="Main" className="order-last flex w-full gap-1 overflow-x-auto md:order-none md:w-auto md:flex-1">
              <NavLink to="/chat" className={link}>Ask Genie</NavLink>
              <NavLink to="/restaurants" className={link}>Restaurants</NavLink>
              <NavLink to="/cart" className={link}>Cart</NavLink>
              <NavLink to="/orders" className={link}>Orders</NavLink>
              <NavLink to="/profile" className={link}>Profile</NavLink>
            </nav>
          )}
          <div className="ml-auto flex items-center gap-2">
            <span className="hidden text-xs text-navy-200 sm:inline" aria-hidden>Deliver to</span>
            <CitySelect compact />
            {user
              ? <button className="btn-ghost" onClick={signOut}>Log out</button>
              : <><Link className="px-2 text-sm font-medium text-white" to="/login">Log in</Link><Link className="btn-ghost" to="/signup">Sign up</Link></>}
          </div>
        </div>
      </header>
      <main id="main" className="mx-auto w-full max-w-[1760px] flex-1 px-4 py-6 sm:px-6 lg:px-10 lg:py-8 2xl:px-14"><Outlet /></main>
      <Footer />
    </div>
  )
}
