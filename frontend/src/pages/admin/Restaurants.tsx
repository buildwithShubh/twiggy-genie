import { useEffect, useState, type FormEvent } from 'react'
import { Badge, Card, Confirm, Empty, ErrorBlock, Modal, Pagination, PageHeader, rowClass, Table, TableSkeleton, Td, Th, useDebounced } from '../../components/admin/kit'
import { useToast } from '../../components/Toast'
import { Notice } from '../../components/ui'
import { useAuthedCities } from './useCities'
import { useLoad } from '../../hooks/useLoad'
import { adminApi } from '../../services/api'
import type { AdminRestaurant, Page } from '../../types/admin'

const LIMIT = 25
type Form = { name: string; city: string; cuisine: string; description: string; lat: string; lng: string; rating: string; open_hours: string; is_open: boolean; price_band: string }
const blank: Form = { name: '', city: '', cuisine: '', description: '', lat: '', lng: '', rating: '4', open_hours: '10:00-23:00', is_open: true, price_band: '2' }
const toForm = (r: AdminRestaurant): Form => ({ ...r, lat: String(r.lat), lng: String(r.lng), rating: String(r.rating), price_band: String(r.price_band) })

function RestaurantForm({ edit, onClose, onSaved }: { edit: AdminRestaurant | null; onClose: () => void; onSaved: () => void }) {
  const toast = useToast()
  const cities = useAuthedCities()
  const [f, setF] = useState<Form>(edit ? toForm(edit) : blank)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k: keyof Form, v: string | boolean) => setF(x => ({ ...x, [k]: v }))

  async function submit(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError('')
    const body = { name: f.name, city: f.city, cuisine: f.cuisine, description: f.description, lat: Number(f.lat), lng: Number(f.lng), rating: Number(f.rating), open_hours: f.open_hours, is_open: f.is_open, price_band: Number(f.price_band) }
    try {
      await (edit ? adminApi(`/api/admin/restaurants/${edit.id}`, 'PATCH', body) : adminApi('/api/admin/restaurants', 'POST', body))
      toast('success', edit ? 'Restaurant updated' : 'Restaurant added'); onSaved(); onClose()
    } catch (err) { setError((err as Error).message) } finally { setBusy(false) }
  }
  return (
    <Modal title={edit ? `Edit ${edit.name}` : 'Add restaurant'} onClose={onClose} wide>
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <label className="text-sm font-medium sm:col-span-2">Name<input className="field mt-1" required maxLength={120} value={f.name} onChange={e => set('name', e.target.value)} /></label>
        <label className="text-sm font-medium">City<input className="field mt-1" required list="admin-cities" maxLength={60} value={f.city} onChange={e => set('city', e.target.value)} /><datalist id="admin-cities">{cities.map(c => <option key={c} value={c} />)}</datalist></label>
        <label className="text-sm font-medium">Cuisine (category)<input className="field mt-1" required maxLength={60} value={f.cuisine} onChange={e => set('cuisine', e.target.value)} /></label>
        <label className="text-sm font-medium sm:col-span-2">Description<textarea className="field mt-1 min-h-20" maxLength={2000} value={f.description} onChange={e => set('description', e.target.value)} /></label>
        <label className="text-sm font-medium">Latitude<input className="field mt-1" type="number" step="any" required min={-90} max={90} value={f.lat} onChange={e => set('lat', e.target.value)} /></label>
        <label className="text-sm font-medium">Longitude<input className="field mt-1" type="number" step="any" required min={-180} max={180} value={f.lng} onChange={e => set('lng', e.target.value)} /></label>
        <label className="text-sm font-medium">Opening hours<input className="field mt-1" required pattern="([01]\d|2[0-3]):[0-5]\d-([01]\d|2[0-3]):[0-5]\d" placeholder="10:00-23:00" value={f.open_hours} onChange={e => set('open_hours', e.target.value)} /></label>
        <label className="text-sm font-medium">Rating (0–5)<input className="field mt-1" type="number" step="0.1" min={0} max={5} required value={f.rating} onChange={e => set('rating', e.target.value)} /></label>
        <label className="text-sm font-medium">Price band<select className="field mt-1" value={f.price_band} onChange={e => set('price_band', e.target.value)}>{[1, 2, 3, 4].map(n => <option key={n} value={n}>{'₹'.repeat(n)}</option>)}</select></label>
        <label className="flex items-center gap-2 self-end pb-2 text-sm font-medium"><input type="checkbox" className="size-4 accent-navy-900" checked={f.is_open} onChange={e => set('is_open', e.target.checked)} />Open for orders</label>
        {error && <div className="sm:col-span-2"><Notice>{error}</Notice></div>}
        <div className="flex justify-end gap-2 sm:col-span-2"><button type="button" className="btn-ghost" onClick={onClose}>Cancel</button><button className="btn" disabled={busy}>{busy ? 'Saving…' : edit ? 'Save changes' : 'Add restaurant'}</button></div>
      </form>
    </Modal>
  )
}

export default function Restaurants() {
  const toast = useToast()
  const [q, setQ] = useState('')
  const [offset, setOffset] = useState(0)
  const [form, setForm] = useState<AdminRestaurant | 'new' | null>(null)
  const [del, setDel] = useState<AdminRestaurant | null>(null)
  const [busy, setBusy] = useState(false)
  const dq = useDebounced(q)
  useEffect(() => setOffset(0), [dq])
  const list = useLoad(() => adminApi<Page<AdminRestaurant>>(`/api/admin/restaurants?limit=${LIMIT}&offset=${offset}${dq ? `&q=${encodeURIComponent(dq)}` : ''}`), [dq, offset])

  async function toggle(r: AdminRestaurant) {
    try { await adminApi(`/api/admin/restaurants/${r.id}`, 'PATCH', { is_open: !r.is_open }); toast('success', `${r.name} is now ${r.is_open ? 'closed' : 'open'}`); list.reload() }
    catch (e) { toast('error', (e as Error).message) }
  }
  async function remove() {
    if (!del) return
    setBusy(true)
    try { await adminApi(`/api/admin/restaurants/${del.id}`, 'DELETE'); toast('success', `${del.name} deleted`); setDel(null); list.reload() }
    catch (e) { toast('error', (e as Error).message); setDel(null) } finally { setBusy(false) }
  }

  return (
    <>
      <PageHeader title="Restaurants" subtitle="Add, edit and control availability." actions={<button className="btn" onClick={() => setForm('new')}>+ Add restaurant</button>} />
      <Card>
        <div className="border-b border-navy-100 p-4"><input className="field max-w-md" type="search" aria-label="Search restaurants" placeholder="Search name, cuisine or ID" value={q} onChange={e => setQ(e.target.value)} /></div>
        {list.error && <ErrorBlock message={list.error} onRetry={list.reload} />}
        {!list.data && !list.error && <TableSkeleton />}
        {list.data && (list.data.items.length === 0 ? <Empty>No restaurants found.</Empty> : (
          <Table><thead><tr><Th>Restaurant</Th><Th>City</Th><Th>Cuisine</Th><Th>Hours</Th><Th right>Rating</Th><Th right>Dishes</Th><Th>Status</Th><Th /></tr></thead>
            <tbody>{list.data.items.map(r => (
              <tr key={r.id} className={rowClass}>
                <Td><span className="font-medium">{r.name}</span><span className="block font-mono text-xs text-navy-400">{r.id}</span></Td>
                <Td>{r.city}</Td><Td>{r.cuisine}</Td><Td className="whitespace-nowrap">{r.open_hours}</Td><Td right>{r.rating.toFixed(1)}</Td><Td right>{r.dish_count}</Td>
                <Td><button onClick={() => toggle(r)} aria-label={`${r.name}: ${r.is_open ? 'open, click to close' : 'closed, click to open'}`}><Badge tone={r.is_open ? 'open' : 'closed'}>{r.is_open ? 'Open' : 'Closed'}</Badge></button></Td>
                <Td right><span className="inline-flex gap-2"><button className="btn-ghost" onClick={() => setForm(r)}>Edit</button><button className="btn-ghost !text-rose-700" onClick={() => setDel(r)}>Delete</button></span></Td>
              </tr>))}</tbody></Table>
        ))}
        {list.data && <Pagination total={list.data.total} offset={offset} limit={LIMIT} onChange={setOffset} />}
      </Card>
      {form && <RestaurantForm edit={form === 'new' ? null : form} onClose={() => setForm(null)} onSaved={list.reload} />}
      {del && <Confirm danger title="Delete restaurant?" confirmLabel="Delete" busy={busy} onClose={() => setDel(null)} onConfirm={remove}>
        <b>{del.name}</b> and its {del.dish_count} dishes will be permanently removed. Restaurants that already have orders cannot be deleted; close them instead.</Confirm>}
    </>
  )
}
