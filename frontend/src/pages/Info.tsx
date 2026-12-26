import { Link } from 'react-router-dom'

const email = import.meta.env.VITE_CONTACT_EMAIL as string | undefined

function Page({ title, intro, children }: { title: string; intro: string; children: React.ReactNode }) {
  return (
    <article className="mx-auto max-w-3xl space-y-6 animate-rise">
      <header><p className="eyebrow">Twiggy Genie</p><h1 className="text-4xl font-semibold">{title}</h1><p className="mt-2 text-navy-400">{intro}</p></header>
      {children}
    </article>
  )
}

export function About() {
  return (
    <Page title="About Twiggy Genie" intro="Food ordering that starts with a sentence instead of a search box.">
      <section className="card space-y-3 leading-relaxed">
        <p>Twiggy Genie lets you say what you want, such as “something spicy and vegetarian under ₹300, no peanuts”, and finds dishes that actually fit. The same ordering tools are available to other AI assistants through the Model Context Protocol (MCP).</p>
        <p>Safety is enforced by the server, not by the chatbot. Allergies, diet, budget and the ₹2,000 high-value limit are checked on every request, and an order can only be placed after you have seen an exact preview and confirmed it.</p>
        <p>This is a demonstration project. The menu is a fixed catalogue of 120 restaurants and 3,000 dishes across six cities, orders are simulated, and food photos are AI-generated illustrations rather than pictures of real dishes.</p>
      </section>
      <Link to="/" className="btn">Back to home</Link>
    </Page>
  )
}

const FAQ: [string, string][] = [
  ['How do I order?', 'Open Ask Genie and describe what you want, or browse Restaurants and press Add. Review your cart, check the preview and confirm. Nothing is ordered until you confirm.'],
  ['Can I talk to Genie?', 'Yes. In Ask Genie tap Speak, allow the microphone, and talk in English, Hinglish or Hindi. Genie can read replies aloud; use Mute or Stop speaking at any time. Voice needs a browser with speech recognition, such as Chrome or Edge.'],
  ['How are my allergies handled?', 'Set them in your profile. Dishes that contain them, or whose allergen information is missing, are blocked on the server, whoever asks.'],
  ['What is the budget limit?', 'Set a default budget in your profile or mention one in chat. Going over it, or ordering more than ₹2,000, needs your explicit approval at the preview step.'],
  ['How do I change my city?', 'Use the city menu in the top bar. Restaurant lists and delivery estimates update, and the choice is saved to your profile.'],
  ['How do I connect Claude or another assistant?', 'External assistants connect through the MCP address using an access token issued by a Twiggy Genie administrator for your account. Ask the administrator for one; it expires and can be revoked at any time, and it never bypasses your allergy, budget or confirmation rules.'],
  ['Where is my order?', 'Open Orders to see live status. You can cancel while the order is still being prepared.'],
]

export function Help() {
  return (
    <Page title="Help and FAQ" intro="Quick answers about ordering, voice, safety and connecting assistants.">
      <div className="space-y-3">
        {FAQ.map(([q, a]) => (
          <details key={q} className="card group">
            <summary className="cursor-pointer font-display text-lg font-semibold">{q}</summary>
            <p className="mt-2 text-navy-600">{a}</p>
          </details>
        ))}
      </div>
      <p className="text-sm text-navy-400">Still stuck? See <Link className="underline" to="/contact">Contact</Link>.</p>
    </Page>
  )
}

export function Contact() {
  return (
    <Page title="Contact" intro="The fastest help is inside the app.">
      <section className="card space-y-3">
        <p>Ask Genie anything about your order, or open the <Link className="underline" to="/help">Help and FAQ</Link>.</p>
        {email
          ? <p>For anything else, email <a className="font-semibold underline" href={`mailto:${email}`}>{email}</a>.</p>
          : <p className="text-sm text-navy-400">This demo has no support inbox configured. Whoever deploys it can set <code>VITE_CONTACT_EMAIL</code> to show one here.</p>}
      </section>
      <Link to="/chat" className="btn">Ask Genie</Link>
    </Page>
  )
}
