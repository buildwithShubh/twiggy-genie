import { useState, type FormEvent } from 'react'
import ProfileFields, { type ProfileForm } from '../components/ProfileFields'
import { Notice } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { api, tokenStore } from '../services/api'
import type { Profile as User } from '../types'

export default function Profile() {
  const { user, setUser } = useAuth()
  const [form, setForm] = useState<ProfileForm>(() => { const { id: _i, email: _e, ...rest } = user!; return rest })
  const [message, setMessage] = useState<{ tone: 'error' | 'info'; text: string } | null>(null)

  async function save(event: FormEvent) {
    event.preventDefault()
    try {
      setUser(await api<User>('/api/profile', 'PUT', form))
      setMessage({ tone: 'info', text: 'Saved. These preferences apply to your next search and order.' })
    } catch (e) { setMessage({ tone: 'error', text: (e as Error).message }) }
  }

  async function copyToken() {
    try { await navigator.clipboard.writeText(tokenStore.get() ?? ''); setMessage({ tone: 'info', text: 'Token copied. Treat it like a password.' }) }
    catch { setMessage({ tone: 'error', text: 'The browser blocked clipboard access.' }) }
  }

  return (
    <div className="mx-auto max-w-xl space-y-4">
      <form onSubmit={save} className="card space-y-4 p-6">
        <div><h1 className="text-2xl font-semibold">Profile and preferences</h1><p className="text-sm text-navy-400">{user!.email}</p></div>
        <ProfileFields value={form} onChange={setForm} />
        {message && <Notice tone={message.tone}>{message.text}</Notice>}
        <button className="btn w-full">Save preferences</button>
      </form>
      <div className="card flex flex-wrap items-center justify-between gap-3">
        <div><h2 className="font-semibold">Connect another assistant</h2><p className="text-sm text-navy-400">Use this token as the bearer token for the MCP endpoint.</p></div>
        <button className="btn-ghost" onClick={copyToken}>Copy MCP token</button>
      </div>
    </div>
  )
}
