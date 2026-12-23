import { useState } from 'react'
import { useCity } from '../context/CityContext'
import { useToast } from './Toast'

/** City dropdown fed by the backend. `controlled` lets forms (signup/profile) pick a city without saving it yet. */
export default function CitySelect({ value, onChange, label, compact = false, className = '' }: {
  value?: string; onChange?: (city: string) => void; label?: string; compact?: boolean; className?: string
}) {
  const { cities, status, city, setCity, reload } = useCity()
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  const controlled = value !== undefined
  const current = controlled ? value : city
  const id = `city-${label ? 'form' : compact ? 'nav' : 'filter'}`

  async function change(next: string) {
    if (controlled) return onChange?.(next)
    setBusy(true)
    try { await setCity(next); onChange?.(next); toast('success', `Showing restaurants in ${next}`) }
    catch (e) { toast('error', `Could not change city: ${(e as Error).message}`) }
    finally { setBusy(false) }
  }

  if (status === 'error')
    return <span className="text-sm text-rose-700" role="alert">Cities could not be loaded. <button type="button" className="font-semibold underline" onClick={reload}>Retry</button></span>
  if (status === 'ready' && cities.length === 0)
    return <span className="text-sm text-navy-400" role="status">No cities have open restaurants right now.</span>

  const names = status === 'ready' ? [...new Set([...cities.map(c => c.city), ...(current ? [current] : [])])] : current ? [current] : []
  const select = (
    <select id={id} aria-label={label ? undefined : 'City'} className={compact ? 'rounded-md border border-navy-600 bg-navy-800 py-1.5 pl-2 pr-6 text-sm text-white focus:border-saffron' : `field ${className}`}
      value={current} disabled={status === 'loading' || busy} onChange={e => change(e.target.value)}>
      {status === 'loading' && <option>Loading cities…</option>}
      {names.map(n => {
        const info = cities.find(c => c.city === n)
        return <option key={n} value={n}>{n}{info && !compact ? ` (${info.open_restaurants} open)` : ''}{!info && status === 'ready' ? ' (no restaurants)' : ''}</option>
      })}
    </select>
  )
  return label ? <label className="text-sm font-medium" htmlFor={id}>{label}{select}</label> : select
}
