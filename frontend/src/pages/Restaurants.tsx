import { useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import CitySelect from '../components/CitySelect'
import { DishArt, Loading, Notice, rupees } from '../components/ui'
import { useCity } from '../context/CityContext'
import { useLoad } from '../hooks/useLoad'
import { api } from '../services/api'
import type { Restaurant } from '../types'

const CUISINES = ['South Indian', 'North Indian', 'Chinese', 'Biryani', 'Street Food', 'Desserts', 'Healthy', 'Seafood']

function suggestion(hour: number) {
  if (hour < 11) return { label: 'Breakfast ideas: dosa', q: 'dosa' }
  if (hour < 16) return { label: 'Lunch ideas: biryani', q: 'biryani' }
  if (hour < 19) return { label: 'Evening snack: chaat', q: 'puri' }
  return { label: 'Something sweet after dinner', q: 'gulab' }
}

export default function Restaurants() {
  const { city } = useCity()
  const [params, setParams] = useSearchParams()
  const [form, setForm] = useState(() => Object.fromEntries(params))
  const query = params.toString()
  const { data, error, reload } = useLoad(() => api<{ total_matches: number; restaurants: Restaurant[]; note: string | null }>(`/api/restaurants?limit=60&${query}`), [query, city])
  const idea = suggestion(new Date().getHours())

  const apply = (values: Record<string, string>) => setParams(Object.fromEntries(Object.entries(values).filter(([, v]) => v)))
  const submit = (e: FormEvent) => { e.preventDefault(); apply(form) }
  const bind = (name: string) => ({ name, value: form[name] ?? '', onChange: (e: { target: { value: string } }) => setForm({ ...form, [name]: e.target.value }) })

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <h1 className="text-2xl font-semibold">Restaurants</h1>
        <button className="chip cursor-pointer px-3 py-1" onClick={() => { setForm({ q: idea.q }); apply({ q: idea.q }) }}>{idea.label}</button>
      </div>
      <form onSubmit={submit} className="card grid gap-2 sm:grid-cols-3 lg:grid-cols-6">
        <input className="field sm:col-span-2 lg:col-span-2" placeholder="Search dishes, e.g. masala dosa" aria-label="Search dishes" {...bind('q')} />
        <CitySelect />
        <select className="field" aria-label="Cuisine" {...bind('cuisine')}><option value="">All cuisines</option>{[...new Set([...CUISINES, ...(form.cuisine ? [form.cuisine] : [])])].map(c => <option key={c}>{c}</option>)}</select>
        <select className="field" aria-label="Dish type" {...bind('veg_type')}><option value="">Veg and non-veg</option><option value="veg">Veg dishes</option><option value="egg">Egg dishes</option><option value="nonveg">Non-veg dishes</option></select>
        <input className="field" type="number" min={1} placeholder="Max price ₹" aria-label="Maximum price" {...bind('max_price')} />
        <select className="field" aria-label="Minimum rating" {...bind('min_rating')}><option value="">Any rating</option><option value="3.5">3.5+</option><option value="4">4.0+</option><option value="4.5">4.5+</option></select>
        <select className="field" aria-label="Delivery time" {...bind('max_eta_minutes')}><option value="">Any delivery time</option><option value="30">Within 30 min</option><option value="45">Within 45 min</option></select>
        <button className="btn">Search</button>
      </form>
      {error && <Notice>{error} <button className="font-semibold underline" onClick={reload}>Retry</button></Notice>}
      <Notice tone="info">{data?.note}</Notice>
      {!data && !error && <Loading />}
      {data && <p className="text-sm text-navy-400">{data.total_matches} open restaurants with dishes that suit your diet and allergies</p>}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {data?.restaurants.map(r => (
          <Link key={r.restaurant_id} to={`/restaurants/${r.restaurant_id}`} className="card card-hover animate-rise">
            <div className="flex gap-3">
              <DishArt name={r.top_dishes[0]?.name ?? r.cuisine} />
              <div className="min-w-0">
                <h2 className="truncate font-semibold">{r.name}</h2>
                <p className="text-sm text-navy-400">{r.cuisine} · {r.city}</p>
                <p className="mt-1 flex flex-wrap gap-1"><span className="chip">★ {r.rating}</span>{r.min_eta_minutes && <span className="chip">{r.min_eta_minutes}+ min</span>}</p>
              </div>
            </div>
            {r.top_dishes[0] && <p className="mt-2 truncate text-sm">{r.top_dishes[0].name} · {rupees(r.top_dishes[0].price)}</p>}
          </Link>
        ))}
      </div>
      {data && data.restaurants.length === 0 && <div className="card text-center"><p className="font-display text-xl font-semibold">No matches in {city}</p><p className="text-sm text-navy-400">Try removing a filter, or pick another city from the menu.</p><button className="btn-ghost mt-3" onClick={() => { setForm({}); apply({}) }}>Clear filters</button></div>}
    </div>
  )
}
