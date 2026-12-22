import { Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { Logo } from '../components/Layout'
import { DishArt } from '../components/ui'

const promises = [
  ['Your allergies are a hard rule', 'Unsafe dishes are blocked by the server, whoever asks: you, Genie or another assistant.'],
  ['Nothing is ordered by surprise', 'Every order needs your yes to a preview that shows the exact items and total.'],
  ['Works from your own assistant', 'The same eight tools are available over MCP to Claude Desktop, Cursor and others.'],
]

export default function Landing() {
  const { user } = useAuth()
  return (
    <div className="space-y-8">
      <section className="relative overflow-hidden rounded-xl border-b-4 border-saffron bg-navy-900 px-6 py-16 text-white md:px-14">
        <Logo light full className="mb-8" />
        <h1 className="max-w-2xl text-4xl font-semibold leading-tight md:text-6xl">Say what you're craving.<br /><span className="italic text-saffron">Genie does the rest.</span></h1>
        <p className="mt-4 max-w-xl text-navy-200">“Something spicy and vegetarian under ₹300, within 30 minutes. No peanuts.”</p>
        <div className="mt-8 flex flex-wrap gap-3">
          <Link to={user ? '/chat' : '/signup'} className="rounded-md bg-saffron px-6 py-3 text-sm font-semibold tracking-wide text-navy-900 hover:brightness-110">{user ? 'Ask Genie' : 'Create an account'}</Link>
          <Link to={user ? '/restaurants' : '/login'} className="rounded-md border border-navy-400 px-6 py-3 text-sm font-semibold tracking-wide hover:border-white">{user ? 'Browse restaurants' : 'I have an account'}</Link>
        </div>
        <div className="pointer-events-none absolute -right-6 bottom-6 hidden gap-4 lg:flex">
          {['Masala Dosa', 'Veg Dum Biryani', 'Gulab Jamun'].map((n, i) => <DishArt key={n} name={n} className={`size-32 ${i % 2 ? '-rotate-6' : 'rotate-6'}`} />)}
        </div>
      </section>
      <section className="grid gap-4 md:grid-cols-3">
        {promises.map(([head, body]) => <div key={head} className="card border-t-2 border-t-saffron p-6"><h2 className="text-xl font-semibold">{head}</h2><p className="mt-1 text-sm text-navy-400">{body}</p></div>)}
      </section>
    </div>
  )
}
