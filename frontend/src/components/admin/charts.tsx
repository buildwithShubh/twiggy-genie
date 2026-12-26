import { useEffect, useRef, useState } from 'react'

function useWidth() {
  const ref = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(600)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    const update = () => setWidth(Math.max(260, Math.floor(el.clientWidth)))
    update()
    const observer = new ResizeObserver(update)
    observer.observe(el)
    return () => observer.disconnect()
  }, [])
  return [ref, width] as const
}

function niceMax(max: number) {
  if (max <= 0) return 4
  const pow = 10 ** Math.floor(Math.log10(max)), n = max / pow
  return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 4 ? 4 : n <= 5 ? 5 : 10) * pow
}

interface ChartProps { labels: string[]; values: number[]; format?: (n: number) => string; label: string; height?: number; color?: string }

const M = { top: 12, right: 12, bottom: 28, left: 52 }

function Frame({ labels, values, format = String, label, height = 260, color = '#0a1630', kind }: ChartProps & { kind: 'bar' | 'line' }) {
  const [ref, width] = useWidth()
  const [hover, setHover] = useState<number | null>(null)
  const top = niceMax(Math.max(...values, 0))
  const w = width - M.left - M.right, h = height - M.top - M.bottom
  const n = values.length
  const x = (i: number) => M.left + (kind === 'bar' ? (i + 0.5) * (w / n) : n === 1 ? w / 2 : (i * w) / (n - 1))
  const y = (v: number) => M.top + h - (v / top) * h
  const ticks = [0, 1, 2, 3, 4].map(i => (top * i) / 4)
  const step = Math.max(1, Math.ceil(n / Math.max(2, Math.floor(w / 70))))
  const empty = values.every(v => v === 0)
  const path = values.map((v, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(' ')
  const barW = Math.max(3, Math.min(36, (w / n) * 0.62))

  return (
    <div ref={ref} className="relative w-full min-w-0 overflow-hidden">
      <svg className="block" width={width} height={height} role="img" aria-label={`${label}. Total ${format(values.reduce((a, b) => a + b, 0))}${kind === 'line' ? `, latest ${format(values[n - 1] ?? 0)}` : ''}.`}
        onMouseLeave={() => setHover(null)}
        onMouseMove={e => {
          const box = e.currentTarget.getBoundingClientRect(), px = e.clientX - box.left - M.left
          const i = kind === 'bar' ? Math.floor(px / (w / n)) : Math.round((px / w) * (n - 1))
          setHover(i >= 0 && i < n ? i : null)
        }}>
        {ticks.map(t => (
          <g key={t}>
            <line x1={M.left} x2={width - M.right} y1={y(t)} y2={y(t)} stroke="#ece8dc" strokeDasharray={t ? '3 3' : undefined} />
            <text x={M.left - 8} y={y(t) + 4} textAnchor="end" fontSize="11" fill="#6e7587">{format(t)}</text>
          </g>
        ))}
        {labels.map((l, i) => i % step === 0 && <text key={i} x={x(i)} y={height - 8} textAnchor="middle" fontSize="11" fill="#6e7587">{l}</text>)}
        {kind === 'bar' && values.map((v, i) => (
          <rect key={i} x={x(i) - barW / 2} y={y(v)} width={barW} height={Math.max(0, M.top + h - y(v))} rx="3" fill={hover === i ? '#b8945a' : color} />
        ))}
        {kind === 'line' && (
          <>
            <path d={`${path} L${x(n - 1)},${y(0)} L${x(0)},${y(0)} Z`} fill={color} opacity="0.07" />
            <path d={path} fill="none" stroke={color} strokeWidth="2.25" strokeLinejoin="round" strokeLinecap="round" />
            {n <= 31 && values.map((v, i) => <circle key={i} cx={x(i)} cy={y(v)} r={hover === i ? 5 : 2.5} fill={hover === i ? '#b8945a' : '#fff'} stroke={hover === i ? '#b8945a' : color} strokeWidth="1.75" />)}
          </>
        )}
        {hover !== null && kind === 'line' && <line x1={x(hover)} x2={x(hover)} y1={M.top} y2={M.top + h} stroke="#b8945a" strokeDasharray="3 3" />}
      </svg>
      {empty && <p className="pointer-events-none absolute inset-0 grid place-items-center pb-6 text-sm text-navy-400">No activity in this period yet</p>}
      {hover !== null && (
        <div className="pointer-events-none absolute z-10 -translate-x-1/2 rounded-lg bg-navy-900 px-3 py-1.5 text-xs text-white shadow-lg"
          style={{ left: Math.min(Math.max(x(hover), 60), width - 60), top: Math.max(0, y(values[hover]) - 46) }}>
          <div className="text-navy-200">{labels[hover]}</div><div className="font-semibold tabular-nums">{format(values[hover])}</div>
        </div>
      )}
    </div>
  )
}

export const BarChart = (p: ChartProps) => <Frame {...p} kind="bar" />
export const LineChart = (p: ChartProps) => <Frame {...p} kind="line" />

/** Horizontal ranking bars for "top N" lists. */
export function RankBars({ rows, format = String }: { rows: { name: string; value: number; note?: string }[]; format?: (n: number) => string }) {
  const max = Math.max(...rows.map(r => r.value), 1)
  if (!rows.length) return <p className="px-5 py-10 text-center text-sm text-navy-400">Nothing to rank yet. Orders will appear here.</p>
  return (
    <ol className="space-y-3 p-5">
      {rows.map((r, i) => (
        <li key={r.name + i}>
          <div className="mb-1 flex items-baseline justify-between gap-3 text-sm">
            <span className="truncate font-medium"><span className="mr-2 text-navy-400 tabular-nums">{i + 1}</span>{r.name}</span>
            <span className="shrink-0 tabular-nums text-navy-600">{format(r.value)}{r.note && <span className="ml-2 text-xs text-navy-400">{r.note}</span>}</span>
          </div>
          <div className="h-2 overflow-hidden rounded-full bg-navy-100"><div className="h-full rounded-full bg-saffron" style={{ width: `${(r.value / max) * 100}%` }} /></div>
        </li>
      ))}
    </ol>
  )
}
