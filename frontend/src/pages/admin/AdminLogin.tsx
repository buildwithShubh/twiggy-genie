import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { Notice } from '../../components/ui'
import { useAdmin } from '../../context/AdminContext'

export default function AdminLogin() {
  const { admin, loading, signIn } = useAdmin()
  const navigate = useNavigate()
  const from = (useLocation().state as { from?: string } | null)?.from
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  if (!loading && admin) return <Navigate to="/admin" replace />

  async function submit(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError('')
    try { await signIn(email, password); navigate(from?.startsWith('/admin') ? from : '/admin', { replace: true }) }
    catch (err) { setError((err as Error).message) } finally { setBusy(false) }
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <div className="relative hidden flex-col justify-between bg-navy-900 p-12 text-white lg:flex">
        <div className="flex items-center gap-3"><img src="/brand/mark-dark.svg" alt="" className="size-10" /><span className="font-display text-2xl font-semibold">Twiggy <span className="text-saffron">Genie</span></span></div>
        <div className="max-w-lg space-y-4">
          <p className="eyebrow">Admin console</p>
          <h2 className="font-display text-5xl font-semibold leading-tight">Run the kitchen of the whole platform.</h2>
          <p className="text-navy-200">Orders, restaurants, customers, analytics and MCP access, all from live data.</p>
        </div>
        <p className="text-xs text-navy-400">Authorised administrators only. Sign-ins are rate limited and tokens expire automatically.</p>
        <span aria-hidden className="absolute inset-y-0 right-0 w-1 bg-saffron" />
      </div>
      <div className="grid place-items-center bg-navy-50 p-6">
        <form onSubmit={submit} className="card w-full max-w-md space-y-5 p-8" aria-labelledby="admin-login-title">
          <div><p className="eyebrow">Restricted</p><h1 id="admin-login-title" className="mt-1 text-3xl font-semibold">Administrator sign in</h1>
            <p className="mt-1 text-sm text-navy-400">Customers should use the <Link className="underline" to="/login">customer login</Link>.</p></div>
          <label className="block text-sm font-medium">Email<input className="field mt-1" type="email" required autoComplete="username" autoFocus value={email} onChange={e => setEmail(e.target.value)} /></label>
          <label className="block text-sm font-medium">Password<input className="field mt-1" type="password" required autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} /></label>
          {error && <Notice>{error}</Notice>}
          <button className="btn w-full" disabled={busy}>{busy ? 'Signing in…' : 'Sign in to admin'}</button>
        </form>
      </div>
    </div>
  )
}
