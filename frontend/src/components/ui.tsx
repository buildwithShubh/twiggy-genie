import { useEffect, useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, ApiError } from '../services/api'
import { DISH_IMAGES } from '../services/dishImages'
import { useToast } from './Toast'
import type { Cart, Line } from '../types'

export const rupees = (n: number) => `₹${n.toLocaleString('en-IN')}`
export const title = (s: string) => s.replaceAll('_', ' ').toLowerCase().replace(/^\w/, c => c.toUpperCase())

export function VegMark({ type }: { type: string }) {
  const colour = type === 'veg' ? 'border-emerald-600 bg-emerald-600' : type === 'egg' ? 'border-amber-500 bg-amber-500' : 'border-rose-700 bg-rose-700'
  return (
    <span role="img" aria-label={type === 'nonveg' ? 'Non-vegetarian' : title(type)} title={type}
      className={`inline-grid size-3.5 shrink-0 place-items-center rounded-sm border-2 bg-white ${colour.split(' ')[0]}`}>
      <span className={`size-1.5 rounded-full ${colour.split(' ')[1]}`} />
    </span>
  )
}

const VARIANT = /\s*\((regular|large|special|combo)\)\s*$/i
export const dishKey = (name: string) => {
  let n = name.trim()
  while (VARIANT.test(n)) n = n.replace(VARIANT, '')
  return n.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim()
}
/** Local image for a dish (null when none is mapped). Variants (Regular/Large/...) share the canonical image. */
export const dishImageUrl = (name: string) => { const f = DISH_IMAGES[dishKey(name)]; return f ? `/dishes/${f}` : null }

/** Supplied local food image (public/dishes, mapped by scripts/build_dish_image_map.py); built-in artwork when unmapped or if the file fails to load. */
export function DishArt({ name, className = 'size-20', src }: { name: string; className?: string; src?: string | null }) {
  const url = src || dishImageUrl(name)
  const [failed, setFailed] = useState(false)
  useEffect(() => setFailed(false), [name, src])
  if (!url || failed) return <DishDrawing name={name} className={className} />
  return <img src={url} alt={name} title={`${name} (AI-generated illustration)`} loading="lazy" onError={() => setFailed(true)}
    className={`shrink-0 rounded-xl bg-navy-100 object-cover ${className}`} />
}

function DishDrawing({ name, className }: { name: string; className: string }) {
  const n = name.toLowerCase()
  const [bg, food, accent] =
    /gulab|brownie|chikki|rasmalai|custard/.test(n) ? ['#f7e1d0', '#8a4b25', '#ffd27a'] :
    /salad|sprouts|quinoa|khichdi/.test(n) ? ['#dff0dc', '#4d8b3f', '#ffb224'] :
    /biryani|rice|thali|bowl/.test(n) ? ['#fdebc4', '#e0952b', '#2f7d4a'] :
    /dosa|idli|vada|upma|paratha|bhature|roll/.test(n) ? ['#e8ecf8', '#d99a45', '#f6e7c1'] :
    ['#fbdcd3', '#c4442b', '#ffcf5c']
  const flat = /dosa|paratha|roll|bhature/.test(n)
  return (
    <svg viewBox="0 0 80 80" className={`shrink-0 rounded-xl ${className}`} role="img" aria-label={name}>
      <rect width="80" height="80" fill={bg} />
      <circle cx="40" cy="42" r="28" fill="#fff" />
      <circle cx="40" cy="42" r="22" fill="none" stroke={bg} strokeWidth="2" />
      {flat
        ? <path d="M20 50 Q40 22 62 34 Q48 56 20 50Z" fill={food} />
        : <path d="M22 44 Q26 26 42 28 Q60 28 58 44 Q52 58 40 58 Q26 58 22 44Z" fill={food} />}
      {[[33, 39], [46, 36], [42, 48], [52, 45]].map(([x, y]) => <circle key={x + y} cx={x} cy={y} r="3" fill={accent} />)}
    </svg>
  )
}

export function Notice({ children, tone = 'error' }: { children: ReactNode; tone?: 'error' | 'warn' | 'info' }) {
  if (!children) return null
  const style = { error: 'border-rose-200 bg-rose-50 text-rose-800', warn: 'border-amber-200 bg-amber-50 text-amber-900', info: 'border-navy-200 bg-navy-100 text-navy-800' }[tone]
  return <div role={tone === 'error' ? 'alert' : 'status'} className={`rounded-xl border px-3 py-2 text-sm ${style}`}>{children}</div>
}

export const Skeleton = ({ className = '' }: { className?: string }) => <div aria-hidden className={`skeleton ${className}`} />

/** Placeholder cards shown while a list loads. */
export const Loading = ({ cards = 6, ratio = 'h-24' }: { cards?: number; ratio?: string }) => (
  <div role="status" aria-label="Loading" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
    <span className="sr-only">Loading…</span>
    {Array.from({ length: cards }, (_, i) => (
      <div key={i} className="card space-y-3"><Skeleton className={`${ratio} w-full`} /><Skeleton className="h-4 w-2/3" /><Skeleton className="h-3 w-1/2" /></div>
    ))}
  </div>
)

export function Bill({ cart }: { cart: Cart }) {
  return (
    <div className="space-y-1 text-sm">
      <div className="flex justify-between text-navy-400"><span>Subtotal</span><span>{rupees(cart.subtotal)}</span></div>
      <div className="flex justify-between text-navy-400"><span>Delivery fee</span><span>{rupees(cart.delivery_fee)}</span></div>
      <div className="flex justify-between border-t border-navy-100 pt-1 font-display text-lg font-semibold"><span>Total</span><span>{rupees(cart.total)}</span></div>
      {cart.eta_minutes !== null && cart.items.length > 0 && <p className="text-xs text-navy-400">Arrives in about {cart.eta_minutes} minutes</p>}
    </div>
  )
}

export const Lines = ({ items }: { items: Line[] }) => (
  <ul className="space-y-1 text-sm">
    {items.map(i => (
      <li key={i.dish_id} className="flex items-center gap-2">
        <VegMark type={i.veg_type} /><span className="flex-1">{i.quantity} × {i.name}</span><span>{rupees(i.line_total)}</span>
      </li>
    ))}
  </ul>
)

/** Add button that asks before replacing a cart or exceeding the budget. */
export function AddButton({ dishId, disabled }: { dishId: string; disabled?: boolean }) {
  const [state, setState] = useState<'idle' | 'busy' | 'added'>('idle')
  const [error, setError] = useState('')
  const navigate = useNavigate()
  const toast = useToast()

  async function add(flags: Record<string, boolean> = {}) {
    setState('busy'); setError('')
    try {
      await api<Cart>('/api/cart/items', 'POST', { dish_id: dishId, quantity: 1, ...flags })
      setState('added'); toast('success', 'Added to your cart')
    } catch (e) {
      setState('idle')
      const err = e as ApiError
      if (err.code === 'DIFFERENT_RESTAURANT' && window.confirm('Your cart has items from another restaurant. Start a new cart?'))
        return add({ ...flags, replace_cart: true })
      if (err.code === 'BUDGET_EXCEEDED' && window.confirm(`${err.message.split(' Ask the user')[0]} Add it anyway?`))
        return add({ ...flags, allow_over_budget: true })
      setError(err.message.split(' Retry')[0].split(' Ask the user')[0])
    }
  }

  return (
    <div className="flex flex-col items-end gap-1">
      {state === 'added'
        ? <button className="btn-ghost" onClick={() => navigate('/cart')}>Added · View cart</button>
        : <button className="btn" disabled={disabled || state === 'busy'} onClick={() => add()}>Add</button>}
      {error && <span role="alert" className="max-w-48 text-right text-xs text-rose-700">{error}</span>}
    </div>
  )
}
