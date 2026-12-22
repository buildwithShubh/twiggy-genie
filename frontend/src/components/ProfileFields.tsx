import type { Diet, Profile } from '../types'

const CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune']
export const ALLERGENS = ['dairy', 'gluten', 'soy', 'peanut', 'tree_nut', 'egg', 'shellfish']
export type ProfileForm = Omit<Profile, 'id' | 'email'>
export const emptyProfile: ProfileForm = { full_name: '', address: '', city: 'Bengaluru', lat: null, lng: null, diet: 'nonveg', allergens: [], default_budget: null }

export default function ProfileFields({ value, onChange }: { value: ProfileForm; onChange: (v: ProfileForm) => void }) {
  const set = <K extends keyof ProfileForm>(key: K, v: ProfileForm[K]) => onChange({ ...value, [key]: v })
  const toggle = (a: string) => set('allergens', value.allergens.includes(a) ? value.allergens.filter(x => x !== a) : [...value.allergens, a])
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <label className="text-sm font-medium">Full name<input className="field" required maxLength={120} value={value.full_name} onChange={e => set('full_name', e.target.value)} /></label>
      <label className="text-sm font-medium">City
        <select className="field" value={value.city} onChange={e => set('city', e.target.value)}>
          {[...new Set([...CITIES, value.city])].map(c => <option key={c}>{c}</option>)}
        </select>
      </label>
      <label className="text-sm font-medium sm:col-span-2">Delivery address<input className="field" required maxLength={500} value={value.address} onChange={e => set('address', e.target.value)} /></label>
      <label className="text-sm font-medium">Food preference
        <select className="field" value={value.diet} onChange={e => set('diet', e.target.value as Diet)}>
          <option value="nonveg">Non-veg</option><option value="veg">Vegetarian</option><option value="jain">Jain</option>
        </select>
      </label>
      <label className="text-sm font-medium">Default budget (₹)
        <input className="field" type="number" min={1} max={100000} placeholder="No limit" value={value.default_budget ?? ''} onChange={e => set('default_budget', e.target.value ? Number(e.target.value) : null)} />
      </label>
      <fieldset className="sm:col-span-2">
        <legend className="text-sm font-medium">Allergies</legend>
        <div className="mt-1 flex flex-wrap gap-2">
          {[...new Set([...ALLERGENS, ...value.allergens])].map(a => (
            <label key={a} className={`cursor-pointer rounded-full border px-3 py-1 text-sm capitalize ${value.allergens.includes(a) ? 'border-navy-900 bg-navy-900 text-white' : 'border-navy-200 bg-white'}`}>
              <input type="checkbox" className="sr-only" checked={value.allergens.includes(a)} onChange={() => toggle(a)} />{a.replace('_', ' ')}
            </label>
          ))}
        </div>
      </fieldset>
    </div>
  )
}
