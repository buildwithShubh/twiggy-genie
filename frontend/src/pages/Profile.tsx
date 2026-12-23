import { useState, type FormEvent } from 'react'
import ProfileFields, { type ProfileForm } from '../components/ProfileFields'
import { useToast } from '../components/Toast'
import { Loading, Notice } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { useLoad } from '../hooks/useLoad'
import { api } from '../services/api'
import type { McpInfo, McpTokenInfo, Profile as User } from '../types'

type Created = McpTokenInfo & { token: string }

/** Copy text; falls back to a hidden textarea where the async clipboard API is unavailable (plain http). */
async function copyText(text: string): Promise<boolean> {
  try { await navigator.clipboard.writeText(text); return true } catch { /* try the fallback */ }
  try {
    const box = document.createElement('textarea')
    box.value = text; box.setAttribute('readonly', ''); box.style.position = 'fixed'; box.style.opacity = '0'
    document.body.appendChild(box); box.select()
    const ok = document.execCommand('copy')
    box.remove()
    return ok
  } catch { return false }
}

const when = (iso: string | null) => iso ? new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }) : 'never'

function McpSection() {
  const toast = useToast()
  const info = useLoad(() => api<McpInfo>('/api/mcp-tokens/info'), [])
  const list = useLoad(() => api<McpTokenInfo[]>('/api/mcp-tokens'), [])
  const [label, setLabel] = useState('Claude Desktop')
  const [days, setDays] = useState(30)
  const [fresh, setFresh] = useState<Created | null>(null)   // the only place a token is ever held, in memory, until dismissed
  const [copyFailed, setCopyFailed] = useState(false)
  const [busy, setBusy] = useState(false)

  async function create(e: FormEvent) {
    e.preventDefault(); setBusy(true)
    try {
      setFresh(await api<Created>('/api/mcp-tokens', 'POST', { label, expires_in_days: days })); setCopyFailed(false)
      list.reload()
    } catch (err) { toast('error', (err as Error).message) } finally { setBusy(false) }
  }
  async function copy(text: string, what: string) {
    const ok = await copyText(text)
    setCopyFailed(!ok)
    toast(ok ? 'success' : 'error', ok ? `${what} copied. Treat it like a password.` : 'Copy was blocked by the browser. Select the text and copy it manually.')
  }
  async function revoke(t: McpTokenInfo) {
    if (!window.confirm(`Revoke “${t.label}”? Anything using it stops working immediately.`)) return
    try { await api(`/api/mcp-tokens/${t.id}`, 'DELETE'); if (fresh?.id === t.id) setFresh(null); list.reload(); toast('success', `“${t.label}” revoked`) }
    catch (err) { toast('error', (err as Error).message) }
  }

  const url = info.data?.mcp_url ?? ''
  const config = fresh ? JSON.stringify({ mcpServers: { 'twiggy-genie': { command: 'npx', args: ['-y', 'mcp-remote', url, '--header', `Authorization: Bearer ${fresh.token}`] } } }, null, 2) : ''

  return (
    <section className="card space-y-4 p-6" aria-labelledby="mcp-title">
      <div>
        <h2 id="mcp-title" className="text-xl font-semibold">Connect your own AI assistant (MCP)</h2>
        <p className="mt-1 text-sm text-navy-600">An MCP token lets an assistant such as Claude Desktop or Cursor use Twiggy Genie <b>as you</b>: search restaurants, manage your cart and place orders. It carries your identity, so your allergies, budget and the confirm-before-ordering rule always apply, and it can only reach your own data. A token works for the MCP address only, never for the website API, and you can revoke it at any time.</p>
      </div>
      {info.error && <Notice>{info.error} <button className="font-semibold underline" onClick={info.reload}>Retry</button></Notice>}
      {info.data && (
        <dl className="grid gap-2 text-sm sm:grid-cols-[auto_1fr]">
          <dt className="font-medium">MCP address</dt>
          <dd className="flex flex-wrap items-center gap-2"><code className="break-all rounded bg-navy-100 px-2 py-1">{url}</code><button className="btn-ghost" onClick={() => copy(url, 'Address')}>Copy address</button></dd>
          <dt className="font-medium">Tools</dt>
          <dd className="flex flex-wrap gap-1">{info.data.tools.map(t => <span key={t} className="chip font-mono">{t}</span>)}</dd>
        </dl>
      )}

      <form onSubmit={create} className="flex flex-wrap items-end gap-3 border-t border-navy-100 pt-4">
        <label className="text-sm font-medium">Name<input className="field" required maxLength={60} value={label} onChange={e => setLabel(e.target.value)} /></label>
        <label className="text-sm font-medium">Expires after
          <select className="field" value={days} onChange={e => setDays(Number(e.target.value))}>
            {[7, 30, 90, 365].filter(d => d <= (info.data?.max_days ?? 365)).map(d => <option key={d} value={d}>{d} days</option>)}
          </select>
        </label>
        <button className="btn" disabled={busy}>{busy ? 'Creating…' : 'Create MCP token'}</button>
      </form>

      {fresh && (
        <div className="space-y-3 rounded-xl border border-saffron bg-navy-50 p-4" role="region" aria-label="New token">
          <p className="text-sm font-semibold">Copy your token now. For your security it is shown only once and cannot be retrieved later.</p>
          <div className="flex flex-wrap items-center gap-2">
            <input readOnly aria-label="New MCP token" className="field min-w-0 flex-1 font-mono text-xs" value={fresh.token} onFocus={e => e.currentTarget.select()} />
            <button className="btn" onClick={() => copy(fresh.token, 'Token')}>Copy token</button>
          </div>
          {copyFailed && <Notice tone="warn">Automatic copy did not work. Click the field above, press Ctrl+A then Ctrl+C.</Notice>}
          <details className="text-sm">
            <summary className="cursor-pointer font-medium">Claude Desktop configuration</summary>
            <p className="my-2 text-navy-600">Add this to <code>claude_desktop_config.json</code> (needs Node.js), then restart Claude Desktop.</p>
            <pre className="overflow-x-auto rounded bg-navy-900 p-3 text-xs text-white">{config}</pre>
            <button className="btn-ghost mt-2" onClick={() => copy(config, 'Configuration')}>Copy configuration</button>
          </details>
          <button className="text-sm underline" onClick={() => setFresh(null)}>I have saved it, hide token</button>
        </div>
      )}

      <div className="border-t border-navy-100 pt-4">
        <h3 className="mb-2 text-lg font-semibold">Your tokens</h3>
        {list.error && <Notice>{list.error}</Notice>}
        {!list.data && !list.error && <Loading cards={1} ratio="h-8" />}
        {list.data?.length === 0 && <p className="text-sm text-navy-400">No tokens yet.</p>}
        <ul className="space-y-2">
          {list.data?.map(t => (
            <li key={t.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 rounded-lg border border-navy-100 px-3 py-2 text-sm">
              <span className="font-semibold">{t.label}</span>
              <span className={`chip ${t.status === 'active' ? 'border-emerald-300 bg-emerald-50' : 'border-rose-200 bg-rose-50'}`}>{t.status}</span>
              <span className="text-navy-400">{t.status === 'revoked' ? 'revoked' : `expires ${when(t.expires_at)}`} · last used {when(t.last_used_at)}</span>
              {t.status === 'active' && <button className="btn-ghost ml-auto" onClick={() => revoke(t)}>Revoke</button>}
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}

export default function Profile() {
  const { user, setUser } = useAuth()
  const toast = useToast()
  const [form, setForm] = useState<ProfileForm>(() => { const { id: _i, email: _e, ...rest } = user!; return rest })
  const [message, setMessage] = useState<{ tone: 'error' | 'info'; text: string } | null>(null)

  async function save(event: FormEvent) {
    event.preventDefault()
    try {
      setUser(await api<User>('/api/profile', 'PUT', form))
      setMessage(null); toast('success', 'Preferences saved. They apply to your next search and order.')
    } catch (e) { setMessage({ tone: 'error', text: (e as Error).message }) }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <form onSubmit={save} className="card space-y-4 p-6">
        <div><h1 className="text-2xl font-semibold">Profile and preferences</h1><p className="text-sm text-navy-400">{user!.email}</p></div>
        <ProfileFields value={form} onChange={setForm} />
        {message && <Notice tone={message.tone}>{message.text}</Notice>}
        <button className="btn w-full">Save preferences</button>
      </form>
      <McpSection />
    </div>
  )
}
