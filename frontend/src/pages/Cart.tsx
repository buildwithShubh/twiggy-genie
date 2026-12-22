import { Link } from 'react-router-dom'
import { Bill, DishArt, Loading, Notice, rupees, VegMark } from '../components/ui'
import { useLoad } from '../hooks/useLoad'
import { api } from '../services/api'
import type { Cart as CartData } from '../types'

export default function Cart() {
  const { data: cart, set, error, setError } = useLoad(() => api<CartData>('/api/cart'), [])
  if (!cart) return error ? <Notice>{error}</Notice> : <Loading />

  async function run(call: () => Promise<CartData>) {
    setError('')
    try { set(await call()) } catch (e) { setError((e as Error).message.split(' Ask the user')[0]) }
  }
  const quantity = (id: string, q: number) => run(() => api<CartData>('/api/cart/items', 'POST', { dish_id: id, quantity: q, mode: 'set' }))

  if (cart.items.length === 0)
    return <div className="card mx-auto max-w-md text-center"><h1 className="text-xl font-semibold">Your cart is empty</h1><p className="my-2 text-sm text-navy-400">Ask Genie or browse a menu.</p><Link className="btn" to="/restaurants">Browse restaurants</Link></div>
  return (
    <div className="mx-auto max-w-2xl space-y-3">
      <h1 className="text-2xl font-semibold">Your cart · {cart.restaurant_name}</h1>
      {cart.items.map(i => (
        <div key={i.dish_id} className="card flex items-center gap-3">
          <DishArt name={i.name} className="size-14" />
          <div className="min-w-0 flex-1"><p className="flex items-center gap-2 font-semibold"><VegMark type={i.veg_type} />{i.name}</p><p className="text-sm text-navy-400">{rupees(i.unit_price)} each</p></div>
          <div className="flex items-center gap-1">
            <button className="btn-ghost" aria-label={`One fewer ${i.name}`} onClick={() => quantity(i.dish_id, i.quantity - 1)}>−</button>
            <span className="w-6 text-center">{i.quantity}</span>
            <button className="btn-ghost" aria-label={`One more ${i.name}`} disabled={i.quantity >= 20} onClick={() => quantity(i.dish_id, i.quantity + 1)}>+</button>
          </div>
          <button className="text-sm text-rose-700 underline" onClick={() => quantity(i.dish_id, 0)}>Remove</button>
        </div>
      ))}
      <Notice>{error}</Notice>
      {cart.issues.map(x => <Notice key={x}>{x}</Notice>)}
      {cart.warnings.map(x => <Notice key={x} tone="info">{x}</Notice>)}
      {cart.over_budget && <Notice tone="warn">This is over your {rupees(cart.budget_limit!)} budget.</Notice>}
      <div className="card"><Bill cart={cart} /></div>
      <div className="flex justify-between gap-2">
        <button className="btn-ghost" onClick={() => run(() => api<CartData>('/api/cart', 'DELETE'))}>Empty cart</button>
        {cart.issues.length ? <span className="text-sm text-rose-700">Fix the issues above to continue.</span> : <Link className="btn" to="/preview">Review order</Link>}
      </div>
    </div>
  )
}
