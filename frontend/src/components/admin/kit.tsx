import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Skeleton } from '../ui'

export const money = (n: number) => `₹${Math.round(n).toLocaleString('en-IN')}`
export const num = (n: number) => n.toLocaleString('en-IN')
export const when = (iso: string | null, fallback = 'Never') =>
  iso ? new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }) : fallback
export const day = (iso: string) => new Date(iso).toLocaleDateString(undefined, { dateStyle: 'medium' })

export function useDebounced<T>(value: T, ms = 300): T {
  const [v, setV] = useState(value)
  useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t) }, [value, ms])
  return v
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div><h1 className="text-3xl font-semibold">{title}</h1>{subtitle && <p className="mt-1 text-sm text-navy-400">{subtitle}</p>}</div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}

export function StatCard({ label, value, hint, accent = false }: { label: string; value: ReactNode; hint?: string; accent?: boolean }) {
  return (
    <div className={`card relative overflow-hidden p-5 ${accent ? 'border-saffron/60' : ''}`}>
      {accent && <span aria-hidden className="absolute inset-x-0 top-0 h-1 bg-saffron" />}
      <p className="text-xs font-semibold uppercase tracking-wider text-navy-400">{label}</p>
      <p className="mt-2 font-display text-3xl font-semibold tabular-nums text-navy-900">{value}</p>
      {hint && <p className="mt-1 text-xs text-navy-400">{hint}</p>}
    </div>
  )
}

export function StatGridSkeleton({ n = 8 }: { n?: number }) {
  return (
    <div role="status" aria-label="Loading" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {Array.from({ length: n }, (_, i) => <div key={i} className="card space-y-3 p-5"><Skeleton className="h-3 w-1/3" /><Skeleton className="h-8 w-1/2" /></div>)}
    </div>
  )
}

export function TableSkeleton({ rows = 6 }: { rows?: number }) {
  return <div role="status" aria-label="Loading" className="space-y-2 p-4">{Array.from({ length: rows }, (_, i) => <Skeleton key={i} className="h-10 w-full" />)}</div>
}

const TONES: Record<string, string> = {
  PLACED: 'border-sky-200 bg-sky-50 text-sky-800', ACCEPTED: 'border-indigo-200 bg-indigo-50 text-indigo-800',
  PREPARING: 'border-amber-200 bg-amber-50 text-amber-900', OUT_FOR_DELIVERY: 'border-violet-200 bg-violet-50 text-violet-800',
  DELIVERED: 'border-emerald-200 bg-emerald-50 text-emerald-800', CANCELLED: 'border-rose-200 bg-rose-50 text-rose-800',
  active: 'border-emerald-200 bg-emerald-50 text-emerald-800', expired: 'border-amber-200 bg-amber-50 text-amber-900',
  revoked: 'border-rose-200 bg-rose-50 text-rose-800', open: 'border-emerald-200 bg-emerald-50 text-emerald-800',
  closed: 'border-navy-200 bg-navy-100 text-navy-600', disabled: 'border-rose-200 bg-rose-50 text-rose-800',
  available: 'border-emerald-200 bg-emerald-50 text-emerald-800', unavailable: 'border-navy-200 bg-navy-100 text-navy-600',
}
export const Badge = ({ tone, children }: { tone: string; children?: ReactNode }) =>
  <span className={`inline-flex whitespace-nowrap rounded-full border px-2.5 py-0.5 text-xs font-medium ${TONES[tone] ?? TONES.closed}`}>{children ?? tone.replaceAll('_', ' ').toLowerCase()}</span>

export function ErrorBlock({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="m-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
      {message} {onRetry && <button className="font-semibold underline" onClick={onRetry}>Retry</button>}
    </div>
  )
}

export const Empty = ({ children }: { children: ReactNode }) => <p className="px-4 py-10 text-center text-sm text-navy-400">{children}</p>

export function Pagination({ total, offset, limit, onChange }: { total: number; offset: number; limit: number; onChange: (offset: number) => void }) {
  if (total <= limit) return total ? <p className="border-t border-navy-100 px-4 py-3 text-xs text-navy-400">{total} result{total === 1 ? '' : 's'}</p> : null
  const page = Math.floor(offset / limit) + 1, pages = Math.ceil(total / limit)
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 border-t border-navy-100 px-4 py-3 text-sm">
      <span className="text-navy-400">{offset + 1}–{Math.min(offset + limit, total)} of {num(total)}</span>
      <div className="flex items-center gap-2">
        <button className="btn-ghost" disabled={offset === 0} onClick={() => onChange(Math.max(0, offset - limit))}>Previous</button>
        <span className="tabular-nums">Page {page} / {pages}</span>
        <button className="btn-ghost" disabled={offset + limit >= total} onClick={() => onChange(offset + limit)}>Next</button>
      </div>
    </div>
  )
}

/** Accessible dialog: focus moves in, Escape closes, focus returns on close. */
export function Modal({ title, onClose, children, wide = false }: { title: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null
    ref.current?.focus()
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    document.addEventListener('keydown', key)
    document.body.style.overflow = 'hidden'
    return () => { document.removeEventListener('keydown', key); document.body.style.overflow = ''; previous?.focus() }
  }, [onClose])
  return (
    <div className="fixed inset-0 z-40 flex items-start justify-center overflow-y-auto bg-navy-900/60 p-4 backdrop-blur-sm sm:items-center" onMouseDown={e => { if (e.target === e.currentTarget) onClose() }}>
      <div ref={ref} tabIndex={-1} role="dialog" aria-modal="true" aria-label={title}
        className={`w-full ${wide ? 'max-w-3xl' : 'max-w-lg'} rounded-2xl bg-white shadow-2xl outline-none animate-rise`}>
        <div className="flex items-center justify-between border-b border-navy-100 px-5 py-4">
          <h2 className="text-xl font-semibold">{title}</h2>
          <button className="rounded p-1 text-2xl leading-none text-navy-400 hover:text-navy-900" aria-label="Close" onClick={onClose}>×</button>
        </div>
        <div className="max-h-[75vh] overflow-y-auto p-5">{children}</div>
      </div>
    </div>
  )
}

export function Confirm({ title, children, confirmLabel, danger = false, busy = false, onConfirm, onClose }: {
  title: string; children: ReactNode; confirmLabel: string; danger?: boolean; busy?: boolean; onConfirm: () => void; onClose: () => void
}) {
  return (
    <Modal title={title} onClose={onClose}>
      <div className="space-y-5 text-sm text-navy-600">
        <div>{children}</div>
        <div className="flex justify-end gap-2">
          <button className="btn-ghost" onClick={onClose}>Cancel</button>
          <button className={`btn ${danger ? '!border-rose-700 !bg-rose-700 hover:!bg-rose-800' : ''}`} disabled={busy} onClick={onConfirm}>{busy ? 'Working…' : confirmLabel}</button>
        </div>
      </div>
    </Modal>
  )
}

export const Card = ({ title, action, children, className = '' }: { title?: string; action?: ReactNode; children: ReactNode; className?: string }) => (
  <section className={`card min-w-0 p-0 ${className}`}>
    {title && <header className="flex items-center justify-between gap-3 border-b border-navy-100 px-5 py-4"><h2 className="text-lg font-semibold">{title}</h2>{action}</header>}
    {children}
  </section>
)

export const Th = ({ children, right = false }: { children?: ReactNode; right?: boolean }) =>
  <th scope="col" className={`whitespace-nowrap px-4 py-3 text-xs font-semibold uppercase tracking-wider text-navy-400 ${right ? 'text-right' : 'text-left'}`}>{children}</th>
export const Td = ({ children, right = false, className = '' }: { children?: ReactNode; right?: boolean; className?: string }) =>
  <td className={`px-4 py-3 align-middle ${right ? 'text-right tabular-nums' : ''} ${className}`}>{children}</td>
export const Table = ({ children }: { children: ReactNode }) =>
  <div className="overflow-x-auto"><table className="w-full text-sm">{children}</table></div>
export const rowClass = 'border-t border-navy-100 transition hover:bg-navy-50/70'

/** Copy text; falls back to a hidden textarea where the async clipboard API is unavailable (plain http). */
export async function copyText(text: string): Promise<boolean> {
  try { await navigator.clipboard.writeText(text); return true } catch { /* try the fallback */ }
  try {
    const box = document.createElement('textarea')
    box.value = text; box.setAttribute('readonly', ''); box.style.position = 'fixed'; box.style.opacity = '0'
    document.body.appendChild(box); box.select()
    const ok = document.execCommand('copy')
    box.remove()
    return ok
  } catch { return false }
}
