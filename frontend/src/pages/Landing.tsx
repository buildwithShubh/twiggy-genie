import { Link } from 'react-router-dom'
import { Logo } from '../components/Layout'
import { DishArt, Notice, rupees, Skeleton, VegMark } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { useCity } from '../context/CityContext'
import { useLoad } from '../hooks/useLoad'
import { api } from '../services/api'
import type { Showcase, ShowcaseDish } from '../types'

const HERO_DISHES = ['Mysore Masala Dosa', 'Hyderabadi Chicken Biryani', 'Gulab Jamun', 'Paneer Butter Masala']

const STEPS = [
  ['1', 'Say what you want', 'Type or speak: “spicy veg under ₹300, no peanuts”. English, Hinglish or Hindi.'],
  ['2', 'Genie finds safe dishes', 'Your diet, allergies and budget are applied by the server to every search.'],
  ['3', 'Preview, then confirm', 'See the exact items, total and delivery time. Nothing is ordered without your yes.'],
  ['4', 'Track it live', 'Follow the order from placed to delivered, or cancel while it is being prepared.'],
]
const BENEFITS = [
  ['🛡️', 'Allergy-safe by design', 'Unknown allergen information is treated as unsafe for you.'],
  ['💬', 'Talk or type', 'Natural language, Hinglish and voice replies.'],
  ['💰', 'Budget guard', 'Over-budget and ₹2,000+ orders need explicit approval.'],
  ['🔌', 'Bring your own assistant', 'Eight MCP tools work from Claude, Cursor and more.'],
  ['⏱️', 'Honest delivery times', 'Preparation plus distance, shown before you pay.'],
  ['📱', 'Works on any screen', 'Phone, tablet or desktop.'],
]

function Section({ eyebrow, title, action, children }: { eyebrow: string; title: string; action?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div><p className="eyebrow">{eyebrow}</p><h2 className="text-3xl font-semibold">{title}</h2></div>{action}
      </div>
      {children}
    </section>
  )
}

function GridSkeleton({ n, tall = false }: { n: number; tall?: boolean }) {
  return (
    <div role="status" aria-label="Loading" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {Array.from({ length: n }, (_, i) => <div key={i} className="card space-y-3"><Skeleton className={`${tall ? 'h-44' : 'h-32'} w-full`} /><Skeleton className="h-4 w-3/4" /><Skeleton className="h-3 w-1/2" /></div>)}
    </div>
  )
}

function DishCard({ d, badge }: { d: ShowcaseDish; badge?: string }) {
  const { user } = useAuth()
  return (
    <Link to={user ? `/restaurants/${d.restaurant_id}` : '/signup'} className="card card-hover group flex flex-col gap-2 overflow-hidden p-0">
      <div className="relative overflow-hidden">
        <DishArt name={d.name} src={d.image_url} className="aspect-[4/3] w-full rounded-none transition duration-500 group-hover:scale-105" />
        {badge && <span className="absolute left-2 top-2 rounded-full bg-saffron px-2.5 py-0.5 text-xs font-semibold text-navy-900">{badge}</span>}
      </div>
      <div className="space-y-1 p-3 pt-1">
        <h3 className="flex items-start gap-2 font-display text-lg font-semibold leading-snug"><span className="mt-1.5"><VegMark type={d.veg_type} /></span>{d.name}</h3>
        <p className="truncate text-sm text-navy-400">{d.restaurant_name} · {d.city}</p>
        <p className="flex items-center justify-between text-sm"><span className="font-semibold">{rupees(d.price)}</span><span className="chip">★ {d.rating}</span></p>
      </div>
    </Link>
  )
}

export default function Landing() {
  const { user } = useAuth()
  const { city, status } = useCity()
  const { data, error, reload } = useLoad(
    () => status === 'ready' && city ? api<Showcase>(`/api/showcase?city=${encodeURIComponent(city)}`) : new Promise<Showcase>(() => {}),
    [city, status])
  const empty = data && data.trending.length === 0
  const browse = (to: string) => (user ? to : '/signup')

  return (
    <div className="space-y-14">
      {/* Hero */}
      <section className="relative overflow-hidden rounded-2xl border-b-4 border-saffron bg-navy-900 text-white">
        <div className="grid items-center gap-8 px-6 py-12 md:px-12 lg:grid-cols-[1.1fr_1fr]">
          <div className="animate-rise">
            <Logo light full className="mb-6" />
            <h1 className="text-4xl font-semibold leading-tight md:text-6xl">Say what you're craving.<br /><span className="italic text-saffron">Genie does the rest.</span></h1>
            <p className="mt-4 max-w-xl text-navy-200">“Something spicy and vegetarian under ₹300, within 30 minutes. No peanuts.” Order by typing, talking, or from your own AI assistant.</p>
            <div className="mt-7 flex flex-wrap gap-3">
              <Link to={user ? '/chat' : '/signup'} className="rounded-md bg-saffron px-6 py-3 text-sm font-semibold tracking-wide text-navy-900 transition hover:brightness-110">{user ? 'Ask Genie' : 'Create an account'}</Link>
              <Link to={user ? '/restaurants' : '/login'} className="rounded-md border border-navy-400 px-6 py-3 text-sm font-semibold tracking-wide transition hover:border-white">{user ? 'Browse restaurants' : 'I have an account'}</Link>
            </div>
            {data && <ul className="mt-8 flex flex-wrap gap-x-8 gap-y-2 text-sm text-navy-200">
              <li><b className="font-display text-2xl text-white">{data.stats.restaurants}</b> open restaurants in {city}</li>
              <li><b className="font-display text-2xl text-white">{data.stats.dishes}</b> dishes</li>
              <li><b className="font-display text-2xl text-white">{data.stats.cuisines}</b> cuisines</li>
            </ul>}
          </div>
          <div className="grid grid-cols-2 gap-3" aria-hidden>
            {HERO_DISHES.map((n, i) => <DishArt key={n} name={n} className={`aspect-square w-full rounded-2xl shadow-xl ring-1 ring-white/10 ${i % 2 ? 'translate-y-4' : ''}`} />)}
          </div>
        </div>
      </section>

      {error && <Notice>{error} <button className="font-semibold underline" onClick={reload}>Retry</button></Notice>}
      {status === 'error' && <Notice>Cities could not be loaded, so the menu highlights are unavailable.</Notice>}
      {empty && <Notice tone="info">No restaurants are open in {city} right now. Try another city from the menu at the top.</Notice>}

      {/* Categories */}
      {(!data && !error) ? <Section eyebrow="Cuisines" title="Popular food categories"><GridSkeleton n={4} /></Section> : data && !empty && (
        <Section eyebrow="Cuisines" title="Popular food categories">
          <ul className="grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-5">
            {data.categories.map(c => (
              <li key={c.name}>
                <Link to={browse(`/restaurants?cuisine=${encodeURIComponent(c.name)}`)} className="card card-hover flex h-full flex-col items-center gap-2 p-3 text-center">
                  <DishArt name={c.sample_dish ?? c.name} className="size-24 rounded-full" />
                  <span className="font-display text-lg font-semibold">{c.name}</span>
                  <span className="text-xs text-navy-400">{c.restaurants} restaurants</span>
                </Link>
              </li>
            ))}
          </ul>
        </Section>
      )}

      {/* Trending */}
      {!data && !error ? <Section eyebrow="Right now" title="Trending dishes"><GridSkeleton n={4} tall /></Section> : data && !empty && (
        <Section eyebrow="Right now" title="Trending dishes" action={<Link className="text-sm font-semibold underline" to={browse('/restaurants')}>See all restaurants →</Link>}>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{data.trending.map(d => <DishCard key={d.dish_id} d={d} />)}</div>
        </Section>
      )}

      {/* Top-rated restaurants */}
      {data && !empty && (
        <Section eyebrow="Highest rated" title={`Top restaurants in ${city}`}>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {data.top_restaurants.map(r => (
              <Link key={r.restaurant_id} to={user ? `/restaurants/${r.restaurant_id}` : '/signup'} className="card card-hover flex items-center gap-4">
                <DishArt name={r.sample_dish ?? r.cuisine} className="size-20" />
                <div className="min-w-0">
                  <h3 className="truncate font-display text-lg font-semibold">{r.name}</h3>
                  <p className="text-sm text-navy-400">{r.cuisine} · {r.open_hours}</p>
                  <p className="mt-1"><span className="chip">★ {r.rating}</span></p>
                </div>
              </Link>
            ))}
          </div>
        </Section>
      )}

      {/* Today's specials */}
      {data && data.specials.length > 0 && (
        <section className="space-y-4 rounded-2xl bg-navy-900 p-6 text-white md:p-10">
          <div><p className="eyebrow">Chef's picks</p><h2 className="text-3xl font-semibold">Today's specials</h2><p className="text-sm text-navy-200">The kitchens' “Special” editions, refreshed every day.</p></div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 [&_.card]:text-navy-900">{data.specials.map(d => <DishCard key={d.dish_id} d={d} badge="Today's special" />)}</div>
        </section>
      )}

      {/* How it works */}
      <Section eyebrow="Simple" title="How Twiggy Genie works">
        <ol className="grid gap-4 md:grid-cols-4">
          {STEPS.map(([n, head, body]) => (
            <li key={n} className="card relative border-t-2 border-t-saffron pt-8">
              <span className="absolute -top-4 left-4 grid size-8 place-items-center rounded-full bg-navy-900 font-display text-sm font-semibold text-saffron">{n}</span>
              <h3 className="text-lg font-semibold">{head}</h3><p className="mt-1 text-sm text-navy-400">{body}</p>
            </li>
          ))}
        </ol>
      </Section>

      {/* Benefits */}
      <Section eyebrow="Why Twiggy Genie" title="Built to be trusted">
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {BENEFITS.map(([icon, head, body]) => (
            <li key={head} className="card card-hover flex gap-3"><span className="text-2xl" aria-hidden>{icon}</span><div><h3 className="text-lg font-semibold">{head}</h3><p className="text-sm text-navy-400">{body}</p></div></li>
          ))}
        </ul>
      </Section>

      {!user && (
        <section className="rounded-2xl border border-saffron/50 bg-white p-8 text-center">
          <h2 className="text-3xl font-semibold">Hungry? Genie is ready.</h2>
          <p className="mx-auto mt-2 max-w-lg text-navy-400">Create a free account, set your allergies once, and order in a sentence.</p>
          <Link to="/signup" className="btn mt-5">Create an account</Link>
        </section>
      )}
    </div>
  )
}
