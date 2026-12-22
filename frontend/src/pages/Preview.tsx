import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Bill, Lines, Loading, Notice, rupees } from '../components/ui'
import { api } from '../services/api'
import type { Order, Preview as PreviewData } from '../types'

export default function Preview() {
  const navigate = useNavigate()
  const [preview, setPreview] = useState<PreviewData | null>(null)
  const [error, setError] = useState('')
  const [accepted, setAccepted] = useState(false)
  const [busy, setBusy] = useState(false)
  const [left, setLeft] = useState(0)
  const started = useRef(false)

  const load = () => {
    setError(''); setPreview(null); setAccepted(false)
    api<PreviewData>('/api/orders/preview', 'POST').then(setPreview).catch(e => setError(e.message))
  }
  useEffect(() => { if (!started.current) { started.current = true; load() } }, [])
  useEffect(() => {
    if (!preview) return
    const tick = () => setLeft(Math.max(0, Math.floor((Date.parse(preview.expires_at) - Date.now()) / 1000)))
    tick()
    const timer = setInterval(tick, 1000)
    return () => clearInterval(timer)
  }, [preview])

  if (error && !preview) return <div className="mx-auto max-w-md space-y-3"><Notice>{error}</Notice><Link className="btn" to="/cart">Back to cart</Link></div>
  if (!preview) return <Loading />
  const needsConsent = preview.over_budget || preview.high_value

  async function place() {
    setBusy(true); setError('')
    try {
      const order = await api<Order>('/api/orders', 'POST', { confirmation_id: preview!.confirmation_id, accept_over_budget: preview!.over_budget, accept_high_value: preview!.high_value })
      navigate(`/orders/${order.order_id}`, { replace: true })
    } catch (e) { setError((e as Error).message); setBusy(false) }
  }

  return (
    <div className="card mx-auto max-w-lg space-y-4 p-6">
      <h1 className="text-2xl font-semibold">Confirm your order</h1>
      <p className="text-sm text-navy-400">{preview.restaurant_name} → {preview.delivery_address}</p>
      <Lines items={preview.items} />
      <Bill cart={preview} />
      {preview.warnings.map(w => <Notice key={w} tone="info">{w}</Notice>)}
      {needsConsent && (
        <label className="flex gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm">
          <input type="checkbox" checked={accepted} onChange={e => setAccepted(e.target.checked)} />
          <span>I accept this total of {rupees(preview.total)}{preview.over_budget && `, over my ${rupees(preview.budget_limit!)} budget`}{preview.high_value && ', above ₹2,000'}.</span>
        </label>
      )}
      <Notice>{error}</Notice>
      {left > 0
        ? <button className="btn w-full" disabled={busy || (needsConsent && !accepted)} onClick={place}>Place order · {rupees(preview.total)}</button>
        : <button className="btn w-full" onClick={load}>Preview expired. Refresh it</button>}
      <p className="text-center text-xs text-navy-400">{left > 0 && `This preview is valid for ${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}`} · <Link to="/cart" className="underline">Edit cart</Link></p>
    </div>
  )
}
