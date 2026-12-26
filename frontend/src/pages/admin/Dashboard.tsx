import { Link } from 'react-router-dom'
import { BarChart, LineChart, RankBars } from '../../components/admin/charts'
import { Badge, Card, Empty, ErrorBlock, money, num, PageHeader, StatCard, StatGridSkeleton, Table, Td, Th, when, rowClass, TableSkeleton } from '../../components/admin/kit'
import { useLoad } from '../../hooks/useLoad'
import { adminApi } from '../../services/api'
import type { Analytics, Overview } from '../../types/admin'

export default function Dashboard() {
  const overview = useLoad(() => adminApi<Overview>('/api/admin/overview'), [])
  const analytics = useLoad(() => adminApi<Analytics>('/api/admin/analytics?period=daily'), [])
  const o = overview.data, a = analytics.data

  return (
    <>
      <PageHeader title="Dashboard" subtitle="Live numbers from the orders database."
        actions={<button className="btn-ghost" onClick={() => { overview.reload(); analytics.reload() }}>Refresh</button>} />
      {overview.error && <ErrorBlock message={overview.error} onRetry={overview.reload} />}
      {!o && !overview.error && <StatGridSkeleton />}
      {o && (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard accent label="Total revenue" value={money(o.revenue)} hint="Excludes cancelled orders" />
          <StatCard accent label="Total orders" value={num(o.total_orders)} hint={`Average order ${money(o.average_order_value)}`} />
          <StatCard label="Customers" value={num(o.customers)} />
          <StatCard label="Restaurants" value={num(o.restaurants)} hint={`${num(o.dishes)} dishes on the menu`} />
          <StatCard label="Pending orders" value={num(o.pending_orders)} hint="Placed to out for delivery" />
          <StatCard label="Completed orders" value={num(o.completed_orders)} />
          <StatCard label="Cancelled orders" value={num(o.cancelled_orders)} />
          <StatCard label="Dishes" value={num(o.dishes)} />
        </div>
      )}

      <div className="mt-6 grid gap-6 xl:grid-cols-2">
        <Card title="Revenue, last 30 days"><div className="p-4">
          {a ? <LineChart label="Daily revenue" labels={a.labels} values={a.revenue} format={n => n >= 1000 ? `₹${+(n / 1000).toFixed(1)}k` : `₹${n}`} color="#b8945a" /> : analytics.error ? <ErrorBlock message={analytics.error} onRetry={analytics.reload} /> : <TableSkeleton rows={4} />}
        </div></Card>
        <Card title="Orders, last 30 days"><div className="p-4">
          {a ? <BarChart label="Daily orders" labels={a.labels} values={a.orders} /> : analytics.error ? null : <TableSkeleton rows={4} />}
        </div></Card>
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-[2fr_1fr]">
        <Card title="Recent orders" action={<Link className="text-sm font-medium underline" to="/admin/orders">View all</Link>}>
          {!o ? <TableSkeleton /> : o.recent_orders.length === 0 ? <Empty>No orders have been placed yet.</Empty> : (
            <Table><thead><tr><Th>Order</Th><Th>Customer</Th><Th>Restaurant</Th><Th>Status</Th><Th right>Total</Th><Th>Placed</Th></tr></thead>
              <tbody>{o.recent_orders.map(r => (
                <tr key={r.order_id} className={rowClass}>
                  <Td><Link className="font-mono text-xs font-semibold underline" to={`/admin/orders?open=${r.order_id}`}>{r.order_id}</Link></Td>
                  <Td>{r.customer_name}<span className="block text-xs text-navy-400">{r.customer_email}</span></Td>
                  <Td>{r.restaurant_name}</Td><Td><Badge tone={r.status} /></Td><Td right>{money(r.total)}</Td><Td className="whitespace-nowrap text-navy-400">{when(r.created_at)}</Td>
                </tr>))}</tbody></Table>
          )}
        </Card>
        <div className="space-y-6">
          <Card title="Top restaurants"><RankBars format={money} rows={(a?.top_restaurants ?? []).map(r => ({ name: r.name, value: r.revenue, note: `${r.orders} orders` }))} /></Card>
          <Card title="Popular dishes"><RankBars format={n => `${n} sold`} rows={(a?.popular_items ?? []).slice(0, 5).map(i => ({ name: i.name ?? 'Unknown', value: i.quantity }))} /></Card>
        </div>
      </div>
    </>
  )
}
