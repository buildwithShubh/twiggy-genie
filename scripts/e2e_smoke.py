"""Browser smoke test: drives the built UI (vite preview) against a running API.
Usage: python scripts/e2e_smoke.py [base_url]   (default http://127.0.0.1:4173)
Requires: backend on :8000, `npm run build` done, `npx vite preview` running."""
import sys, time, uuid
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:4173"
results, errors = [], []

def step(name, fn):
    try: fn(); results.append((name, True, ""))
    except Exception as e: results.append((name, False, (str(e).splitlines() or [repr(e)])[0][:160]))

with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page()
    pg.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    pg.on("response", lambda r: errors.append(f"{r.status} {r.url}") if r.status >= 500 and "/api/" in r.url else None)
    email = f"e2e-{uuid.uuid4().hex[:8]}@example.com"

    def landing(): pg.goto(BASE); pg.get_by_text("Create an account").first.wait_for()
    def signup():
        pg.goto(BASE + "/signup")
        pg.get_by_label("Email").fill(email); pg.get_by_label("Password").fill("Passw0rd!x")
        pg.get_by_label("Full name").fill("E2E Tester"); pg.get_by_label("Delivery address").fill("12 MG Road")
        pg.get_by_role("button", name="Sign up").click(); pg.wait_for_url("**/chat", timeout=10000)
    def chat():
        pg.get_by_label("Message Genie").fill("show me vegetarian options under 300")
        pg.get_by_role("button", name="Send").click()
        pg.get_by_text("MCP tool calls", exact=False).first.wait_for(timeout=30000); pg.get_by_role("button", name="Add").first.wait_for()
    def restaurants():
        pg.goto(BASE + "/restaurants"); pg.locator("a[href^='/restaurants/R']").first.wait_for()
        pg.get_by_role("button", name="Search").click(); pg.locator("a[href^='/restaurants/R']").first.wait_for()
    def menu_add():
        pg.locator("a[href^='/restaurants/R']").first.click(); pg.get_by_role("button", name="Add").first.wait_for()
        n = pg.get_by_role("button", name="Add").count(); assert n > 0
        for i in range(n):
            btn = pg.get_by_role("button", name="Add").nth(i)
            if btn.is_enabled(): btn.click(); break
        else: raise AssertionError("no enabled Add button")
        time.sleep(1)
    def images():
        bad = []
        pg.on("response", lambda r: bad.append(f"{r.status} {r.url}") if "/dishes/" in r.url and r.status >= 400 else None)
        def loaded():  # every <img> must be decoded and non-empty
            pg.wait_for_function("[...document.images].every(i => i.complete && i.naturalWidth > 0)", timeout=15000)
            return pg.evaluate("[...document.images].filter(i => i.naturalWidth === 0).map(i => i.src)")
        pg.goto(BASE + "/restaurants"); pg.locator("a[href^='/restaurants/R'] img").first.wait_for()
        broken = loaded(); n1 = pg.locator("img[src^='/dishes/']").count()
        pg.locator("a[href^='/restaurants/R']").first.click(); pg.wait_for_url("**/restaurants/R*"); pg.locator("img[src^='/dishes/']").first.wait_for()
        broken += loaded(); n2 = pg.locator("img[src^='/dishes/']").count()
        pg.goto(BASE + "/"); pg.locator("img[src^='/dishes/']").first.wait_for(); broken += loaded()
        assert n1 > 0 and n2 > 0, f"no local images shown (restaurants={n1}, menu={n2})"
        assert not broken and not bad, f"broken images: {broken} {bad}"
        print(f"  images ok: restaurants page {n1}, menu page {n2}")
    def cart():
        pg.goto(BASE + "/cart"); pg.get_by_role("button", name="One more", exact=False).first.click(); time.sleep(.8)
        pg.get_by_role("button", name="One fewer", exact=False).first.click(); time.sleep(.8)
        assert pg.get_by_text("Your cart is empty").count() == 0
    def preview_place():
        pg.get_by_role("link", name="Review order").first.click(); pg.wait_for_url("**/preview")
        cb = pg.get_by_role("checkbox")
        for i in range(cb.count()): cb.nth(i).check()
        pg.get_by_role("button", name="Place order", exact=False).click(); pg.wait_for_url("**/orders/**", timeout=15000)
    def tracking_cancel():
        pg.once("dialog", lambda d: d.accept())
        pg.get_by_role("button", name="Cancel order").click(); pg.wait_for_selector("text=/cancel/i", timeout=10000)
    def orders(): pg.goto(BASE + "/orders"); pg.locator("a[href^='/orders/']").first.wait_for()
    def profile():
        pg.goto(BASE + "/profile"); pg.get_by_label("Full name", exact=True).fill("E2E Tester Two"); pg.get_by_role("button", name="Save preferences").click(); pg.get_by_text("Preferences saved").first.wait_for()
        body = pg.inner_text("body"); assert "MCP" not in body and "token" not in body.lower(), "customers must not see MCP token UI"
    def empty_cart():
        pg.goto(BASE + "/cart"); pg.get_by_text("Your cart is empty").wait_for()
    def notfound(): pg.goto(BASE + "/nope"); pg.get_by_text("Page not found").wait_for()
    def logout():
        pg.get_by_role("button", name="Log out", exact=False).first.click(); pg.get_by_role("link", name="Log in", exact=False).first.wait_for(timeout=8000)
    def login():
        pg.goto(BASE + "/login"); pg.get_by_label("Email").fill(email); pg.get_by_label("Password").fill("Passw0rd!x")
        pg.get_by_role("button", name="Log in").click(); pg.wait_for_url("**/chat", timeout=10000)
    def guard():
        pg.evaluate("localStorage.clear()"); pg.goto(BASE + "/orders"); pg.wait_for_url("**/login")

    for n, f in [("landing", landing), ("signup", signup), ("chat query", chat), ("restaurants list+search", restaurants),
                 ("menu add-to-cart", menu_add), ("local food images load", images), ("cart +/-", cart), ("preview + place order", preview_place),
                 ("tracking + cancel", tracking_cancel), ("orders list", orders), ("profile save, no MCP UI", profile),
                 ("empty-cart page", empty_cart), ("404 page", notfound), ("logout", logout), ("login", login), ("auth guard", guard)]:
        step(n, f)
    b.close()

fails = [r for r in results if not r[1]]
for n, ok, m in results: print(("PASS " if ok else "FAIL ") + n + (f" -- {m}" if m else ""))
print("JS/5xx errors:", errors or "none")
print(f"{len(results)-len(fails)}/{len(results)} passed")
sys.exit(1 if fails or errors else 0)
