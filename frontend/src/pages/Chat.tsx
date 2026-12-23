import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { Bill, DishArt, Lines, Notice, rupees, VegMark } from '../components/ui'
import { useChat } from '../hooks/useChat'
import { useVoice, VOICE_LANGS, type VoiceLang } from '../hooks/useVoice'
import type { Message, Preview, ToolStep } from '../types'

const EXAMPLES = ['Something spicy under ₹300 within 30 minutes', 'A light lunch', 'Chicken biryani for two', 'Kuch meetha, 200 ke andar']

function Trace({ steps }: { steps: ToolStep[] }) {
  return (
    <details className="mt-1 rounded-xl border border-navy-100 bg-navy-50 px-3 py-2 text-xs">
      <summary className="cursor-pointer font-semibold text-navy-600">{steps.length} MCP tool call{steps.length > 1 && 's'}: {[...new Set(steps.map(s => s.name))].join(' → ')}</summary>
      <ol className="mt-2 space-y-1 font-mono">
        {steps.map((s, i) => (
          <li key={i} className="break-all">
            <span className={s.ok === false ? 'text-rose-700' : 'text-emerald-700'}>{s.ok === undefined ? '…' : s.ok ? '✓' : '✕'}</span>{' '}
            <b>{s.name}</b>({JSON.stringify(s.args)}) <span className="text-navy-400">{s.summary} {s.ms !== undefined && `· ${s.ms} ms`}</span>
          </li>
        ))}
      </ol>
    </details>
  )
}

function Options({ message, disabled, pick }: { message: Message; disabled: boolean; pick: (text: string) => void }) {
  const words = ['first', 'second', 'third', 'fourth', 'fifth']
  return (
    <div className="mt-2 grid gap-2 sm:grid-cols-3">
      {message.options!.map((o, i) => (
        <div key={o.dish_id} className="card flex flex-col gap-1 p-3">
          <DishArt name={o.name} className="h-24 w-full" />
          <p className="flex items-start gap-1.5 text-sm font-semibold"><VegMark type={o.veg_type} />{o.name}</p>
          <p className="text-xs text-navy-400">{o.restaurant_name}{o.eta && ` · ~${o.eta} min`}</p>
          <p className="text-sm">{rupees(o.price)}{(message.quantity ?? 1) > 1 && ` × ${message.quantity}`}</p>
          <button className="btn mt-auto" disabled={disabled} onClick={() => pick(`add the ${words[i]} one`)}>Add</button>
        </div>
      ))}
    </div>
  )
}

function ConfirmDialog({ preview, onConfirm, onCancel }: { preview: Preview; onConfirm: () => void; onCancel: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => { ref.current?.showModal() }, [])
  return (
    <dialog ref={ref} onCancel={onCancel} aria-labelledby="confirm-title" className="m-auto w-[min(92vw,26rem)] rounded-xl p-6 text-navy-900 backdrop:bg-navy-900/60">
      <h2 id="confirm-title" className="text-xl font-semibold">Place this order?</h2>
      <p className="mb-3 text-sm text-navy-400">{preview.restaurant_name} → {preview.delivery_address}</p>
      <Lines items={preview.items} />
      <div className="my-3"><Bill cart={preview} /></div>
      {(preview.over_budget || preview.high_value) && (
        <p className="mb-3 rounded-xl bg-amber-50 p-3 text-sm text-amber-900">Confirming accepts a total that is {[preview.over_budget && 'over your budget', preview.high_value && 'above ₹2,000'].filter(Boolean).join(' and ')}.</p>
      )}
      <div className="flex gap-2">
        <button className="btn-ghost flex-1" onClick={onCancel}>Not now</button>
        <button className="btn flex-1" onClick={onConfirm}>Yes, place order</button>
      </div>
    </dialog>
  )
}

const BARE_CONFIRM = /^\s*(yes|yeah|yep|haan|han|ha|confirm|ok|okay|theek hai)\b/i

export default function Chat() {
  const { messages, cart, pending, busy, planner, send, reset, dismiss } = useChat()
  const [text, setText] = useState('')
  const [lang, setLang] = useState<VoiceLang>('en-IN')
  const [hint, setHint] = useState('')
  const end = useRef<HTMLDivElement>(null)
  const pendingRef = useRef(pending)
  pendingRef.current = pending
  const sendRef = useRef(send)
  sendRef.current = send
  const voice = useVoice({
    lang,
    onInterim: setText,
    onFinal: heard => {
      setText(heard)
      // Placing an order must be a deliberate act: a spoken "yes" while a preview is open only fills the box.
      if (pendingRef.current && BARE_CONFIRM.test(heard)) { setHint('Press "Send" or the "Yes, place order" button to confirm. Voice alone will not place an order.'); return }
      setHint(''); sendRef.current(heard); setText('')
    },
  })
  useEffect(() => { end.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }) }, [messages])

  // Speak each new assistant reply once, when it has finished streaming. Replies restored from history are never spoken.
  const wasBusy = useRef(false)
  useEffect(() => {
    if (wasBusy.current && !busy) {
      const last = messages[messages.length - 1]
      if (last?.role === 'assistant' && last.content) voice.speak(last.content, `${messages.length}:${last.content}`)
    }
    wasBusy.current = busy
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [busy])

  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (text.trim() && !busy) { voice.stopSpeaking(); voice.stopListening(); setHint(''); send(text.trim()); setText('') }
  }
  const lastOptions = messages.map(m => Boolean(m.options)).lastIndexOf(true)

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_19rem]">
      <section className="card flex h-[calc(100dvh-11rem)] min-h-96 flex-col md:h-[calc(100dvh-8rem)]">
        <div className="flex items-center justify-between border-b border-navy-100 pb-2">
          <h1 className="text-lg font-semibold">Ask Genie</h1>
          <div className="flex items-center gap-2 text-xs text-navy-400">{planner && <span>Planner: {planner}</span>}<button className="btn-ghost" disabled={busy} onClick={reset}>New chat</button></div>
        </div>
        <div className="flex-1 space-y-3 overflow-y-auto py-3" aria-live="polite">
          {messages.length === 0 && (
            <div className="grid h-full place-content-center gap-2 text-center">
              <p className="font-display text-2xl font-semibold">What are you craving?</p>
              {EXAMPLES.map(x => <button key={x} className="btn-ghost" onClick={() => send(x)}>{x}</button>)}
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i} className={m.role === 'user' ? 'flex justify-end' : ''}>
              <div className={m.role === 'user' ? 'max-w-[85%] rounded-xl rounded-br-sm bg-navy-900 px-4 py-2 text-sm text-white' : 'max-w-full'}>
                {m.trace && m.trace.length > 0 && <Trace steps={m.trace} />}
                <p className={`whitespace-pre-wrap ${m.role === 'assistant' ? 'mt-1 text-sm' : ''}`}>{m.content || (busy && i === messages.length - 1 ? 'Genie is thinking…' : '')}</p>
                {m.options && <Options message={m} disabled={busy || i !== lastOptions} pick={send} />}
              </div>
            </div>
          ))}
          <div ref={end} />
        </div>
        <div className="min-h-6 pt-1 text-xs" aria-live="polite">
          {voice.listening && <p className="flex items-center gap-2 font-medium text-rose-700"><span className="size-2 animate-pulse rounded-full bg-rose-600" />Listening… speak now{text && <span className="font-normal italic text-navy-400">“{text}”</span>}</p>}
          {voice.processing && !voice.listening && <p className="text-navy-400">Processing what you said…</p>}
          {voice.speaking && <p className="text-navy-600">Genie is speaking…</p>}
          {hint && <p className="text-amber-800">{hint}</p>}
        </div>
        {voice.error && <div className="mb-2 flex items-start gap-2"><div className="flex-1"><Notice>{voice.error}</Notice></div><button type="button" className="btn-ghost" onClick={voice.clearError}>Dismiss</button></div>}
        <form onSubmit={submit} className="flex flex-wrap gap-2 border-t border-navy-100 pt-3">
          <input className="field min-w-0 flex-1 basis-48" aria-label="Message Genie" placeholder="Type or tap the microphone…" maxLength={1000} value={text}
            onFocus={voice.stopSpeaking} onChange={e => { voice.stopSpeaking(); setText(e.target.value) }} />
          <select className="field w-auto" aria-label="Voice language" value={lang} disabled={voice.listening} onChange={e => setLang(e.target.value as VoiceLang)}>
            {VOICE_LANGS.map(l => <option key={l.value} value={l.value}>{l.label}</option>)}
          </select>
          <button type="button" className={voice.listening ? 'btn' : 'btn-ghost'} aria-pressed={voice.listening} disabled={!voice.inputSupported || busy}
            title={voice.inputSupported ? 'Speak your order' : 'Voice input is not supported in this browser'} onClick={voice.toggleListening}>
            {voice.listening ? '■ Stop' : '🎙 Speak'}
          </button>
          {voice.speaking && <button type="button" className="btn-ghost" onClick={voice.stopSpeaking}>Stop speaking</button>}
          {voice.outputSupported && (
            <button type="button" className="btn-ghost" aria-pressed={voice.muted} onClick={voice.toggleMute} title={voice.muted ? 'Turn voice replies on' : 'Mute voice replies'}>
              {voice.muted ? '🔇 Muted' : '🔊 Voice on'}
            </button>
          )}
          <button className="btn" disabled={busy || !text.trim()}>Send</button>
        </form>
        {!voice.inputSupported && <p className="mt-2 text-xs text-navy-400">Voice input needs a browser with speech recognition (Chrome, Edge or Safari) on a secure connection. You can keep typing.</p>}
      </section>
      <aside className="card h-fit space-y-3">
        <h2 className="font-semibold">Live cart</h2>
        {cart && cart.items.length > 0 ? (
          <>
            <p className="text-sm text-navy-400">{cart.restaurant_name}</p>
            <Lines items={cart.items} />
            <Bill cart={cart} />
            {cart.over_budget && <p className="text-xs text-amber-700">Over your {rupees(cart.budget_limit!)} budget</p>}
            <div className="flex gap-2"><Link className="btn-ghost flex-1" to="/cart">Edit</Link><button className="btn flex-1" disabled={busy} onClick={() => send('review order')}>Review order</button></div>
          </>
        ) : <p className="text-sm text-navy-400">Nothing here yet.</p>}
      </aside>
      {pending && <ConfirmDialog preview={pending} onConfirm={() => send('yes, confirm')} onCancel={() => { dismiss(); send('no') }} />}
    </div>
  )
}
