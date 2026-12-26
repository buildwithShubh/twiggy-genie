import { useState, type FormEvent, type ReactNode } from 'react'
import CitySelect from '../components/CitySelect'
import { ALLERGENS, type ProfileForm } from '../components/ProfileFields'
import { useToast } from '../components/Toast'
import { Notice, rupees, title } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { api } from '../services/api'
import type { Diet, Profile as User } from '../types'

const DIETS: { value: Diet; label: string; hint: string }[] = [
  { value: 'nonveg', label: 'Non-veg', hint: 'Everything' },
  { value: 'veg', label: 'Vegetarian', hint: 'No meat or fish' },
  { value: 'jain', label: 'Jain', hint: 'No root vegetables' },
]

function Section({ heading, hint, children }: { heading: string; hint?: string; children: ReactNode }) {
  return (
    <section className="card space-y-4 p-5 sm:p-6">
      <div><h2 className="text-lg font-semibold">{heading}</h2>{hint && <p className="text-sm text-navy-400">{hint}</p>}</div>
      {children}
    </section>
  )
}

export default function Profile() {
  const { user, setUser } = useAuth()
  const toast = useToast()
  const initial = (): ProfileForm => { const { id: _i, email: _e, ...rest } = user!; return rest }
  const [form, setForm] = useState<ProfileForm>(initial)
  const [saved, setSaved] = useState<User>(user!)
  const [message, setMessage] = useState<{ tone: 'error' | 'info'; text: string } | null>(null)
  const [saving, setSaving] = useState(false)
  const [custom, setCustom] = useState('')

  const set = <K extends keyof ProfileForm>(key: K, v: ProfileForm[K]) => { setForm(f => ({ ...f, [key]: v })); setMessage(null) }
  const toggle = (a: string) => set('allergens', form.allergens.includes(a) ? form.allergens.filter(x => x !== a) : [...form.allergens, a])
  const dirty = JSON.stringify(form) !== JSON.stringify((({ id: _i, email: _e, ...r }) => r)(saved))
  const initials = (saved.full_name || saved.email).split(/\s+/).map(w => w[0]).slice(0, 2).join('').toUpperCase()

  function addCustom() {
    const value = custom.trim().toLowerCase()
    if (value && !form.allergens.includes(value)) set('allergens', [...form.allergens, value])
    setCustom('')
  }

  async function save(event: FormEvent) {
    event.preventDefault()
    setSaving(true); setMessage(null)
    try {
      const result = await api<User>('/api/profile', 'PUT', form)
      setUser(result); setSaved(result)
      const { id: _i, email: _e, ...rest } = result; setForm(rest)
      toast('success', 'Preferences saved. They apply to your next search and order.')
    } catch (e) { setMessage({ tone: 'error', text: (e as Error).message }) } finally { setSaving(false) }
  }

  return (
    <form onSubmit={save} className="grid gap-6 lg:grid-cols-[340px_1fr] 2xl:grid-cols-[380px_1fr]">
      <aside className="lg:sticky lg:top-24 lg:self-start">
        <div className="card space-y-5 p-6 text-center lg:text-left">
          <div className="flex flex-col items-center gap-3 lg:flex-row lg:items-center">
            <div aria-hidden className="grid size-16 shrink-0 place-items-center rounded-full bg-navy-900 font-display text-2xl text-saffron ring-4 ring-navy-100">{initials}</div>
            <div className="min-w-0">
              <h1 className="truncate text-2xl font-semibold">{saved.full_name}</h1>
              <p className="truncate text-sm text-navy-400">{saved.email}</p>
            </div>
          </div>
          <dl className="space-y-3 border-t border-navy-100 pt-4 text-left text-sm">
            <div className="flex justify-between gap-3"><dt className="text-navy-400">Delivering to</dt><dd className="text-right font-medium">{saved.city}</dd></div>
            <div className="flex justify-between gap-3"><dt className="text-navy-400">Food preference</dt><dd className="font-medium">{DIETS.find(d => d.value === saved.diet)?.label}</dd></div>
            <div className="flex justify-between gap-3"><dt className="text-navy-400">Default budget</dt><dd className="font-medium">{saved.default_budget ? rupees(saved.default_budget) : 'No limit'}</dd></div>
            <div><dt className="mb-1.5 text-navy-400">Allergies</dt>
              <dd className="flex flex-wrap gap-1.5">{saved.allergens.length ? saved.allergens.map(a => <span key={a} className="chip border-rose-200 bg-rose-50 text-rose-800">{title(a)}</span>) : <span className="text-navy-400">None listed</span>}</dd></div>
          </dl>
          <p className="rounded-lg bg-navy-50 p-3 text-left text-xs text-navy-600">Your allergies and budget are enforced by the server on every search and order, whether you order on the website or through Genie.</p>
        </div>
      </aside>

      <div className="space-y-5">
        <div className="hidden lg:block"><h2 className="text-3xl font-semibold">Profile and preferences</h2><p className="text-navy-400">Keep these current so every recommendation is safe and on budget.</p></div>

        <Section heading="Personal details" hint="Used for delivery and to personalise Genie.">
          <div className="grid gap-4 md:grid-cols-2">
            <label className="text-sm font-medium">Full name<input className="field mt-1" required maxLength={120} value={form.full_name} onChange={e => set('full_name', e.target.value)} /></label>
            <label className="text-sm font-medium">Email<input className="field mt-1 bg-navy-50 text-navy-400" disabled value={saved.email} aria-describedby="email-note" /><span id="email-note" className="mt-1 block text-xs font-normal text-navy-400">Your email is your sign-in and cannot be changed here.</span></label>
          </div>
        </Section>

        <Section heading="Delivery" hint="Orders go to this address in this city.">
          <div className="grid gap-4 md:grid-cols-[minmax(0,260px)_1fr]">
            <CitySelect label="Delivery city" value={form.city} onChange={v => set('city', v)} />
            <label className="text-sm font-medium">Delivery address<input className="field mt-1" required maxLength={500} value={form.address} onChange={e => set('address', e.target.value)} placeholder="House, street, landmark" /></label>
          </div>
        </Section>

        <Section heading="Food preferences" hint="Genie only suggests dishes that fit, and the server blocks the rest.">
          <fieldset>
            <legend className="mb-2 text-sm font-medium">Diet</legend>
            <div className="grid gap-3 sm:grid-cols-3">
              {DIETS.map(d => (
                <label key={d.value} className={`cursor-pointer rounded-xl border p-3 transition ${form.diet === d.value ? 'border-navy-900 bg-navy-900 text-white' : 'border-navy-200 bg-white hover:border-navy-900'}`}>
                  <input type="radio" name="diet" className="sr-only" checked={form.diet === d.value} onChange={() => set('diet', d.value)} />
                  <span className="block font-medium">{d.label}</span><span className={`block text-xs ${form.diet === d.value ? 'text-navy-200' : 'text-navy-400'}`}>{d.hint}</span>
                </label>
              ))}
            </div>
          </fieldset>
          <label className="block max-w-xs text-sm font-medium">Default budget per order (₹)
            <input className="field mt-1" type="number" min={1} max={100000} placeholder="No limit" value={form.default_budget ?? ''} onChange={e => set('default_budget', e.target.value ? Number(e.target.value) : null)} />
          </label>
        </Section>

        <Section heading="Allergies" hint="Select everything you must avoid. Dishes with unknown ingredients are treated as unsafe.">
          <div className="flex flex-wrap gap-2" role="group" aria-label="Allergies">
            {[...new Set([...ALLERGENS, ...form.allergens])].map(a => (
              <label key={a} className={`cursor-pointer rounded-full border px-3.5 py-1.5 text-sm transition ${form.allergens.includes(a) ? 'border-rose-700 bg-rose-700 text-white' : 'border-navy-200 bg-white hover:border-navy-900'}`}>
                <input type="checkbox" className="sr-only" checked={form.allergens.includes(a)} onChange={() => toggle(a)} />{title(a)}
              </label>
            ))}
          </div>
          <div className="flex max-w-md gap-2">
            <input className="field" aria-label="Add another allergy" placeholder="Add another allergy" maxLength={40} value={custom} onChange={e => setCustom(e.target.value)}
              onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); addCustom() } }} />
            <button type="button" className="btn-ghost" onClick={addCustom} disabled={!custom.trim()}>Add</button>
          </div>
        </Section>

        {message && <Notice tone={message.tone}>{message.text}</Notice>}
        <div className="flex flex-wrap items-center justify-end gap-3">
          {dirty && !saving && <span className="text-sm text-navy-400">You have unsaved changes</span>}
          <button type="button" className="btn-ghost" disabled={!dirty || saving} onClick={() => { setForm((({ id: _i, email: _e, ...r }) => r)(saved)); setMessage(null) }}>Discard</button>
          <button className="btn min-w-44" disabled={saving || !dirty}>{saving ? 'Saving…' : 'Save preferences'}</button>
        </div>
      </div>
    </form>
  )
}
