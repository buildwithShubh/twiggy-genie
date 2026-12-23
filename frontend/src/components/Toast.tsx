import { createContext, useCallback, useContext, useRef, useState, type ReactNode } from 'react'

type Tone = 'success' | 'error' | 'info'
interface Item { id: number; tone: Tone; text: string }
const Context = createContext<(tone: Tone, text: string) => void>(() => {})

/** Small, non-blocking notifications. Errors use role=alert so screen readers announce them at once. */
export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<Item[]>([])
  const next = useRef(0)
  const dismiss = (id: number) => setItems(all => all.filter(i => i.id !== id))
  const push = useCallback((tone: Tone, text: string) => {
    const id = ++next.current
    setItems(all => [...all.slice(-3), { id, tone, text }])
    setTimeout(() => dismiss(id), tone === 'error' ? 7000 : 3500)
  }, [])
  const style = { success: 'border-emerald-300 bg-emerald-50 text-emerald-900', error: 'border-rose-300 bg-rose-50 text-rose-900', info: 'border-navy-200 bg-white text-navy-900' }
  return (
    <Context.Provider value={push}>
      {children}
      <div className="pointer-events-none fixed inset-x-0 bottom-4 z-50 flex flex-col items-center gap-2 px-4" aria-live="polite">
        {items.map(i => (
          <div key={i.id} role={i.tone === 'error' ? 'alert' : 'status'}
            className={`pointer-events-auto flex max-w-md items-start gap-3 rounded-xl border px-4 py-2.5 text-sm shadow-lg animate-rise ${style[i.tone]}`}>
            <span className="flex-1">{i.text}</span>
            <button className="font-semibold opacity-60 hover:opacity-100" aria-label="Dismiss" onClick={() => dismiss(i.id)}>×</button>
          </div>
        ))}
      </div>
    </Context.Provider>
  )
}

export const useToast = () => useContext(Context)
