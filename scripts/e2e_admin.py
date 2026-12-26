"""Browser test of the admin panel, role separation and layouts. Usage: python scripts/e2e_admin.py [base_url]
Needs the API on :8000 started with ADMIN_EMAIL/ADMIN_PASSWORD, and vite preview on :4173.
Admin credentials come from the env vars E2E_ADMIN_EMAIL / E2E_ADMIN_PASSWORD (never hardcoded)."""
import os, sys, time, uuid
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:4173"
AE, AP = os.environ["E2E_ADMIN_EMAIL"], os.environ["E2E_ADMIN_PASSWORD"]
SHOTS = os.environ.get("E2E_SHOTS", "/home/claude/shots"); os.makedirs(SHOTS, exist_ok=True)
results, errors = [], []
import httpx
_login = httpx.post(BASE + "/api/admin/login", json={"email": AE, "password": AP}, timeout=30)
assert _login.status_code == 200, "admin login failed"
ADMIN_TOKEN = _login.json()["token"]

def step(name, fn):
    try: fn(); results.append((name, True, ""))
    except Exception as e: results.append((name, False, (str(e).splitlines() or [repr(e)])[0][:200]))

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1440, "height": 900}); pg = ctx.new_page()
    pg.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    pg.on("console", lambda m: errors.append(f"console: {m.text}") if m.type == "error" and "401" not in m.text and "403" not in m.text else None)
    pg.on("response", lambda r: errors.append(f"{r.status} {r.url}") if r.status >= 500 else None)
    email = f"e2e-{uuid.uuid4().hex[:8]}@example.com"
    secret = {}

    def customer_flow():
        pg.goto(BASE + "/signup")
        pg.get_by_label("Email").fill(email); pg.get_by_label("Password").fill("Passw0rd!xyz")
        pg.get_by_label("Full name").fill("Browser Customer"); pg.get_by_label("Delivery address").fill("12 MG Road")
        pg.get_by_role("button", name="Sign up").click(); pg.wait_for_url("**/chat", timeout=10000)
    def customer_no_admin():
        pg.goto(BASE + "/admin"); pg.wait_for_url("**/admin/login")  # customer session grants nothing
        assert pg.get_by_role("heading", name="Administrator sign in").count() == 1
    def profile_no_mcp():
        pg.goto(BASE + "/profile"); pg.get_by_role("button", name="Save preferences").wait_for()
        body = pg.inner_text("body")
        assert "MCP" not in body and "token" not in body.lower(), "MCP/token text visible to customer"
        assert pg.get_by_text("Create MCP token").count() == 0
        pg.get_by_label("Full name", exact=True).fill("Browser Customer Two")
        pg.get_by_role("button", name="Save preferences").click()
        pg.get_by_text("Preferences saved").first.wait_for()
        pg.screenshot(path=f"{SHOTS}/profile.png", full_page=True)
    def customer_api_blocked():
        t = pg.evaluate("localStorage.getItem('twiggy.token')")
        r = pg.request.get(BASE + "/api/admin/overview", headers={"Authorization": f"Bearer {t}"}); assert r.status == 403, r.status
        r = pg.request.get(BASE + "/api/admin/mcp", headers={"Authorization": f"Bearer {t}"}); assert r.status == 403, r.status
        r = pg.request.get(BASE + "/api/mcp-tokens", headers={"Authorization": f"Bearer {t}"}); assert r.status in (404, 405), r.status
        pg.evaluate("localStorage.clear()")
    def bad_login():
        pg.goto(BASE + "/admin/login"); pg.get_by_label("Email").fill(AE); pg.get_by_label("Password").fill("definitely-wrong")
        pg.get_by_role("button", name="Sign in to admin").click(); pg.get_by_text("Wrong email or password").wait_for()
    def customer_cannot_admin_login():
        pg.goto(BASE + "/admin/login"); pg.get_by_label("Email").fill(email); pg.get_by_label("Password").fill("Passw0rd!xyz")
        pg.get_by_role("button", name="Sign in to admin").click(); pg.get_by_text("Wrong email or password").wait_for()
    def admin_login():
        pg.goto(BASE + "/admin/login"); pg.get_by_label("Email").fill(AE); pg.get_by_label("Password").fill(AP)
        pg.get_by_role("button", name="Sign in to admin").click(); pg.wait_for_url("**/admin"); pg.get_by_role("heading", name="Dashboard").wait_for()
    def sidebar():
        for n in ["Dashboard", "Orders", "Restaurants", "Dishes", "Customers", "MCP Management", "Analytics", "Settings", "Logout"]:
            assert pg.get_by_role("navigation", name="Admin").get_by_text(n, exact=True).count() + pg.get_by_role("button", name=n).count() >= 1, n
    def dashboard_numbers():
        pg.get_by_text("Total orders").first.wait_for(); pg.get_by_text("Recent orders").wait_for(); pg.wait_for_timeout(600)
        pg.screenshot(path=f"{SHOTS}/admin_dashboard.png", full_page=True)
    def nav_pages():
        for label, h in [("Orders", "Orders"), ("Restaurants", "Restaurants"), ("Dishes", "Dishes"), ("Customers", "Customers"), ("Analytics", "Analytics"), ("Settings", "Settings"), ("MCP Management", "MCP Management")]:
            pg.get_by_role("navigation", name="Admin").get_by_text(label, exact=True).click()
            pg.get_by_role("heading", name=h, exact=True).first.wait_for(); pg.wait_for_timeout(500)
            pg.screenshot(path=f"{SHOTS}/admin_{label.split()[0].lower()}.png", full_page=True)
    def customers_search():
        pg.get_by_role("navigation", name="Admin").get_by_text("Customers", exact=True).click()
        pg.get_by_label("Search customers").fill("Browser Customer Two"); pg.get_by_text(email).first.wait_for()
        pg.get_by_role("button", name="View Browser Customer Two").first.click(); pg.get_by_text("Order history").wait_for()
        pg.keyboard.press("Escape")
    def mcp_create_revoke():
        pg.get_by_role("navigation", name="Admin").get_by_text("MCP Management", exact=True).click()
        pg.get_by_role("button", name="+ Generate token").click()
        pg.get_by_label("Find customer").fill(email); pg.wait_for_timeout(700)
        pg.get_by_label("Customer account").select_option(index=1)
        pg.get_by_role("dialog").get_by_role("button", name="Generate token").click()
        box = pg.get_by_label("New MCP token"); box.wait_for(); tok = box.input_value(); assert tok.count(".") == 2; secret["t"] = tok
        pg.get_by_role("button", name="I have saved it, close").click()
        assert tok not in pg.inner_text("body"), "token still visible after close"
        pg.reload(); pg.get_by_text("Claude Desktop").first.wait_for(); assert tok not in pg.content(), "secret visible after reload"
        pg.get_by_role("button", name="Revoke").first.click(); pg.get_by_role("button", name="Revoke token").click()
        pg.get_by_text("revoked", exact=False).first.wait_for()
    def logout_blocks():
        pg.get_by_role("button", name="Logout").first.click(); pg.wait_for_url("**/admin/login")
        pg.goto(BASE + "/admin/orders"); pg.wait_for_url("**/admin/login")

    for name, fn in [("customer signup", customer_flow), ("customer redirected from /admin", customer_no_admin), ("profile has no MCP + saves", profile_no_mcp),
                     ("customer API blocked from admin/mcp", customer_api_blocked), ("admin wrong password", bad_login),
                     ("customer creds rejected by admin login", customer_cannot_admin_login), ("admin login", admin_login), ("sidebar items", sidebar),
                     ("dashboard", dashboard_numbers), ("all admin pages", nav_pages), ("customer search/detail", customers_search),
                     ("MCP token create/hide/revoke", mcp_create_revoke), ("logout then guarded", logout_blocks)]:
        step(name, fn)

    # layout checks: no horizontal overflow at desktop and mobile widths, admin and customer pages
    def overflow(width, path, login):
        c = b.new_context(viewport={"width": width, "height": 900}); q = c.new_page()
        if login == "admin":
            q.add_init_script(f"localStorage.setItem('twiggy.admin_token', '{ADMIN_TOKEN}')")
        elif login == "customer":
            q.goto(BASE + "/login"); q.get_by_label("Email").fill(email); q.get_by_label("Password").fill("Passw0rd!xyz")
            q.get_by_role("button", name="Log in").click(); q.wait_for_url("**/chat")
        q.goto(BASE + path); q.wait_for_load_state("networkidle"); q.wait_for_timeout(700)
        q.screenshot(path=f"{SHOTS}/w{width}_{path.strip('/').replace('/', '_') or 'home'}.png")
        over = q.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        c.close(); assert over <= 1, f"{path} at {width}px overflows by {over}px"
    for w in (1366, 1440, 1600, 1920, 768, 390):
        for path, who in [("/admin", "admin"), ("/admin/orders", "admin"), ("/admin/analytics", "admin"), ("/admin/mcp", "admin"), ("/profile", "customer"), ("/restaurants", "customer"), ("/", None)]:
            step(f"no overflow {w}px {path}", lambda w=w, path=path, who=who: overflow(w, path, who))
    b.close()

for n, ok, msg in results: print(("PASS " if ok else "FAIL ") + n + (f"  -> {msg}" if msg else ""))
print(f"\n{sum(ok for _, ok, _ in results)}/{len(results)} passed; browser errors: {errors or 'none'}")
sys.exit(0 if all(ok for _, ok, _ in results) and not errors else 1)
