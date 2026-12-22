import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Bill, Lines, Loading, Notice, title } from '../components/ui'
import { api, stream } from '../services/api'
import type { Cart, Order } from '../types'

const STEPS = ['PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED']

export default function Tracking() {
  const { id } = useParams()
  const [order, setOrder] = useState<Order | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    const abort = new AbortController()
    setOrder(null); setError('')
    stream<Order>(`/api/orders/${id}/events`, setOrder, undefined, abort.signal)
      .catch(e => { if (!abort.signal.aborted) setError(e.message) })
    return () => abort.abort()
  }, [id])

  async function cancel() {
    if (!window.confirm('Cancel this order?')) return
    try { setOrder(await api<Order>(`/api/orders/${id}/cancel`, 'POST')) } catch (e) { setError((e as Error).message) }
  }

  if (!order) return error ? <Notice>{error}</Notice> : <Loading />
  const reached = STEPS.indexOf(order.status)
  return (
    <div className="card mx-auto max-w-lg space-y-4 p-6">
      <div><h1 className="text-2xl font-semibold">{title(order.status)}</h1><p className="text-sm text-navy-400">{order.order_id} · {order.restaurant_name}{order.eta_minutes && ` · estimated ${order.eta_minutes} min`}</p></div>
      {order.status === 'CANCELLED' ? <Notice tone="warn">This order was cancelled.</Notice> : (
        <ol className="space-y-2" aria-label="Order progress">
          {STEPS.map((s, i) => (
            <li key={s} className="flex items-center gap-3 text-sm" aria-current={i === reached ? 'step' : undefined}>
              <span className={`grid size-6 place-items-center rounded-full text-xs ${i <= reached ? 'bg-navy-900 text-white' : 'bg-navy-100 text-navy-400'}`}>{i < reached || order.status === 'DELIVERED' ? '✓' : i + 1}</span>
              <span className={i === reached ? 'font-semibold' : 'text-navy-400'}>{title(s)}</span>
            </li>
          ))}
        </ol>
      )}
      <Lines items={order.items} />
      <Bill cart={{ ...order, items: order.items, eta_minutes: null } as unknown as Cart} />
      <p className="text-sm text-navy-400">Delivering to {order.delivery_address}</p>
      <Notice>{error}</Notice>
      <div className="flex justify-between"><Link className="btn-ghost" to="/orders">All orders</Link>{order.cancellable && <button className="btn-ghost text-rose-700" onClick={cancel}>Cancel order</button>}</div>
    </div>
  )
}
