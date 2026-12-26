import { useState, type FormEvent } from 'react'
import { Badge, Card, Confirm, copyText, Empty, ErrorBlock, Modal, num, PageHeader, rowClass, StatCard, Table, TableSkeleton, Td, Th, when } from '../../components/admin/kit'
import { useToast } from '../../components/Toast'
import { Notice } from '../../components/ui'
import { useLoad } from '../../hooks/useLoad'
import { adminApi } from '../../services/api'
import type { CustomerRow, McpOverview, McpToken, Page } from '../../types/admin'

type Created = McpToken & { token: string }

function CreateDialog({ info, onClose, onCreated }: { info: McpOverview; onClose: () => void; onCreated: () => void }) {
  const toast = useToast()
  const [q, setQ] = useState('')
  const customers = useLoad(() => adminApi<Page<CustomerRow>>(`/api/admin/customers?limit=50${q ? `&q=${encodeURIComponent(q)}` : ''}`), [q])
  const [user, setUser] = useState('')
  const [label, setLabel] = useState('Claude Desktop')
  const [days, setDays] = useState(info.default_days)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [fresh, setFresh] = useState<Created | null>(null)   // the only place a secret is ever held, in memory, until closed
  const [copyFailed, setCopyFailed] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError('')
    try { setFresh(await adminApi<Created>('/api/admin/mcp/tokens', 'POST', { user_id: user, label, expires_in_days: days })); onCreated() }
    catch (err) { setError((err as Error).message) } finally { setBusy(false) }
  }
  async function copy(text: string, what: string) {
    const ok = await copyText(text); setCopyFailed(!ok)
    toast(ok ? 'success' : 'error', ok ? `${what} copied. Treat it like a password.` : 'Copy was blocked by the browser. Select the text and copy it manually.')
  }
  const config = fresh ? JSON.stringify({ mcpServers: { 'twiggy-genie': { command: 'npx', args: ['-y', 'mcp-remote', info.address, '--header', `Authorization: Bearer ${fresh.token}`] } } }, null, 2) : ''

  if (fresh) return (
    <Modal title="Token created" onClose={onClose} wide>
      <div className="space-y-4 text-sm">
        <Notice tone="warn"><b>Copy this token now.</b> It is shown only once and cannot be retrieved later; only a hash is stored. It acts as <b>{fresh.account_name}</b> ({fresh.account_email}).</Notice>
        <div className="flex flex-wrap items-center gap-2">
          <input readOnly aria-label="New MCP token" className="field min-w-0 flex-1 font-mono text-xs" value={fresh.token} onFocus={e => e.currentTarget.select()} />
          <button className="btn" onClick={() => copy(fresh.token, 'Token')}>Copy token</button>
        </div>
        {copyFailed && <Notice tone="warn">Automatic copy did not work. Click the field, press Ctrl+A then Ctrl+C.</Notice>}
        <details><summary className="cursor-pointer font-medium">Claude Desktop configuration</summary>
          <p className="my-2 text-navy-600">Add this to <code>claude_desktop_config.json</code> (needs Node.js), then restart Claude Desktop.</p>
          <pre className="overflow-x-auto rounded bg-navy-900 p-3 text-xs text-white">{config}</pre>
          <button className="btn-ghost mt-2" onClick={() => copy(config, 'Configuration')}>Copy configuration</button></details>
        <div className="flex justify-end"><button className="btn" onClick={onClose}>I have saved it, close</button></div>
      </div>
    </Modal>
  )

  return (
    <Modal title="Generate MCP token" onClose={onClose}>
      <form onSubmit={submit} className="space-y-4 text-sm">
        <p className="text-navy-600">The token lets an external assistant act <b>as the customer you pick</b>. Their allergies, budget and order confirmation rules still apply.</p>
        <label className="block font-medium">Find customer<input className="field mt-1" type="search" placeholder="Search name or email" value={q} onChange={e => setQ(e.target.value)} /></label>
        <label className="block font-medium">Customer account
          <select className="field mt-1" required value={user} onChange={e => setUser(e.target.value)} size={Math.min(6, (customers.data?.items.length ?? 0) + 1) || 2}>
            <option value="">Select a customer…</option>
            {customers.data?.items.filter(c => c.is_active).map(c => <option key={c.id} value={c.id}>{c.full_name} · {c.email}</option>)}</select>
          {customers.data?.items.length === 0 && <span className="mt-1 block text-xs font-normal text-navy-400">No customers match.</span>}</label>
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="font-medium">Name<input className="field mt-1" required maxLength={60} value={label} onChange={e => setLabel(e.target.value)} /></label>
          <label className="font-medium">Expires after (days)<input className="field mt-1" type="number" required min={1} max={info.max_days} value={days} onChange={e => setDays(Number(e.target.value))} /></label>
        </div>
        {error && <Notice>{error}</Notice>}
        <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={onClose}>Cancel</button><button className="btn" disabled={busy || !user}>{busy ? 'Generating…' : 'Generate token'}</button></div>
      </form>
    </Modal>
  )
}

function ExpiryDialog({ token, max, onClose, onSaved }: { token: McpToken; max: number; onClose: () => void; onSaved: () => void }) {
  const toast = useToast()
  const [days, setDays] = useState(30)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function submit(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError('')
    try { await adminApi(`/api/admin/mcp/tokens/${token.id}`, 'PATCH', { expires_in_days: days }); toast('success', 'Expiry updated'); onSaved(); onClose() }
    catch (err) { setError((err as Error).message) } finally { setBusy(false) }
  }
  return (
    <Modal title={`Expiry for “${token.label}”`} onClose={onClose}>
      <form onSubmit={submit} className="space-y-4 text-sm">
        <p className="text-navy-600">Currently expires {when(token.expires_at)}. Set it to this many days from now (a token can live at most {max} days from creation).</p>
        <label className="block font-medium">Days from now<input className="field mt-1 max-w-40" type="number" required min={1} max={max} value={days} onChange={e => setDays(Number(e.target.value))} /></label>
        {error && <Notice>{error}</Notice>}
        <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={onClose}>Cancel</button><button className="btn" disabled={busy}>{busy ? 'Saving…' : 'Save'}</button></div>
      </form>
    </Modal>
  )
}

export default function Mcp() {
  const toast = useToast()
  const { data: info, error, reload } = useLoad(() => adminApi<McpOverview>('/api/admin/mcp'), [])
  const [creating, setCreating] = useState(false)
  const [revoke, setRevoke] = useState<McpToken | null>(null)
  const [expiry, setExpiry] = useState<McpToken | null>(null)
  const [busy, setBusy] = useState(false)

  async function doRevoke() {
    if (!revoke) return
    setBusy(true)
    try { await adminApi(`/api/admin/mcp/tokens/${revoke.id}`, 'DELETE'); toast('success', `“${revoke.label}” revoked. It stops working immediately.`); setRevoke(null); reload() }
    catch (e) { toast('error', (e as Error).message) } finally { setBusy(false) }
  }

  return (
    <>
      <PageHeader title="MCP Management" subtitle="Access for external AI assistants. Only administrators can issue or revoke tokens."
        actions={<button className="btn" disabled={!info} onClick={() => setCreating(true)}>+ Generate token</button>} />
      {error && <ErrorBlock message={error} onRetry={reload} />}
      {!info && !error && <TableSkeleton rows={6} />}
      {info && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard accent label="Active tokens" value={num(info.tokens_active)} /><StatCard label="Expired / revoked" value={`${num(info.tokens_expired)} / ${num(info.tokens_revoked)}`} />
            <StatCard label="Total tokens issued" value={num(info.tokens_total)} /><StatCard label="Tool calls made" value={num(info.total_calls)} hint="Authenticated MCP sessions" />
          </div>
          <Card title="Server">
            <dl className="grid gap-4 p-5 text-sm md:grid-cols-[auto_1fr] md:gap-x-8">
              <dt className="font-medium">MCP address</dt>
              <dd className="flex flex-wrap items-center gap-2"><code className="break-all rounded bg-navy-100 px-2 py-1">{info.address}</code>
                <button className="btn-ghost" onClick={async () => { const ok = await copyText(info.address); toast(ok ? 'success' : 'error', ok ? 'Address copied' : 'Copy was blocked by the browser') }}>Copy</button>
                {!info.address_is_configured && <span className="text-xs text-navy-400">Derived from this request. Set PUBLIC_BASE_URL for the public address.</span>}</dd>
              <dt className="font-medium">Transport</dt><dd>{info.transport}</dd>
              <dt className="font-medium">Tools</dt><dd className="flex flex-wrap gap-1">{info.tools.map(t => <span key={t} className="chip font-mono">{t}</span>)}</dd>
            </dl>
          </Card>
          <Card title="Tokens">
            {info.tokens.length === 0 ? <Empty>No tokens yet. Generate one for a customer account to connect an assistant.</Empty> : (
              <Table><thead><tr><Th>Name</Th><Th>Account</Th><Th>Status</Th><Th>Created</Th><Th>Expires</Th><Th>Last used</Th><Th right>Calls</Th><Th /></tr></thead>
                <tbody>{info.tokens.map(t => (
                  <tr key={t.id} className={rowClass}>
                    <Td className="font-medium">{t.label}</Td><Td>{t.account_name}<span className="block text-xs text-navy-400">{t.account_email}</span></Td>
                    <Td><Badge tone={t.status} /></Td><Td className="whitespace-nowrap text-navy-400">{when(t.created_at)}</Td>
                    <Td className="whitespace-nowrap text-navy-400">{t.status === 'revoked' ? 'Revoked' : when(t.expires_at)}</Td><Td className="whitespace-nowrap text-navy-400">{when(t.last_used_at)}</Td><Td right>{num(t.use_count)}</Td>
                    <Td right>{t.status !== 'revoked' && <span className="inline-flex gap-2"><button className="btn-ghost" onClick={() => setExpiry(t)}>Expiry</button><button className="btn-ghost !text-rose-700" onClick={() => setRevoke(t)}>Revoke</button></span>}</Td>
                  </tr>))}</tbody></Table>)}
          </Card>
          <p className="text-xs text-navy-400">Token secrets are never shown again after creation and are stored only as a SHA-256 hash. A token works for the MCP address only, never for the website or admin API.</p>
        </div>
      )}
      {creating && info && <CreateDialog info={info} onClose={() => setCreating(false)} onCreated={reload} />}
      {expiry && info && <ExpiryDialog token={expiry} max={info.max_days} onClose={() => setExpiry(null)} onSaved={reload} />}
      {revoke && <Confirm danger title="Revoke this token?" confirmLabel="Revoke token" busy={busy} onClose={() => setRevoke(null)} onConfirm={doRevoke}>
        “{revoke.label}” for {revoke.account_email} stops working immediately. Any assistant using it will lose access. This cannot be undone.</Confirm>}
    </>
  )
}
