import { useState } from 'react'
import { BarChart, LineChart, RankBars } from '../../components/admin/charts'
import { Badge, Card, ErrorBlock, money, num, PageHeader, StatCard, TableSkeleton } from '../../components/admin/kit'
import { useLoad } from '../../hooks/useLoad'
import { adminApi } from '../../services/api'
import type { Analytics as Data } from '../../types/admin'

const PERIODS = [['daily', 'Daily', 'last 30 days'], ['weekly', 'Weekly', 'last 12 weeks'], ['monthly', 'Monthly', 'last 12 months']] as const
const compact = (n: number) => n >= 100000 ? `₹${+(n / 100000).toFixed(1)}L` : n >= 1000 ? `₹${+(n / 1000).toFixed(1)}k` : `₹${n}`

export default function Analytics() {
  const [period, setPeriod] = useState<(typeof PERIODS)[number][0]>('daily')
  const { data: a, error, reload } = useLoad(() => adminApi<Data>(`/api/admin/analytics?period=${period}`), [period])
  const span = PERIODS.find(p => p[0] === period)![2]
  const sum = (xs: number[]) => xs.reduce((x, y) => x + y, 0)

  return (
    <>
      <PageHeader title="Analytics" subtitle={`Computed from real orders and accounts, ${span}.`}
        actions={<div role="tablist" aria-label="Period" className="inline-flex rounded-lg border border-navy-200 bg-white p-1">
          {PERIODS.map(([v, label]) => (
            <button key={v} role="tab" aria-selected={period === v} onClick={() => setPeriod(v)}
              className={`rounded-md px-3.5 py-1.5 text-sm font-medium transition ${period === v ? 'bg-navy-900 text-white' : 'text-navy-600 hover:bg-navy-50'}`}>{label}</button>
          ))}</div>} />
      {error && <ErrorBlock message={error} onRetry={reload} />}
      {!a && !error && <TableSkeleton rows={8} />}
      {a && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            <StatCard accent label={`Revenue (${span})`} value={money(sum(a.revenue))} />
            <StatCard label="Orders" value={num(sum(a.orders))} />
            <StatCard label="New customers" value={num(sum(a.new_customers))} />
          </div>
          <div className="grid gap-6 xl:grid-cols-2">
            <Card title="Revenue"><div className="p-4"><LineChart label="Revenue" labels={a.labels} values={a.revenue} format={compact} color="#b8945a" /></div></Card>
            <Card title="Orders"><div className="p-4"><BarChart label="Orders" labels={a.labels} values={a.orders} /></div></Card>
            <Card title="Customer growth" action={<Badge tone="open">{num(a.customer_growth.at(-1) ?? 0)} total</Badge>}><div className="p-4"><LineChart label="Total customers" labels={a.labels} values={a.customer_growth} /></div></Card>
            <Card title="New customers"><div className="p-4"><BarChart label="New customers" labels={a.labels} values={a.new_customers} color="#26375e" /></div></Card>
          </div>
          <div className="grid gap-6 lg:grid-cols-2">
            <Card title="Most popular food items"><RankBars format={n => `${num(n)} sold`} rows={a.popular_items.map(i => ({ name: i.name ?? 'Unknown', value: i.quantity }))} /></Card>
            <Card title="Top restaurants by revenue"><RankBars format={money} rows={a.top_restaurants.map(r => ({ name: r.name, value: r.revenue, note: `${r.orders} orders` }))} /></Card>
          </div>
          <p className="text-xs text-navy-400">Popular items and top restaurants cover all non-cancelled orders to date. Revenue excludes cancelled orders.</p>
        </div>
      )}
    </>
  )
}
