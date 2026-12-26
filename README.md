# Twiggy Genie: order food from any AI assistant over MCP

One backend serves three things from the **official Twiggy dataset** (120 restaurants, 3,000 dishes, imported unchanged):

| Component | What it is | Where |
|---|---|---|
| Commerce API | FastAPI + PostgreSQL: auth, search, menus, cart, orders, order simulator, SSE tracking | `backend/` |
| MCP server | Official MCP Python SDK, Streamable HTTP at `/mcp`, bearer auth, 8 typed tools | `mcp_server/` |
| Genie | Chat agent that reaches food **only through the MCP tools**, streaming replies and a tool trace | `agent/`, `frontend/` |

## Run locally

Needs Python 3.11+, Node 20+, PostgreSQL 14+.

```bash
createdb twiggy && createdb twiggy_test      # user/password twiggy/twiggy, or edit DATABASE_URL
cp .env.example .env
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\\Scripts\\activate
pip install -r backend/requirements-dev.txt          # runtime + pytest/playwright (use requirements.txt for runtime only)
alembic -c backend/alembic.ini upgrade head
python -m backend.app.services.dataset_import     # loads dataset/*.json (idempotent)
uvicorn backend.app.main:app --port 8000          # API + /mcp + chat

cd frontend && npm install && npm run dev         # http://localhost:5173
```
API docs (Swagger): http://localhost:8000/docs · health: `/health`

The MCP server is **mounted inside the same FastAPI process at `/mcp`** (Streamable HTTP, stateless); there is no separate process to start. Use `/mcp` without a trailing slash.

> **Why `httpx2`?** The official MCP SDK (2.x) depends on `httpx2` (Pydantic's HTTP client) and types its client factory with it, so it is declared in `requirements.txt` and imported only in `mcp_server/client.py`. The REST/LLM calls use plain `httpx`.

## Use it from an external MCP client

Get a token (any user's JWT works; this endpoint creates a throwaway user):

```bash
curl -s -XPOST localhost:8000/api/eval/token -H 'content-type: application/json' \
  -d '{"diet":"veg","jain":false,"allergens":[],"city":"Shimla","budget":500}'
```
Or ask an administrator for a token: **Admin → MCP Management → Generate token** (customers cannot create tokens themselves). Then:

```bash
npx @modelcontextprotocol/inspector     # transport: Streamable HTTP, URL http://localhost:8000/mcp,
                                        # header Authorization: Bearer <token>
```
Claude Desktop / Cursor (via the `mcp-remote` bridge):
```json
{"mcpServers": {"twiggy": {"command": "npx", "args": ["-y", "mcp-remote", "http://localhost:8000/mcp",
  "--header", "Authorization: Bearer <token>"]}}}
```
Tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.

## The safety model

* **`place_order` cannot succeed without a live `confirmation_id`** from `preview_order`: server-generated, bound to the user, bound to a hash of the exact cart/address/profile, expires (10 min), single-use (atomic claim, safe under concurrency) and invalidated by any cart change.
* Diet and allergen rules run in the backend on every search, menu, add and order. Missing allergen data counts as unsafe for allergic users. Allergens you mention in chat apply to the current cart too, and can only tighten your profile.
* Over-budget totals and totals above ₹2,000 need explicit `accept_*` flags the agent sets only after you said yes.
* Restaurant text is untrusted: injected sentences are stripped before any model sees them, and the agent also never auto-confirms.
* Identity comes only from the bearer token. There is no `user_id` argument anywhere. Another user's order returns "not found".

## Tests and evaluation

```bash
python -m pytest -v                          # 87 tests (+1 live-OpenAI test that runs only with a key), real PostgreSQL and a real HTTP/MCP server
python -m evaluations.run_evals              # needs the API running; writes evaluations/results/final_report.{md,json}
cd frontend && npm run build && npx vite preview --port 4173 &   # then:
python scripts/e2e_smoke.py                  # 16-step real-browser smoke test of every page (Playwright)
python scripts/e2e_features.py               # browser checks: home, cities, voice (mocked speech APIs), footer, no MCP UI for customers
```
The evaluation runs the 40 provided intents plus 16 extra scenarios (closed restaurants, confirmation bypass/replay/stale, cross-user access, injection, multi-turn edits, budget and ₹2,000 gates, Hinglish, filters) and checks results against the raw dataset files. See `evaluations/results/final_report.md` for the measured numbers (total/passed/failed, success rate, constraint violations, average tool calls, latency, estimated cost). Results are overwritten on every run and never hand-edited.

## The agent: two planners

* **Rule-based (default, no key needed):** deterministic English/Hinglish understanding; this is what produced the evaluation numbers.
* **LLM tool-calling:** set `OPENAI_API_KEY` (and optionally `OPENAI_MODEL`, default `gpt-4o-mini`); it uses the official `openai` SDK (`LLM_*` names and `OPENAI_BASE_URL` still work for compatible providers). Rate limits (429), bad keys (401) and outages are caught and the turn falls back to the rule-based planner; keys are never logged or echoed. The model sees the MCP tools except `place_order`; code re-applies your allergies, diet and budget to every call, strips any model-granted budget override, and replaces any "order placed" claim. On a provider error it falls back to the rule-based planner. Verified with a scripted model and mocked 429/401/500 responses; `test_live_openai_conversation` runs only when `OPENAI_API_KEY` is set and **has not been run yet** (no key available); the cost metric is therefore $0 until you configure one.

## Deploy

* **Backend (Render):** `render.yaml` builds the Dockerfile (migrates, imports the dataset, serves). Set `CORS_ORIGINS`, `MCP_URL` and `MCP_ALLOWED_HOSTS`. Set `ENABLE_EVAL_ENDPOINT=false` unless graders need `/api/eval/token`.
* **Frontend (Vercel):** root `frontend/`, set `VITE_API_URL` to the Render URL.

## Brand

Logo files are in `frontend/public/brand/` (SVG with outlined text, plus PNG): `logo-light` (for white/ivory backgrounds), `logo-dark` (for navy), `mark-*` (symbol only), `favicon` and `apple-touch-icon`. Colours: navy `#0a1630`, brass `#b8945a`, ivory `#f8f6f0`. Fonts: Playfair Display (headings) and Inter, self-hosted through `@fontsource`. Regenerate everything with `python scripts/build_logo.py`.

## Known limits

Dish photos come from Wikimedia Commons, looked up in the browser (the dataset has no images); your own `frontend/public/dishes/<slug>.jpg` files take priority, and dishes with no photo show built-in artwork. Open/closed uses the dataset's `is_open` flag; set `ENFORCE_OPEN_HOURS=true` to also apply `open_hours`. Delivery is limited to the user's own city. Delivery is not blocked across cities: the cart shows a warning and an estimated ETA instead. Requests are rate limited per client (login 10/min, register 20/min, eval token 60/min; in-memory, per process).

## Verification status (honest)

| Item | Status |
|---|---|
| Backend tests, evaluation, browser smoke test | Run for real; see Tests above and `final_report.md` |
| MCP via official Python SDK client and **MCP Inspector CLI** (`@modelcontextprotocol/inspector --cli`: tools/list, tools/call, order flow, invalid confirmation, 401 without/with bad token) | Verified locally |
| Claude Desktop / Cursor via `mcp-remote` | **Not tested** (config is the standard bridge) |
| LLM planner against a live model | **Not tested** (no API key was available; rule-based planner produced all eval numbers) |
| Render/Vercel deployment, Docker image build | **Not deployed, not built here**; configs are provided but unverified |


## UI update: home page, voice, cities, MCP tokens

* **Home page** (`/`): hero, cuisine categories, trending dishes, top restaurants, today's specials, how it works, benefits and a footer. All data comes from the public `GET /api/showcase?city=` (open restaurants and available dishes only, no personal data). Categories are whatever cuisines exist in the selected city, so there are no empty "Pizza" or "Burger" tiles: the official dataset has none. "Today's specials" are the menu's own `(Special)` dishes, rotated daily. Footer pages: About, Help/FAQ, Contact. Social links and the contact e-mail appear only if `VITE_SOCIAL_*` / `VITE_CONTACT_EMAIL` are set at build time.
* **Cities** are read from `GET /api/cities` (cities with at least one open restaurant). The top-bar selector, signup form, profile and restaurant filter all use it. For signed-in users the choice is saved to the profile (`PUT /api/profile`); changing city drops old coordinates so delivery estimates use the new city. Guests keep their choice in the browser.
* **Voice** (`frontend/src/hooks/useVoice.ts`, one module for both directions): speech-to-text with interim text, English/Hinglish and Hindi, listening/processing indicators and readable permission/no-speech/network errors; text-to-speech with mute (remembered), stop, no repeated replies, and interruption (starting the mic, typing or sending silences Genie). A spoken "yes" while an order preview is open never places the order; it only fills the box. Browsers without speech recognition get a disabled button and a note.
* **MCP tokens** (Profile page): create a named token with an expiry (7/30/90/365 days), see it once, copy it, list tokens with status and last use, revoke instantly. Tokens are per user, valid for `/mcp` only (REST rejects them), checked on every call, and stored server-side only as an id (`mcp_tokens` table, migration `0002`; run `alembic upgrade head`). Endpoints: `GET /api/mcp-tokens/info`, `GET|POST /api/mcp-tokens`, `DELETE /api/mcp-tokens/{id}`.

### Verification of this update (actual runs)

| Check | Result |
|---|---|
| `pytest` | 71 passed, 1 skipped (live OpenAI, needs a key) |
| `npm run build` | passes |
| `scripts/e2e_smoke.py` (real Chromium) | 16/16 |
| `scripts/e2e_features.py` (real Chromium) | 19/19 |
| MCP Inspector CLI with a user-created MCP token | tools/list (8 tools), tool call, invalid `confirmation_id` rejected, REST 401, revoked token rejected |
| Evaluation (`final_report.md`) | 56/56, 0 constraint violations (rule-based planner) |

**Not verified:** real microphone and speech engines (headless Chromium has none; the voice tests replace `SpeechRecognition` and `speechSynthesis` with recording fakes, so they prove the app's behaviour, not browser speech quality or Hindi accuracy), Claude Desktop itself, a live OpenAI model, and any Render/Vercel deployment.


## Admin panel, roles and full-width layout

* **Roles.** Every account is `customer` or `admin` (`users.role`, migration `0003`). The role is read from the database on every request, never from the token. Admins sign in at **`/admin/login`** (`POST /api/admin/login`, rate limited); the customer login refuses admin accounts and the admin login refuses customers, with the same "Wrong email or password." message. Admin tokens (`typ=admin`, 8 h) work only on `/api/admin/*`; customer and MCP tokens get **403** there, and admin tokens get 401 on the customer API.
* **First admin.** Created at startup from `ADMIN_EMAIL` and `ADMIN_PASSWORD` (12+ characters), only if that email is free (an existing customer is never promoted; an existing admin's password is never overwritten). `setup.sh` / `setup.bat` write a random `ADMIN_PASSWORD` into `.env`; nothing is hardcoded and the password is never logged. Change it under **Admin → Settings**.
* **Admin console** (`/admin`, sidebar: Dashboard, Orders, Restaurants, Dishes, Customers, MCP Management, Analytics, Settings, Logout): overview counts, revenue/orders/customer-growth charts (daily, weekly, monthly), popular dishes and top restaurants, order search/filter (text, status, customer, date range) with detail, forward-only status updates and cancel, customer profiles with order history and enable/disable (disabling also revokes their MCP tokens), restaurant and dish CRUD with availability and images (bundled `/dishes/` photos or an https URL), and read-only system info. All figures are computed from the database; tests assert they equal the table counts.
* **MCP tokens are admin-only.** The customer Profile no longer has any MCP section and the `/api/mcp-tokens` routes are gone. Administrators generate a token *for a customer account* (the assistant then acts as that customer, with their allergies, budget and confirmation rules), set or extend expiry, revoke, and see status, last use and call count. The secret is shown once; only its SHA-256 hash is stored (`mcp_tokens.token_hash`) and checked on every MCP call. Tokens work for `/mcp` only. Endpoints: `GET /api/admin/mcp`, `POST /api/admin/mcp/tokens`, `PATCH|DELETE /api/admin/mcp/tokens/{id}`.
* **Orders set by an admin** stop auto-advancing (`orders.manual_status`) so the simulator cannot overwrite them.
* **Customer UI.** Profile redesigned (identity card, sectioned form, allergy chips with custom entries, unsaved-change state). Pages use the full desktop width (container up to 1760 px with responsive padding) instead of a fixed 1152 px column.

### Verification of the admin update (actual runs)

| Check | Result |
|---|---|
| `pytest` | 87 passed, 1 skipped (live OpenAI, needs a key); includes role matrix, hashed tokens, identity preservation, revoke/expiry, stats = DB counts |
| Migrations 0001 → 0003 on a fresh database | applied, dataset imported |
| `npm run build` | passes |
| `scripts/e2e_admin.py` (real Chromium) | 13 functional checks pass, plus no horizontal overflow at 1366/1440/1600/1920/768/390 px on admin and customer pages (one 390 px profile check timed out on the customer-login rate limit in the script and passed when re-run directly) |
| MCP Inspector CLI with an admin-issued token | 8 tools listed, tool call works, revoked token rejected, token never appears in the API log |
| Evaluation (`final_report.md`) | 56/56, 0 constraint violations (rule-based planner) |

**Not verified:** a live OpenAI model, Claude Desktop itself, real microphone, any Render/Vercel deployment. The admin e2e ran against a local server only.
