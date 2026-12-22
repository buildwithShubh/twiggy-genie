import { useCallback, useEffect, useRef, useState } from 'react'
import { api, stream } from '../services/api'
import type { Cart, ChatEvent, Message, Preview } from '../types'

const KEY = 'twiggy.conversation'
const read = () => { try { return sessionStorage.getItem(KEY) } catch { return null } }
const write = (v: string | null) => { try { v ? sessionStorage.setItem(KEY, v) : sessionStorage.removeItem(KEY) } catch { /* ignore */ } }

export function useChat() {
  const [messages, setMessages] = useState<Message[]>([])
  const [cart, setCart] = useState<Cart | null>(null)
  const [pending, setPending] = useState<Preview | null>(null)
  const [busy, setBusy] = useState(false)
  const [planner, setPlanner] = useState('')
  const conversation = useRef<string | null>(read())

  const refreshCart = useCallback(() => api<Cart>('/api/cart').then(setCart).catch(() => {}), [])

  useEffect(() => {
    refreshCart()
    if (conversation.current)
      api<{ messages: Message[] }>(`/api/chat/conversations/${conversation.current}`)
        .then(r => setMessages(r.messages))
        .catch(() => { conversation.current = null; write(null) })
  }, [refreshCart])

  const send = useCallback(async (text: string) => {
    setBusy(true); setPending(null)
    setMessages(m => [...m, { role: 'user', content: text }, { role: 'assistant', content: '', trace: [] }])
    const update = (change: (m: Message) => Message) => setMessages(all => [...all.slice(0, -1), change(all[all.length - 1])])
    let preview: Preview | null = null
    try {
      await stream<ChatEvent>('/api/chat/stream', event => {
        switch (event.type) {
          case 'start': conversation.current = event.conversation_id; write(event.conversation_id); break
          case 'token': update(m => ({ ...m, content: m.content + event.text })); break
          case 'replace': update(m => ({ ...m, content: event.text })); break
          case 'tool_call': update(m => ({ ...m, trace: [...(m.trace ?? []), { name: event.name, args: event.args }] })); break
          case 'tool_result': update(m => ({ ...m, trace: m.trace?.map((s, i) => i === m.trace!.length - 1 ? { ...s, ok: event.ok, summary: event.summary, ms: event.ms } : s) })); break
          case 'cart': setCart(event.cart); break
          case 'recommendations': update(m => ({ ...m, options: event.options, quantity: event.quantity })); break
          case 'preview': preview = event.preview; break
          case 'error': update(m => ({ ...m, content: event.message })); break
          case 'done': setPlanner(event.planner); setPending(event.awaiting_confirmation ? preview : null); break
        }
      }, { message: text, conversation_id: conversation.current })
    } catch (e) {
      update(m => ({ ...m, content: (e as Error).message }))
    } finally {
      await refreshCart()
      setBusy(false)
    }
  }, [refreshCart])

  const reset = () => { conversation.current = null; write(null); setMessages([]); setPending(null) }
  return { messages, cart, pending, busy, planner, send, reset, dismiss: () => setPending(null) }
}
