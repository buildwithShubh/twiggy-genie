import { useState, type FormEvent } from 'react'
import { Card, ErrorBlock, PageHeader, TableSkeleton } from '../../components/admin/kit'
import { useToast } from '../../components/Toast'
import { Notice } from '../../components/ui'
import { useAdmin } from '../../context/AdminContext'
import { useLoad } from '../../hooks/useLoad'
import { adminApi } from '../../services/api'
import type { SystemInfo } from '../../types/admin'

export default function Settings() {
  const toast = useToast()
  const { admin, signOut } = useAdmin()
  const { data: s, error, reload } = useLoad(() => adminApi<SystemInfo>('/api/admin/settings'), [])
  const [cur, setCur] = useState('')
  const [next, setNext] = useState('')
  const [again, setAgain] = useState('')
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)

  async function change(e: FormEvent) {
    e.preventDefault(); setMsg('')
    if (next !== again) return setMsg('The new passwords do not match.')
    setBusy(true)
    try { await adminApi('/api/admin/password', 'POST', { current_password: cur, new_password: next }); toast('success', 'Password changed. Please sign in again.'); await signOut() }
    catch (err) { setMsg((err as Error).message) } finally { setBusy(false) }
  }
  const rows: [string, string][] = s ? [
    ['Environment', s.environment], ['Genie planner', s.llm_model ? `${s.planner} · ${s.llm_model}` : s.planner], ['Time zone', s.timezone],
    ['Order status step', `${s.order_step_seconds}s per stage`], ['Delivery fee', `₹${s.delivery_fee}`], ['High-value confirmation above', `₹${s.high_value_threshold}`],
    ['Admin session length', `${s.admin_session_minutes} minutes`], ['Customers · admins', `${s.customers} · ${s.admins}`], ['Version', s.version],
  ] : []
  return (
    <>
      <PageHeader title="Settings" subtitle="System information and your administrator account." />
      <div className="grid gap-6 xl:grid-cols-2">
        <Card title="System (read only)">
          {error && <ErrorBlock message={error} onRetry={reload} />}{!s && !error && <TableSkeleton rows={5} />}
          {s && <dl className="divide-y divide-navy-100 text-sm">{rows.map(([k, v]) => <div key={k} className="flex justify-between gap-4 px-5 py-3"><dt className="text-navy-400">{k}</dt><dd className="text-right font-medium">{v}</dd></div>)}</dl>}
          <p className="border-t border-navy-100 px-5 py-3 text-xs text-navy-400">These values come from server environment variables, so they are changed in deployment settings, not here.</p>
        </Card>
        <Card title="Change password">
          <form onSubmit={change} className="space-y-4 p-5 text-sm">
            <p className="text-navy-600">Signed in as <b>{admin?.email}</b>. Use at least 12 characters.</p>
            <label className="block font-medium">Current password<input className="field mt-1" type="password" autoComplete="current-password" required value={cur} onChange={e => setCur(e.target.value)} /></label>
            <label className="block font-medium">New password<input className="field mt-1" type="password" autoComplete="new-password" required minLength={12} value={next} onChange={e => setNext(e.target.value)} /></label>
            <label className="block font-medium">Repeat new password<input className="field mt-1" type="password" autoComplete="new-password" required minLength={12} value={again} onChange={e => setAgain(e.target.value)} /></label>
            {msg && <Notice>{msg}</Notice>}
            <button className="btn" disabled={busy}>{busy ? 'Changing…' : 'Change password'}</button>
          </form>
        </Card>
      </div>
    </>
  )
}
