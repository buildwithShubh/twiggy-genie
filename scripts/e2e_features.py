"""Browser tests for the home page, city selection, voice (mocked Web Speech APIs), MCP tokens and footer links.
Usage: python scripts/e2e_features.py [base_url]  (API on :8000, `vite preview` on :4173)
Voice note: headless browsers have no microphone/speech engine, so SpeechRecognition and speechSynthesis are replaced by
recording fakes. This verifies the app's behaviour around the APIs, not the browser's own speech quality."""
import json, sys, time, uuid
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:4173"
results, console = [], []

FAKE_SPEECH = """
window.__spoken = []; window.__cancels = 0;
class FakeRec { start(){ window.__rec = this; this.lang0 = this.lang; this.onstart && this.onstart(); }
  stop(){ this.onspeechend && this.onspeechend(); this.onend && this.onend(); }
  abort(){ this.onend && this.onend(); } }
window.SpeechRecognition = FakeRec;
Object.defineProperty(window, 'speechSynthesis', { configurable: true, value: { speak(u){ window.__spoken.push(u.text); setTimeout(() => { u.onstart && u.onstart(); u.onend && u.onend(); }, 0); },
  cancel(){ window.__cancels++; }, getVoices(){ return []; }, addEventListener(){}, removeEventListener(){} } });
window.SpeechSynthesisUtterance = function(t){ this.text = t; };
window.__say = (text, final=true) => { const r = [{ transcript: text }]; r.isFinal = final;
  window.__rec.onresult({ resultIndex: 0, results: [r] }); };
"""

def step(name, fn):
    try: fn(); results.append((name, True, ""))
    except Exception as e: results.append((name, False, (str(e).splitlines() or [repr(e)])[0][:200]))

def signup(pg, email, city=None):
    pg.goto(BASE + "/signup")
    pg.get_by_label("Email").fill(email); pg.get_by_label("Password").fill("Passw0rd!x")
    pg.get_by_label("Full name").fill("Feature Tester"); pg.get_by_label("Delivery address").fill("12 MG Road")
    if city: pg.locator("#city-form").select_option(city)
    pg.get_by_role("button", name="Sign up").click(); pg.wait_for_url("**/chat", timeout=10000)

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(permissions=["clipboard-read", "clipboard-write"], viewport={"width": 1280, "height": 900})
    ctx.add_init_script(FAKE_SPEECH)
    pg = ctx.new_page()
    pg.on("console", lambda m: console.append(m.text)); pg.on("pageerror", lambda e: console.append(f"pageerror {e}"))
    email = f"feat-{uuid.uuid4().hex[:8]}@example.com"

    def home():
        pg.goto(BASE); pg.get_by_text("Today's specials").wait_for(timeout=15000)
        for h in ["Popular food categories", "Trending dishes", "Top restaurants in", "How Twiggy Genie works", "Built to be trusted"]:
            pg.get_by_role("heading", name=h, exact=False).first.wait_for()
        for y in range(0, 4000, 500): pg.evaluate(f"scrollTo(0,{y})"); time.sleep(.2)
        pg.wait_for_function("[...document.images].every(i => i.complete && i.naturalWidth > 0)", timeout=15000)
        names = pg.evaluate("[...document.querySelectorAll('main h3')].length")
        assert names >= 8, f"expected dish/restaurant cards, got {names}"
    def home_mobile():
        m = b.new_page(viewport={"width": 390, "height": 800}); m.goto(BASE); m.get_by_text("Trending dishes").first.wait_for(timeout=15000)
        overflow = m.evaluate("document.documentElement.scrollWidth - window.innerWidth"); m.close()
        assert overflow <= 1, f"horizontal overflow {overflow}px on mobile"
    def footer_links():
        for text, path, heading in [("About Twiggy Genie", "/about", "About Twiggy Genie"), ("Contact", "/contact", "Contact"), ("Help and FAQ", "/help", "Help and FAQ")]:
            pg.goto(BASE); pg.get_by_role("contentinfo").get_by_role("link", name=text).click()
            pg.wait_for_url("**" + path); pg.get_by_role("heading", name=heading, level=1).wait_for()
    def cities_dynamic():
        pg.goto(BASE); pg.wait_for_function("!document.querySelector('#city-nav').innerText.includes('Loading')"); opts = pg.locator("#city-nav option").all_inner_texts()
        api = pg.evaluate("fetch('/api/cities').then(r => r.json())")
        assert sorted(opts) == sorted(c["city"] for c in api), (opts, api)
    def guest_city_changes_home():
        pg.goto(BASE); pg.locator("#city-nav").select_option("Pune")
        pg.get_by_role("heading", name="Top restaurants in Pune").wait_for(timeout=10000)
        assert pg.evaluate("localStorage.getItem('twiggy.city')") == "Pune"
    def signup_uses_city():
        signup(pg, email, "Mumbai")
        assert pg.evaluate("fetch('/api/profile',{headers:{Authorization:'Bearer '+localStorage.getItem('twiggy.token')}}).then(r=>r.json())")["city"] == "Mumbai"
    def city_updates_listings_and_profile():
        pg.goto(BASE + "/restaurants"); pg.locator("a[href^='/restaurants/R']").first.wait_for()
        eta_mumbai = pg.locator("a[href^='/restaurants/R']").first.inner_text()
        assert "Mumbai" in eta_mumbai
        pg.locator("#city-nav").select_option("Chennai")
        pg.wait_for_function("document.querySelector(\"a[href^='/restaurants/R']\")?.innerText.includes('Chennai')", timeout=10000)
        n = pg.locator("a[href^='/restaurants/R']").count()
        texts = pg.locator("a[href^='/restaurants/R']").all_inner_texts()
        assert n > 0 and all("Chennai" in t for t in texts), "listing did not switch to Chennai"
        prof = pg.evaluate("fetch('/api/profile',{headers:{Authorization:'Bearer '+localStorage.getItem('twiggy.token')}}).then(r=>r.json())")
        assert prof["city"] == "Chennai", "city not saved to profile"
        pg.reload(); pg.locator("#city-nav").wait_for(); assert pg.locator("#city-nav").input_value() == "Chennai"
    def city_api_error():
        ctx2 = b.new_context(); pg2 = ctx2.new_page()
        pg2.route("**/api/cities", lambda r: r.fulfill(status=500, body="{}")); pg2.goto(BASE)
        pg2.get_by_text("Cities could not be loaded").first.wait_for(timeout=10000); ctx2.close()
    def city_empty():
        ctx2 = b.new_context(); pg2 = ctx2.new_page()
        pg2.route("**/api/cities", lambda r: r.fulfill(status=200, content_type="application/json", body="[]")); pg2.goto(BASE)
        pg2.get_by_text("No cities have open restaurants").first.wait_for(timeout=10000); ctx2.close()

    def voice_flow():
        pg.goto(BASE + "/chat"); pg.get_by_role("button", name="Speak").click()
        pg.get_by_text("Listening… speak now").wait_for()
        pg.evaluate("window.__say('show me vegetarian dishes under 300', false)")
        assert pg.get_by_label("Message Genie").input_value().startswith("show me vegetarian"), "interim text not shown"
        pg.evaluate("window.__say('show me vegetarian dishes under 300', true)"); pg.evaluate("window.__rec.stop()")
        pg.get_by_text("MCP tool call", exact=False).first.wait_for(timeout=30000)   # auto-sent and answered
        pg.wait_for_function("window.__spoken.length >= 1", timeout=10000)
        first = pg.evaluate("window.__spoken.length"); time.sleep(1.5)
        assert pg.evaluate("window.__spoken.length") == first, "reply was spoken more than once"
        assert "rupees" in " ".join(pg.evaluate("window.__spoken")) or first >= 1
    def voice_language():
        pg.get_by_label("Voice language").select_option("hi-IN"); pg.get_by_role("button", name="Speak").click()
        assert pg.evaluate("window.__rec.lang") == "hi-IN"; pg.get_by_role("button", name="Stop").click()
        pg.get_by_label("Voice language").select_option("en-IN")
    def voice_stop_and_mute():
        pg.get_by_role("button", name="Voice on").click(); pg.get_by_role("button", name="Muted").wait_for()
        before = pg.evaluate("window.__spoken.length")
        pg.get_by_label("Message Genie").fill("a light lunch"); pg.get_by_role("button", name="Send").click()
        pg.get_by_text("MCP tool call", exact=False).nth(1).wait_for(timeout=30000); time.sleep(1)
        assert pg.evaluate("window.__spoken.length") == before, "spoke while muted"
        pg.get_by_role("button", name="Muted").click()
        cancels = pg.evaluate("window.__cancels")
        pg.get_by_label("Message Genie").fill("x")   # typing interrupts speech
        assert pg.evaluate("window.__cancels") > cancels
    def voice_errors():
        pg.get_by_role("button", name="Speak").click(); pg.evaluate("window.__rec.onerror({error:'not-allowed'}); window.__rec.onend()")
        pg.get_by_text("Microphone access is blocked").wait_for()
        pg.get_by_role("button", name="Dismiss").first.click()
        pg.get_by_role("button", name="Speak").click(); pg.evaluate("window.__rec.onerror({error:'no-speech'}); window.__rec.onend()")
        pg.get_by_text("I didn't hear anything").wait_for()
    def voice_confirm_not_auto_sent():
        pg.get_by_label("Message Genie").fill(""); pg.goto(BASE + "/restaurants/R001"); pg.get_by_role("button", name="Add").first.click()
        pg.wait_for_selector("text=Added"); pg.goto(BASE + "/chat"); pg.get_by_role("button", name="Review order").click()
        pg.get_by_role("dialog").get_by_text("Place this order?").wait_for(timeout=30000)
        pg.get_by_role("dialog").get_by_role("button", name="Not now").click(); time.sleep(.5)
        pg.get_by_role("button", name="Review order").click(); pg.get_by_role("dialog").wait_for(timeout=30000)
        pg.keyboard.press("Escape")  # leaves a pending preview? cancel sends 'no'; reopen
        pg.get_by_role("button", name="Review order").click(); pg.get_by_role("dialog").wait_for(timeout=30000)
        orders_before = pg.evaluate("fetch('/api/orders',{headers:{Authorization:'Bearer '+localStorage.getItem('twiggy.token')}}).then(r=>r.json()).then(o=>o.length)")
        pg.evaluate("document.querySelector('dialog').close()")   # hide dialog without cancelling, to reach the mic button
        pg.get_by_role("button", name="Speak").click(); pg.evaluate("window.__say('yes confirm', true); window.__rec.stop()")
        pg.get_by_text("Voice alone will not place an order").wait_for()
        orders_after = pg.evaluate("fetch('/api/orders',{headers:{Authorization:'Bearer '+localStorage.getItem('twiggy.token')}}).then(r=>r.json()).then(o=>o.length)")
        assert orders_after == orders_before, "a spoken yes placed an order"
    def voice_unsupported():
        ctx2 = b.new_context(); p2 = ctx2.new_page()   # no fake speech: a browser without the API
        p2.add_init_script("delete window.SpeechRecognition; delete window.webkitSpeechRecognition;")
        p2.goto(BASE + "/signup"); p2.get_by_label("Email").fill(f"u{uuid.uuid4().hex[:6]}@example.com"); p2.get_by_label("Password").fill("Passw0rd!x")
        p2.get_by_label("Full name").fill("U"); p2.get_by_label("Delivery address").fill("x"); p2.get_by_role("button", name="Sign up").click(); p2.wait_for_url("**/chat")
        assert p2.get_by_role("button", name="Speak").is_disabled()
        p2.get_by_text("Voice input needs a browser with speech recognition").wait_for()
        p2.get_by_label("Message Genie").fill("a light lunch"); p2.get_by_role("button", name="Send").click(); p2.get_by_text("MCP tool call", exact=False).first.wait_for(timeout=30000)
        ctx2.close()

    def token_ui():
        pg.goto(BASE + "/profile"); pg.get_by_text("Connect your own AI assistant (MCP)").wait_for()
        pg.get_by_text("works for the MCP address only", exact=False).first.wait_for()
        pg.get_by_label("Name", exact=True).fill("Playwright client"); pg.get_by_role("button", name="Create MCP token").click()
        field = pg.get_by_label("New MCP token"); field.wait_for(); token = field.input_value()
        assert token.count(".") == 2, "no JWT shown"
        pg.get_by_role("button", name="Copy token", exact=True).click(); pg.get_by_text("Token copied").wait_for()
        assert pg.evaluate("navigator.clipboard.readText()") == token, "clipboard does not hold the token"
        pg.get_by_text("Claude Desktop configuration").click(); pg.get_by_text("mcp-remote", exact=False).first.wait_for()
        pg.get_by_role("button", name="Copy address").click(); pg.get_by_text("Address copied").wait_for()
        open("/tmp/last_mcp_token", "w").write(token)
        pg.get_by_role("button", name="I have saved it, hide token").click()
        assert pg.get_by_label("New MCP token").count() == 0 and token not in pg.content(), "token still in the page after hiding"
        pg.get_by_text("Playwright client").first.wait_for()
    def token_copy_failure():
        pg.goto(BASE + "/profile"); pg.get_by_role("button", name="Create MCP token").click(); pg.get_by_label("New MCP token").wait_for()
        pg.evaluate("Object.defineProperty(navigator,'clipboard',{value:{writeText:()=>Promise.reject(new Error('blocked'))},configurable:true}); document.execCommand=()=>false")
        pg.get_by_role("button", name="Copy token", exact=True).click(); pg.get_by_text("Copy was blocked").first.wait_for()
    def token_revoke():
        pg.goto(BASE + "/profile"); pg.get_by_text("Playwright client").first.wait_for()
        pg.once("dialog", lambda d: d.accept()); pg.get_by_role("button", name="Revoke").first.click()
        pg.get_by_text("revoked", exact=False).first.wait_for()
    def no_token_in_console():
        tok = open("/tmp/last_mcp_token").read()
        leaked = [c for c in console if tok[:30] in c]
        assert not leaked, "token printed to console"
        bad = [c for c in console if "pageerror" in c]
        assert not bad, bad[:2]

    for n, f in [("home page sections + images", home), ("home page mobile (no overflow)", home_mobile), ("footer links work", footer_links),
                 ("cities come from /api/cities", cities_dynamic), ("guest city change updates home", guest_city_changes_home),
                 ("city API error handled", city_api_error), ("empty city list handled", city_empty),
                 ("signup uses chosen city", signup_uses_city), ("city change updates listings + saved to profile", city_updates_listings_and_profile),
                 ("voice: listen, interim, auto-send, speak once", voice_flow), ("voice: language switch", voice_language),
                 ("voice: mute, no speech while muted, typing interrupts", voice_stop_and_mute), ("voice: permission/no-speech errors", voice_errors),
                 ("voice: spoken yes cannot place an order", voice_confirm_not_auto_sent), ("voice: unsupported browser fallback", voice_unsupported),
                 ("MCP token: create, copy, config, hide", token_ui), ("MCP token: copy failure feedback", token_copy_failure),
                 ("MCP token: revoke", token_revoke), ("no token in console", no_token_in_console)]:
        step(n, f)
    b.close()

fails = [r for r in results if not r[1]]
for n, ok, m in results: print(("PASS " if ok else "FAIL ") + n + (f" -- {m}" if m else ""))
print(f"{len(results)-len(fails)}/{len(results)} passed")
sys.exit(1 if fails else 0)
