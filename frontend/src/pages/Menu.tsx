import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { AddButton, DishArt, Loading, Notice, rupees, VegMark } from '../components/ui'
import { useLoad } from '../hooks/useLoad'
import { api } from '../services/api'
import type { Dish, Restaurant } from '../types'

export default function Menu() {
  const { id } = useParams()
  const { data, error, reload } = useLoad(() => api<{ restaurant: Restaurant; dishes: Dish[] }>(`/api/restaurants/${id}/menu`), [id])
  const [safeOnly, setSafeOnly] = useState(true)
  if (error) return <Notice>{error} <button className="font-semibold underline" onClick={reload}>Retry</button></Notice>
  if (!data) return <Loading />
  const { restaurant: r } = data
  const dishes = data.dishes.filter(d => !safeOnly || d.safe_for_you)
  return (
    <div className="space-y-4">
      <div className="rounded-xl bg-navy-900 p-6 text-white">
        <h1 className="text-3xl font-semibold">{r.name}</h1>
        <p className="text-navy-200">{r.cuisine} · {r.city} · ★ {r.rating} · {r.open_hours}</p>
        <p className="mt-2 text-sm text-navy-200">{r.description}</p>
      </div>
      {!r.is_open && <Notice tone="warn">This restaurant is closed and is not accepting orders.</Notice>}
      <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={safeOnly} onChange={e => setSafeOnly(e.target.checked)} />Only show dishes safe for my diet and allergies ({data.dishes.filter(d => d.safe_for_you).length} of {data.dishes.length})</label>
      <div className="grid gap-3 md:grid-cols-2">
        {dishes.map(d => (
          <article key={d.dish_id} className="card card-hover flex gap-3">
            <DishArt name={d.name} src={d.image_url} />
            <div className="min-w-0 flex-1">
              <h2 className="flex items-center gap-2 font-semibold"><VegMark type={d.veg_type} />{d.name}</h2>
              <p className="text-sm">{rupees(d.price)} · ★ {d.rating}{d.eta_minutes && ` · ~${d.eta_minutes} min`}</p>
              <p className="mt-1 flex flex-wrap gap-1">
                <span className="chip">Spice {d.spice_level}/5</span>
                {d.jain_friendly && <span className="chip">Jain</span>}
                {d.allergens === null ? <span className="chip bg-amber-100">Allergens unknown</span> : d.allergens.map(a => <span key={a} className="chip">{a.replace('_', ' ')}</span>)}
              </p>
              {!d.safe_for_you && <p className="mt-1 text-xs text-rose-700">{d.unsafe_reasons.join('. ')}</p>}
            </div>
            <AddButton dishId={d.dish_id} disabled={!d.safe_for_you || !d.is_available || !r.is_open} />
          </article>
        ))}
      </div>
      {dishes.length === 0 && <Notice tone="info">Nothing on this menu is safe for your preferences.</Notice>}
    </div>
  )
}
