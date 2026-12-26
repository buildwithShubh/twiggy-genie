import { useEffect, useState } from 'react'
import { Badge, Card, Confirm, day, Empty, ErrorBlock, Modal, money, Pagination, PageHeader, rowClass, StatCard, Table, TableSkeleton, Td, Th, useDebounced, when } from '../../components/admin/kit'
import { useToast } from '../../components/Toast'
import { title } from '../../components/ui'
import { useLoad } from '../../hooks/useLoad'
import { adminApi } from '../../services/api'
import type { CustomerDetail, CustomerRow, Page } from '../../types/admin'

const LIMIT = 25

function Profile({ id, onClose, onChanged }: { id: string; onClose: () => void; onChanged: () => void }) {
  const toast = useToast()
  const { data: c, error, reload } = useLoad(() => adminApi<CustomerDetail>(`/api/admin/customers/${id}`), [id])
  const [ask, setAsk] = useState(false)
  const [busy, setBusy] = useState(false)

  async function toggle() {
    if (!c) return
    setBusy(true)
    try {
      await adminApi(`/api/admin/customers/${id}`, 'PATCH', { is_active: !c.is_active })
      toast('success', c.is_active ? 'Account disabled. Their sessions and MCP tokens no longer work.' : 'Account re-enabled.')
      setAsk(false); reload(); onChanged()
    } catch (e) { toast('error', (e as Error).message) } finally { setBusy(false) }
  }

  return (
    <Modal title={c?.full_name ?? 'Customer'} onClose={onClose} wide>
      {error && <ErrorBlock message={error} />}
      {!c && !error && <TableSkeleton rows={4} />}
      {c && (
        <div className="space-y-5 text-sm">
          <div className="flex flex-wrap items-center gap-3"><Badge tone={c.is_active ? 'active' : 'disabled'}>{c.is_active ? 'Active' : 'Disabled'}</Badge><span className="text-navy-400">{c.email} · joined {day(c.created_at)}</span>
            <button className={`btn-ghost ml-auto ${c.is_active ? '!border-rose-300 !text-rose-700' : ''}`} onClick={() => setAsk(true)}>{c.is_active ? 'Disable account' : 'Enable account'}</button></div>
          <div className="grid gap-3 sm:grid-cols-3">
            <StatCard label="Orders" value={c.order_count} /><StatCard accent label="Total spent" value={money(c.total_spent)} />
            <StatCard label="Average order" value={money(c.order_count ? c.total_spent / c.order_count : 0)} />
          </div>
          <dl className="grid gap-4 sm:grid-cols-2">
            <div><dt className="text-xs uppercase tracking-wider text-navy-400">City</dt><dd>{c.city}</dd></div>
            <div><dt className="text-xs uppercase tracking-wider text-navy-400">Diet · budget</dt><dd>{title(c.diet)} · {c.default_budget ? money(c.default_budget) : 'no limit'}</dd></div>
            <div className="sm:col-span-2"><dt className="text-xs uppercase tracking-wider text-navy-400">Address</dt><dd>{c.address || 'Not set'}</dd></div>
            <div className="sm:col-span-2"><dt className="mb-1 text-xs uppercase tracking-wider text-navy-400">Allergies</dt><dd className="flex flex-wrap gap-1.5">{c.allergens.length ? c.allergens.map(a => <span key={a} className="chip">{title(a)}</span>) : 'None listed'}</dd></div>
          </dl>
          <div><h3 className="mb-2 text-lg font-semibold">Order history</h3>
            {c.orders.length === 0 ? <Empty>No orders yet.</Empty> : (
              <div className="overflow-hidden rounded-xl border border-navy-100"><Table><thead><tr className="bg-navy-50"><Th>Order</Th><Th>Restaurant</Th><Th>Status</Th><Th right>Total</Th><Th>Placed</Th></tr></thead>
                <tbody>{c.orders.map(o => <tr key={o.order_id} className={rowClass}><Td className="font-mono text-xs">{o.order_id}</Td><Td>{o.restaurant_name}</Td><Td><Badge tone={o.status} /></Td><Td right>{money(o.total)}</Td><Td className="whitespace-nowrap text-navy-400">{when(o.created_at)}</Td></tr>)}</tbody></Table></div>
            )}</div>
          {ask && <Confirm danger={c.is_active} title={c.is_active ? 'Disable this account?' : 'Enable this account?'} confirmLabel={c.is_active ? 'Disable account' : 'Enable account'} busy={busy} onClose={() => setAsk(false)} onConfirm={toggle}>
            {c.is_active ? <>{c.full_name} will be signed out immediately, cannot log in, and all their MCP tokens will be revoked.</> : <>{c.full_name} will be able to log in again. Revoked MCP tokens stay revoked.</>}</Confirm>}
        </div>
      )}
    </Modal>
  )
}

export default function Customers() {
  const [q, setQ] = useState('')
  const [offset, setOffset] = useState(0)
  const [open, setOpen] = useState<string | null>(null)
  const dq = useDebounced(q)
  useEffect(() => setOffset(0), [dq])
  const list = useLoad(() => adminApi<Page<CustomerRow>>(`/api/admin/customers?limit=${LIMIT}&offset=${offset}${dq ? `&q=${encodeURIComponent(dq)}` : ''}`), [dq, offset])

  return (
    <>
      <PageHeader title="Customers" subtitle="Accounts, order history and spending." />
      <Card>
        <div className="border-b border-navy-100 p-4"><input className="field max-w-md" type="search" aria-label="Search customers" placeholder="Search by name, email or city" value={q} onChange={e => setQ(e.target.value)} /></div>
        {list.error && <ErrorBlock message={list.error} onRetry={list.reload} />}
        {!list.data && !list.error && <TableSkeleton />}
        {list.data && (list.data.items.length === 0 ? <Empty>{dq ? 'No customers match your search.' : 'No customers yet.'}</Empty> : (
          <Table><thead><tr><Th>Customer</Th><Th>City</Th><Th>Status</Th><Th right>Orders</Th><Th right>Total spent</Th><Th>Joined</Th><Th /></tr></thead>
            <tbody>{list.data.items.map(c => (
              <tr key={c.id} className={`${rowClass} cursor-pointer`} onClick={() => setOpen(c.id)}>
                <Td><span className="font-medium">{c.full_name}</span><span className="block text-xs text-navy-400">{c.email}</span></Td>
                <Td>{c.city}</Td><Td><Badge tone={c.is_active ? 'active' : 'disabled'}>{c.is_active ? 'Active' : 'Disabled'}</Badge></Td>
                <Td right>{c.order_count}</Td><Td right>{money(c.total_spent)}</Td><Td className="whitespace-nowrap text-navy-400">{day(c.created_at)}</Td>
                <Td right><button className="btn-ghost" aria-label={`View ${c.full_name}`} onClick={e => { e.stopPropagation(); setOpen(c.id) }}>View</button></Td>
              </tr>))}</tbody></Table>
        ))}
        {list.data && <Pagination total={list.data.total} offset={offset} limit={LIMIT} onChange={setOffset} />}
      </Card>
      {open && <Profile id={open} onClose={() => setOpen(null)} onChanged={list.reload} />}
    </>
  )
}
