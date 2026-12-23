import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { Logo } from '../components/Layout'
import ProfileFields, { emptyProfile } from '../components/ProfileFields'
import { Notice } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { useCity } from '../context/CityContext'

export default function Auth({ mode }: { mode: 'login' | 'register' }) {
  const { user, signIn } = useAuth()
  const { city } = useCity()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [profile, setProfile] = useState(emptyProfile)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const form = { ...profile, city: profile.city || city }
  if (user) return <Navigate to={(location.state as { from?: string })?.from ?? '/chat'} replace />

  async function submit(event: FormEvent) {
    event.preventDefault(); setError('')
    if (mode === 'register' && !form.city) return setError('Choose a city. If the list is empty, cities could not be loaded; reload the page.')
    setBusy(true)
    try { await signIn(mode, mode === 'login' ? { email, password } : { email, password, ...form }) }
    catch (e) { setError((e as Error).message); setBusy(false) }
  }

  return (
    <form onSubmit={submit} className="card mx-auto max-w-xl space-y-4 p-6">
      <Logo full className="mx-auto" />
      <h1 className="text-center text-2xl font-semibold">{mode === 'login' ? 'Welcome back' : 'Create your account'}</h1>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="text-sm font-medium">Email<input className="field" type="email" required autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} /></label>
        <label className="text-sm font-medium">Password<input className="field" type="password" required minLength={mode === 'register' ? 8 : 1} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} value={password} onChange={e => setPassword(e.target.value)} /></label>
      </div>
      {mode === 'register' && <ProfileFields value={form} onChange={setProfile} />}
      <Notice>{error}</Notice>
      <button className="btn w-full" disabled={busy}>{mode === 'login' ? 'Log in' : 'Sign up'}</button>
      <p className="text-center text-sm text-navy-400">
        {mode === 'login' ? <>New here? <Link className="font-semibold text-navy-900" to="/signup">Sign up</Link></> : <>Have an account? <Link className="font-semibold text-navy-900" to="/login">Log in</Link></>}
      </p>
    </form>
  )
}
