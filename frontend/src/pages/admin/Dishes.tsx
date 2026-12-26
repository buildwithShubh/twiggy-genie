import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { Badge, Card, Confirm, Empty, ErrorBlock, Modal, money, Pagination, PageHeader, rowClass, Table, TableSkeleton, Td, Th, useDebounced } from '../../components/admin/kit'
import { useToast } from '../../components/Toast'
import { DishArt, Notice, title, VegMark } from '../../components/ui'
import { ALLERGENS } from '../../components/ProfileFields'
import { useLoad } from '../../hooks/useLoad'
import { adminApi } from '../../services/api'
import { DISH_IMAGES } from '../../services/dishImages'
import type { AdminDish, AdminRestaurant, Page } from '../../types/admin'

const LIMIT = 25
const BUNDLED = [...new Set(Object.values(DISH_IMAGES))].sort()
type Form = { restaurant_id: string; name: string; price: string; veg_type: string; spice_level: string; prep_minutes: string; rating: string; jain_friendly: boolean; is_available: boolean; allergens: string[]; image_url: string }
const blank: Form = { restaurant_id: '', name: '', price: '', veg_type: 'veg', spice_level: '1', prep_minutes: '15', rating: '4', jain_friendly: false, is_available: true, allergens: [], image_url: '' }
const toForm = (d: AdminDish): Form => ({ restaurant_id: d.restaurant_id, name: d.name, price: String(d.price), veg_type: d.veg_type, spice_level: String(d.spice_level), prep_minutes: String(d.prep_minutes), rating: String(d.rating), jain_friendly: d.jain_friendly, is_available: d.is_available, allergens: d.allergens ?? [], image_url: d.image_url ?? '' })

function DishForm({ edit, restaurants, onClose, onSaved }: { edit: AdminDish | null; restaurants: AdminRestaurant[]; onClose: () => void; onSaved: () => void }) {
  const toast = useToast()
  const [f, setF] = useState<Form>(edit ? toForm(edit) : blank)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [picker, setPicker] = useState(false)
  const set = <K extends keyof Form>(k: K, v: Form[K]) => setF(x => ({ ...x, [k]: v }))
  const toggle = (a: string) => set('allergens', f.allergens.includes(a) ? f.allergens.filter(x => x !== a) : [...f.allergens, a])

  async function submit(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError('')
    const body = { name: f.name, price: Number(f.price), veg_type: f.veg_type, spice_level: Number(f.spice_level), prep_minutes: Number(f.prep_minutes), rating: Number(f.rating), jain_friendly: f.jain_friendly, is_available: f.is_available, allergens: f.allergens, image_url: f.image_url.trim() || null }
    try {
      await (edit ? adminApi(`/api/admin/dishes/${edit.id}`, 'PATCH', body) : adminApi('/api/admin/dishes', 'POST', { ...body, restaurant_id: f.restaurant_id }))
      toast('success', edit ? 'Dish updated' : 'Dish added'); onSaved(); onClose()
    } catch (err) { setError((err as Error).message) } finally { setBusy(false) }
  }
  return (
    <Modal title={edit ? `Edit ${edit.name}` : 'Add dish'} onClose={onClose} wide>
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <label className="text-sm font-medium sm:col-span-2">Restaurant
          <select className="field mt-1" required disabled={Boolean(edit)} value={f.restaurant_id} onChange={e => set('restaurant_id', e.target.value)}>
            <option value="">Select a restaurant…</option>{restaurants.map(r => <option key={r.id} value={r.id}>{r.name} · {r.city} ({r.cuisine})</option>)}</select></label>
        <label className="text-sm font-medium sm:col-span-2">Dish name<input className="field mt-1" required maxLength={160} value={f.name} onChange={e => set('name', e.target.value)} /></label>
        <label className="text-sm font-medium">Price (₹)<input className="field mt-1" type="number" required min={1} max={100000} value={f.price} onChange={e => set('price', e.target.value)} /></label>
        <label className="text-sm font-medium">Type<select className="field mt-1" value={f.veg_type} onChange={e => set('veg_type', e.target.value)}><option value="veg">Vegetarian</option><option value="egg">Egg</option><option value="nonveg">Non-veg</option></select></label>
        <label className="text-sm font-medium">Spice level (0–5)<input className="field mt-1" type="number" min={0} max={5} required value={f.spice_level} onChange={e => set('spice_level', e.target.value)} /></label>
        <label className="text-sm font-medium">Prep time (min)<input className="field mt-1" type="number" min={1} max={240} required value={f.prep_minutes} onChange={e => set('prep_minutes', e.target.value)} /></label>
        <label className="text-sm font-medium">Rating (0–5)<input className="field mt-1" type="number" step="0.1" min={0} max={5} required value={f.rating} onChange={e => set('rating', e.target.value)} /></label>
        <div className="flex flex-wrap items-center gap-x-6 gap-y-2 self-end pb-2 text-sm font-medium">
          <label className="flex items-center gap-2"><input type="checkbox" className="size-4 accent-navy-900" checked={f.jain_friendly} onChange={e => set('jain_friendly', e.target.checked)} />Jain friendly</label>
          <label className="flex items-center gap-2"><input type="checkbox" className="size-4 accent-navy-900" checked={f.is_available} onChange={e => set('is_available', e.target.checked)} />Available</label></div>
        <fieldset className="sm:col-span-2"><legend className="text-sm font-medium">Allergens contained</legend>
          <div className="mt-1 flex flex-wrap gap-2">{ALLERGENS.map(a => (
            <label key={a} className={`cursor-pointer rounded-full border px-3 py-1 text-sm ${f.allergens.includes(a) ? 'border-rose-700 bg-rose-700 text-white' : 'border-navy-200 bg-white'}`}>
              <input type="checkbox" className="sr-only" checked={f.allergens.includes(a)} onChange={() => toggle(a)} />{title(a)}</label>))}</div></fieldset>
        <div className="sm:col-span-2"><p className="text-sm font-medium">Image</p>
          <div className="mt-1 flex flex-wrap items-center gap-3">
            <DishArt name={f.name || 'dish'} src={f.image_url || undefined} className="size-20" />
            <div className="min-w-0 flex-1 space-y-2">
              <input className="field" aria-label="Image URL" placeholder="https://… or choose a bundled image (leave empty for the default photo)" value={f.image_url} onChange={e => set('image_url', e.target.value)} />
              <div className="flex gap-2"><button type="button" className="btn-ghost" onClick={() => setPicker(p => !p)}>{picker ? 'Hide' : 'Choose bundled image'}</button>{f.image_url && <button type="button" className="btn-ghost" onClick={() => set('image_url', '')}>Use default</button>}</div>
            </div></div>
          {picker && <div className="mt-3 grid max-h-56 grid-cols-4 gap-2 overflow-y-auto rounded-xl border border-navy-100 p-2 sm:grid-cols-6">
            {BUNDLED.map(file => <button type="button" key={file} onClick={() => { set('image_url', `/dishes/${file}`); setPicker(false) }} title={file}
              className={`overflow-hidden rounded-lg border-2 ${f.image_url === `/dishes/${file}` ? 'border-saffron' : 'border-transparent hover:border-navy-200'}`}><img loading="lazy" alt={file} src={`/dishes/${file}`} className="aspect-square w-full object-cover" /></button>)}</div>}
        </div>
        {error && <div className="sm:col-span-2"><Notice>{error}</Notice></div>}
        <div className="flex justify-end gap-2 sm:col-span-2"><button type="button" className="btn-ghost" onClick={onClose}>Cancel</button><button className="btn" disabled={busy}>{busy ? 'Saving…' : edit ? 'Save changes' : 'Add dish'}</button></div>
      </form>
    </Modal>
  )
}

export default function Dishes() {
  const toast = useToast()
  const [q, setQ] = useState('')
  const [rid, setRid] = useState('')
  const [avail, setAvail] = useState('')
  const [offset, setOffset] = useState(0)
  const [form, setForm] = useState<AdminDish | 'new' | null>(null)
  const [del, setDel] = useState<AdminDish | null>(null)
  const [busy, setBusy] = useState(false)
  const dq = useDebounced(q)
  useEffect(() => setOffset(0), [dq, rid, avail])
  const restaurants = useLoad(() => adminApi<Page<AdminRestaurant>>('/api/admin/restaurants?limit=200'), [])
  const rs = useMemo(() => restaurants.data?.items ?? [], [restaurants.data])
  const qs = new URLSearchParams({ limit: String(LIMIT), offset: String(offset) })
  if (dq) qs.set('q', dq); if (rid) qs.set('restaurant_id', rid); if (avail) qs.set('available', avail)
  const list = useLoad(() => adminApi<Page<AdminDish>>(`/api/admin/dishes?${qs}`), [qs.toString()])

  async function toggle(d: AdminDish) {
    try { await adminApi(`/api/admin/dishes/${d.id}`, 'PATCH', { is_available: !d.is_available }); toast('success', `${d.name} marked ${d.is_available ? 'unavailable' : 'available'}`); list.reload() }
    catch (e) { toast('error', (e as Error).message) }
  }
  async function remove() {
    if (!del) return
    setBusy(true)
    try { await adminApi(`/api/admin/dishes/${del.id}`, 'DELETE'); toast('success', `${del.name} deleted`); setDel(null); list.reload() }
    catch (e) { toast('error', (e as Error).message); setDel(null) } finally { setBusy(false) }
  }

  return (
    <>
      <PageHeader title="Dishes" subtitle="Menu items across all restaurants." actions={<button className="btn" onClick={() => setForm('new')}>+ Add dish</button>} />
      <Card>
        <div className="grid gap-3 border-b border-navy-100 p-4 md:grid-cols-[2fr_2fr_1fr]">
          <input className="field" type="search" aria-label="Search dishes" placeholder="Search dish, restaurant or cuisine" value={q} onChange={e => setQ(e.target.value)} />
          <select className="field" aria-label="Filter by restaurant" value={rid} onChange={e => setRid(e.target.value)}><option value="">All restaurants</option>{rs.map(r => <option key={r.id} value={r.id}>{r.name} · {r.city}</option>)}</select>
          <select className="field" aria-label="Filter by availability" value={avail} onChange={e => setAvail(e.target.value)}><option value="">Any availability</option><option value="true">Available</option><option value="false">Unavailable</option></select>
        </div>
        {list.error && <ErrorBlock message={list.error} onRetry={list.reload} />}
        {!list.data && !list.error && <TableSkeleton />}
        {list.data && (list.data.items.length === 0 ? <Empty>No dishes found.</Empty> : (
          <Table><thead><tr><Th>Dish</Th><Th>Restaurant</Th><Th>Category</Th><Th right>Price</Th><Th>Availability</Th><Th /></tr></thead>
            <tbody>{list.data.items.map(d => (
              <tr key={d.id} className={rowClass}>
                <Td><span className="flex items-center gap-3"><DishArt name={d.name} src={d.image_url} className="size-11" /><span><span className="flex items-center gap-2 font-medium"><VegMark type={d.veg_type} />{d.name}</span><span className="font-mono text-xs text-navy-400">{d.id}</span></span></span></Td>
                <Td>{d.restaurant_name}</Td><Td>{d.category}</Td><Td right>{money(d.price)}</Td>
                <Td><button onClick={() => toggle(d)} aria-label={`${d.name}: ${d.is_available ? 'available, click to disable' : 'unavailable, click to enable'}`}><Badge tone={d.is_available ? 'available' : 'unavailable'}>{d.is_available ? 'Available' : 'Unavailable'}</Badge></button></Td>
                <Td right><span className="inline-flex gap-2"><button className="btn-ghost" onClick={() => setForm(d)}>Edit</button><button className="btn-ghost !text-rose-700" onClick={() => setDel(d)}>Delete</button></span></Td>
              </tr>))}</tbody></Table>
        ))}
        {list.data && <Pagination total={list.data.total} offset={offset} limit={LIMIT} onChange={setOffset} />}
      </Card>
      {form && <DishForm edit={form === 'new' ? null : form} restaurants={rs} onClose={() => setForm(null)} onSaved={list.reload} />}
      {del && <Confirm danger title="Delete dish?" confirmLabel="Delete" busy={busy} onClose={() => setDel(null)} onConfirm={remove}><b>{del.name}</b> will be removed from {del.restaurant_name} and from any carts that contain it. Past orders keep their record.</Confirm>}
    </>
  )
}
