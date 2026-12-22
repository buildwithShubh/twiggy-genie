import { Link } from 'react-router-dom'
import { Loading, Notice, rupees, title } from '../components/ui'
import { useLoad } from '../hooks/useLoad'
import { api } from '../services/api'
import type { Order } from '../types'

export default function Orders() {
  const { data, error } = useLoad(() => api<Order[]>('/api/orders'), [])
  if (error) return <Notice>{error}</Notice>
  if (!data) return <Loading />
  const counts = new Map<string, number>()
  data.filter(o => o.status !== 'CANCELLED').forEach(o => o.items.forEach(i => counts.set(i.name, (counts.get(i.name) ?? 0) + i.quantity)))
  const favourite = [...counts].sort((a, b) => b[1] - a[1])[0]
  return (
    <div className="mx-auto max-w-2xl space-y-3">
      <h1 className="text-2xl font-semibold">Order history</h1>
      {favourite && <Notice tone="info">You order <b>{favourite[0]}</b> most often. <Link className="underline" to={`/restaurants?q=${encodeURIComponent(favourite[0].replace(/ \(.*\)/, ''))}`}>Find it again</Link></Notice>}
      {data.length === 0 && <div className="card text-sm">No orders yet. <Link className="font-semibold underline" to="/chat">Ask Genie for something.</Link></div>}
      {data.map(o => (
        <Link key={o.order_id} to={`/orders/${o.order_id}`} className="card flex items-center gap-3 hover:shadow-md">
          <div className="min-w-0 flex-1"><p className="font-semibold">{o.restaurant_name}</p><p className="truncate text-sm text-navy-400">{o.items.map(i => `${i.quantity} × ${i.name}`).join(', ')}</p><p className="text-xs text-navy-400">{new Date(o.created_at).toLocaleString()}</p></div>
          <div className="text-right"><p className="font-semibold">{rupees(o.total)}</p><span className="chip">{title(o.status)}</span></div>
        </Link>
      ))}
    </div>
  )
}
