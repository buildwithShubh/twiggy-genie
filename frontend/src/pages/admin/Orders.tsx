import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Badge, Card, Confirm, day, Empty, ErrorBlock, Modal, money, Pagination, PageHeader, rowClass, Table, TableSkeleton, Td, Th, useDebounced, when } from '../../components/admin/kit'
import { useToast } from '../../components/Toast'
import { title } from '../../components/ui'
import { useLoad } from '../../hooks/useLoad'
import { adminApi } from '../../services/api'
import type { AdminOrderDetail, AdminOrderRow, OrderStatus, Page } from '../../types/admin'

const STATUSES: OrderStatus[] = ['PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED']
const LIMIT = 25

function OrderDialog({ id, onClose, onChanged }: { id: string; onClose: () => void; onChanged: () => void }) {
  const toast = useToast()
  const { data: o, error, set } = useLoad(() => adminApi<AdminOrderDetail>(`/api/admin/orders/${id}`), [id])
  const [next, setNext] = useState('')
  const [busy, setBusy] = useState(false)
  const [confirmCancel, setConfirmCancel] = useState(false)

  async function run(fn: () => Promise<AdminOrderDetail>, ok: string) {
    setBusy(true)
    try { set(await fn()); onChanged(); toast('success', ok); setNext(''); setConfirmCancel(false) }
    catch (e) { toast('error', (e as Error).message) } finally { setBusy(false) }
  }

  return (
    <Modal title={`Order ${id}`} onClose={onClose} wide>
      {error && <ErrorBlock message={error} />}
      {!o && !error && <TableSkeleton rows={4} />}
      {o && (
        <div className="space-y-5 text-sm">
          <div className="flex flex-wrap items-center gap-3"><Badge tone={o.status} />{o.manual_status && <span className="chip">status set by admin</span>}<span className="text-navy-400">Placed {when(o.created_at)}</span></div>
          <dl className="grid gap-4 sm:grid-cols-2">
            <div><dt className="text-xs uppercase tracking-wider text-navy-400">Customer</dt><dd className="font-medium">{o.customer_name}</dd><dd className="text-navy-400">{o.customer_email}</dd></div>
            <div><dt className="text-xs uppercase tracking-wider text-navy-400">Restaurant</dt><dd className="font-medium">{o.restaurant_name}</dd><dd className="text-navy-400">{o.restaurant_id}</dd></div>
            <div className="sm:col-span-2"><dt className="text-xs uppercase tracking-wider text-navy-400">Delivery address</dt><dd>{o.delivery_address}</dd></div>
          </dl>
          <div className="overflow-hidden rounded-xl border border-navy-100">
            <Table><thead><tr className="bg-navy-50"><Th>Item</Th><Th right>Qty</Th><Th right>Price</Th><Th right>Total</Th></tr></thead>
              <tbody>{o.items.map(i => <tr key={i.dish_id} className={rowClass}><Td>{i.name}</Td><Td right>{i.quantity}</Td><Td right>{money(i.unit_price)}</Td><Td right>{money(i.line_total)}</Td></tr>)}</tbody></Table>
            <div className="space-y-1 border-t border-navy-100 bg-navy-50 px-4 py-3 text-right">
              <p className="text-navy-400">Subtotal {money(o.subtotal)} · Delivery {money(o.delivery_fee)}</p>
              <p className="font-display text-xl font-semibold">Total {money(o.total)}</p>
            </div>
          </div>
          {o.allowed_statuses.length > 0 || o.cancellable ? (
            <div className="flex flex-wrap items-end gap-3 border-t border-navy-100 pt-4">
              {o.allowed_statuses.length > 0 && <>
                <label className="text-sm font-medium">Move to
                  <select className="field mt-1 min-w-48" value={next} onChange={e => setNext(e.target.value)}>
                    <option value="">Select status…</option>{o.allowed_statuses.map(s => <option key={s} value={s}>{title(s)}</option>)}
                  </select></label>
                <button className="btn" disabled={!next || busy} onClick={() => run(() => adminApi<AdminOrderDetail>(`/api/admin/orders/${id}/status`, 'PATCH', { status: next }), `Order moved to ${title(next)}`)}>Update status</button>
                {o.next_status && <button className="btn-ghost" disabled={busy} onClick={() => run(() => adminApi<AdminOrderDetail>(`/api/admin/orders/${id}/status`, 'PATCH', { status: o.next_status }), `Order moved to ${title(o.next_status!)}`)}>Advance to {title(o.next_status)}</button>}
              </>}
              {o.cancellable && <button className="btn-ghost ml-auto !border-rose-300 !text-rose-700" disabled={busy} onClick={() => setConfirmCancel(true)}>Cancel order</button>}
            </div>
          ) : <p className="border-t border-navy-100 pt-4 text-navy-400">This order is {title(o.status)} and can no longer change.</p>}
          {confirmCancel && <Confirm danger title="Cancel this order?" confirmLabel="Cancel order" busy={busy} onClose={() => setConfirmCancel(false)}
            onConfirm={() => run(() => adminApi<AdminOrderDetail>(`/api/admin/orders/${id}/cancel`, 'POST'), 'Order cancelled')}>
            Order {id} for {o.customer_name} ({money(o.total)}) will be marked cancelled and excluded from revenue. This cannot be undone.</Confirm>}
        </div>
      )}
    </Modal>
  )
}

export default function Orders() {
  const [params, setParams] = useSearchParams()
  const [q, setQ] = useState('')
  const [status, setStatus] = useState('')
  const [customer, setCustomer] = useState('')
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')
  const [offset, setOffset] = useState(0)
  const dq = useDebounced(q), dc = useDebounced(customer)
  const open = params.get('open')
  useEffect(() => setOffset(0), [dq, dc, status, from, to])

  const qs = new URLSearchParams({ limit: String(LIMIT), offset: String(offset) })
  for (const [k, v] of Object.entries({ q: dq, customer: dc, status, date_from: from, date_to: to })) if (v) qs.set(k, v)
  const list = useLoad(() => adminApi<Page<AdminOrderRow>>(`/api/admin/orders?${qs}`), [qs.toString()])
  const filtered = Boolean(dq || dc || status || from || to)

  return (
    <>
      <PageHeader title="Orders" subtitle="Every order across all customers and restaurants." />
      <Card>
        <div className="grid gap-3 border-b border-navy-100 p-4 sm:grid-cols-2 xl:grid-cols-[2fr_1.5fr_1fr_1fr_1fr_auto]">
          <input className="field" type="search" aria-label="Search orders" placeholder="Search order ID, customer or restaurant" value={q} onChange={e => setQ(e.target.value)} />
          <input className="field" type="search" aria-label="Filter by customer" placeholder="Customer name or email" value={customer} onChange={e => setCustomer(e.target.value)} />
          <select className="field" aria-label="Filter by status" value={status} onChange={e => setStatus(e.target.value)}><option value="">All statuses</option>{STATUSES.map(s => <option key={s} value={s}>{title(s)}</option>)}</select>
          <label className="sr-only" htmlFor="from">From date</label><input id="from" className="field" type="date" value={from} max={to || undefined} onChange={e => setFrom(e.target.value)} />
          <label className="sr-only" htmlFor="to">To date</label><input id="to" className="field" type="date" value={to} min={from || undefined} onChange={e => setTo(e.target.value)} />
          <button className="btn-ghost" disabled={!filtered} onClick={() => { setQ(''); setCustomer(''); setStatus(''); setFrom(''); setTo('') }}>Clear</button>
        </div>
        {list.error && <ErrorBlock message={list.error} onRetry={list.reload} />}
        {!list.data && !list.error && <TableSkeleton />}
        {list.data && (list.data.items.length === 0 ? <Empty>{filtered ? 'No orders match these filters.' : 'No orders have been placed yet.'}</Empty> : (
          <Table><thead><tr><Th>Order</Th><Th>Customer</Th><Th>Restaurant</Th><Th>Items</Th><Th>Status</Th><Th right>Total</Th><Th>Placed</Th><Th /></tr></thead>
            <tbody>{list.data.items.map(r => (
              <tr key={r.order_id} className={`${rowClass} cursor-pointer`} onClick={() => setParams({ open: r.order_id })}>
                <Td className="font-mono text-xs font-semibold">{r.order_id}</Td>
                <Td>{r.customer_name}<span className="block text-xs text-navy-400">{r.customer_email}</span></Td>
                <Td>{r.restaurant_name}</Td><Td>{r.item_count}</Td><Td><Badge tone={r.status} /></Td><Td right>{money(r.total)}</Td>
                <Td className="whitespace-nowrap text-navy-400" >{day(r.created_at)}</Td>
                <Td right><button className="btn-ghost" onClick={e => { e.stopPropagation(); setParams({ open: r.order_id }) }} aria-label={`View order ${r.order_id}`}>View</button></Td>
              </tr>))}</tbody></Table>
        ))}
        {list.data && <Pagination total={list.data.total} offset={offset} limit={LIMIT} onChange={setOffset} />}
      </Card>
      {open && <OrderDialog id={open} onClose={() => setParams({})} onChanged={list.reload} />}
    </>
  )
}
