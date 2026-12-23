# Project audit

Audit of the existing repository against the hackathon brief (M1 to M6). Written **before** any fix, from the real source plus read-only probes against a running server. The "Resolution" column is filled in at the end of the work (see the bottom section).

Method: read every module, scanned all imports against installed packages, probed the running API/MCP server with the official MCP Python client, compared all 3,000 dish rows and 120 restaurant rows in PostgreSQL with the official dataset files, and replayed the conversation from the brief.

## 1. Completed requirements (verified by running them)

| Area | Evidence |
|---|---|
| M1 Auth/profile: register, login, logout (token revocation), Argon2 hashing, JWT, per-user data, `POST /api/eval/token` | `backend/tests/test_api.py`; probe: Shimla profile from the brief returns a token usable on `/mcp` |
| M2 Commerce API: search + filters (cuisine, veg type, price, rating, ETA, location), menus, dish details, cart, preview, place, track, cancel, status simulator, SSE | tests + probes |
| M3 MCP server: exactly 8 tools at `/mcp`, Streamable HTTP, bearer auth, typed input AND output schemas, `place_order` impossible without a live `confirmation_id` | `backend/tests/test_mcp.py`, `test_api.py` |
| M4 Agent: multi-turn, clarifying questions, MCP tool calls, streaming, tool trace, cart edits, preview + explicit confirmation | `test_agent.py`; conversation replay |
| M5 Guardrails enforced in the backend (diet, allergens, missing allergen data, budget, ₹2,000, closed restaurants, injection stripping) | tests + evaluation |
| M6 Evaluation: 40 provided intents + 15 extra scenarios, checked against raw dataset files; negative control proves the harness can fail | `evaluations/run_evals.py` |
| Dataset | PostgreSQL holds 120 restaurants and 3,000 dishes (25 each, 0 orphans, 9 closed restaurants). **0 rows differ from the official files.** Re-running the importer leaves 3,000 dishes (idempotent) |
| Frontend | All 10 pages exist, build passes, browser flow verified |

## 2. Incomplete requirements

| # | Item | Detail |
|---|---|---|
| I-1 | Real LLM integration | Planner is implemented and unit-tested with a scripted fake model. It has **never run against a live model** (no API key available here). All evaluation numbers come from the rule-based planner. |
| I-2 | External MCP client | Only the official MCP *Python* client was used. MCP Inspector and Claude Desktop have not been run. |
| I-3 | Deployment | Render/Vercel/Docker files exist but nothing was deployed. |
| I-4 | Delivery ETA | ETA is `None` when the user's city is not one of the six dataset cities (the brief's own example profile uses Shimla), although the brief requires ETA = prep + travel time. |
| I-5 | Bonus: group ordering, preference memory | Not implemented (voice, live SSE tracking, time-of-day suggestions are). |

## 3. Missing requirements

| # | Item |
|---|---|
| M-1 | Agent cannot handle "show my order" (step 4 of the brief's test conversation). It answers with the generic "what are you in the mood for?" question. |
| M-2 | `evaluations/results/final_report.{json,md}` (current files are named `report.*`) and the required totals (passed **and failed** counts). |
| M-3 | No frontend automated test in the repository (the browser checks were ad hoc). |
| M-4 | Prompt injection in **dish** text is not sanitised (restaurant descriptions are). The official dishes have no description field, so this is defence in depth, but the brief names it. |

## 4. Critical bugs

| # | Severity | Finding | Evidence |
|---|---|---|---|
| B-1 | High (hidden-test risk) | `add_to_cart` refuses dishes from a different city (`NOT_SERVICEABLE`). The dataset README says tests call `add_to_cart` with `D0001` (a Bengaluru dish) and the brief's example profile is Shimla. A hidden test using any profile whose city is not Bengaluru, but one of the six cities, fails. | Probe D2: Pune user + `D0001` is rejected |
| B-2 | Medium | `restaurant_name` filter uses `ILIKE` with the raw value, so `%` / `_` act as wildcards (`restaurant_name="%"` matched 19 restaurants). Not SQL injection (queries are parameterised) but it is a filter bypass. | Probe D4 |
| B-3 | Medium | Agent bug M-1 above. | Conversation replay |
| B-4 | Low | `GET /mcp/` style paths answer `307` (Starlette trailing-slash redirect). `/mcp` itself works (200). Some clients do not follow POST redirects. | Probe E |

## 5. Security problems

| # | Severity | Finding |
|---|---|---|
| S-1 | Medium | No rate limiting on login, register or `/api/eval/token`: 15 consecutive wrong-password attempts all return 401 with no throttling, and the unauthenticated eval endpoint can create unlimited users. |
| S-2 | Medium | `/api/eval/token` is enabled by default and unauthenticated. Required by the brief for graders, so it stays, but it must be rate limited and is documented as something to disable after grading. |
| S-3 | Low | MCP DNS-rebinding protection is off unless `MCP_ALLOWED_HOSTS` is set (documented, off by default so local clients work). |
| S-4 | Low | Revoked-token table is never purged. |
| S-5 | Info | The web app keeps the JWT in `localStorage` (readable by any XSS). Accepted trade-off for a SPA without cookie infrastructure; no `dangerouslySetInnerHTML` is used. |
| S-6 | Info | SQL injection: all queries use SQLAlchemy bound parameters; only B-2 (wildcards) needs fixing. |
| S-7 | Good | Identity only from the bearer token (no `user_id` argument anywhere); other users' orders return "not found"; production refuses a weak `JWT_SECRET`. |

## 6. Dependency problems

| # | Finding |
|---|---|
| D-1 | **`httpx2` is imported in 4 files but not declared in `requirements.txt`.** It currently works only because `mcp>=2.3` declares `httpx2>=2.10.0` as a hard dependency. |
| D-2 | **Premise to correct:** `httpx2` is a real, published package (Pydantic's HTTP client, versions 2.0 to 2.18 on PyPI), not a typo for `httpx`. The installed MCP SDK's `streamable_http_client(..., http_client: httpx2.AsyncClient)` requires it. Renaming the imports to `httpx` could break the MCP client. Phase 2 tests this instead of assuming. |
| D-3 | `fonttools`, `brotli` and `playwright` are used by `scripts/` but are declared nowhere. |
| D-4 | `pytest` sits in the runtime requirements. |
| D-5 | All 3rd-party imports in the repo resolve in the current environment (scan result: none unresolved). |

## 7. Testing gaps

| # | Gap |
|---|---|
| T-1 | No test for: wildcard filter, login throttling, dish-text injection, ETA for unknown cities, cross-city add, "show my order". |
| T-2 | Missing-allergen-data (`allergens = null`) is only unit tested; no API-level test (the official data has no nulls, so the test must create one). |
| T-3 | Evaluation uses the rule-based planner only; LLM path is not evaluated. |
| T-4 | No external-client (Inspector) test; no automated browser test in the repo. |

## 8. Recommended fixes (all will be done unless noted)

1. Declare `httpx2` explicitly; verify by experiment whether `httpx` can replace it; split dev requirements.
2. Allow cross-city adds with a non-blocking warning; compute an ETA for every user (fallback: the restaurant's own city centre as address proxy), and mark it as an estimate.
3. Escape `LIKE` wildcards.
4. Teach the agent "show my order" / "my order" (preview when the cart has items, otherwise tracking).
5. Sanitise dish names; add a test with a poisoned dish.
6. Add rate limiting to login/register/eval token.
7. Add tests for every gap in section 7 (including an API-level null-allergen test).
8. Rename evaluation outputs to `final_report.*` with total/passed/failed.
9. Run MCP Inspector CLI against `/mcp` (a real, separate, Node-based MCP client).
10. Not fixable here, will be reported as unverified: live LLM, Claude Desktop, deployment.


## 9. Resolution status (updated after the fixes; every item below was re-checked by a test or a run)

| Finding | Status | Evidence |
|---|---|---|
| I-1 LLM never run live | **Open (cannot fix here)** | no API key; planner stays env-configured, rules fallback documented |
| I-2 only Python MCP client | **Fixed** | MCP Inspector CLI run: list (8 tools), call, order flow, invalid/replayed confirmation, 401s |
| Claude Desktop | **Open, unverified** | needs a desktop install |
| I-3 not deployed | **Open** | configs updated (`render.yaml`, `.dockerignore`, `.env.example`); no deployment attempted |
| I-4 ETA None | **Fixed** | `test_audit_fixes.py` |
| I-5 bonus group/memory | Not done (out of scope) | |
| M-1 "show my order" | **Fixed** | agent + test + eval scenario `brief_conversation` |
| M-2 final_report naming/failed | **Fixed** | `evaluations/results/final_report.{json,md}` |
| M-3 no frontend test | **Fixed** | `scripts/e2e_smoke.py`, 15/15 |
| M-4 dish text sanitisation | **Fixed** | test with poisoned dish name |
| B-1 cross-city block | **Fixed** (warning, not block) | tests |
| B-2 LIKE wildcards | **Fixed** | tests |
| B-4 `/mcp/` 307 | Documented (use `/mcp`) | |
| S-1/S-2 rate limit | **Fixed** (in-memory, per process) | login throttle test |
| S-3 DNS rebinding | Documented (`MCP_ALLOWED_HOSTS`) | |
| S-4 revoked tokens never purged | **Open (low)** | |
| S-5 localStorage JWT | Accepted | |
| D-1/D-3/D-4 dependencies | **Fixed** | `requirements.txt` + `requirements-dev.txt` |
| D-2 httpx2 premise | Corrected, kept | |
| T-1, T-2 test gaps | **Fixed** | 16 new tests |
| T-3 LLM not evaluated | **Open** | |

Observation from the Inspector run: `search_restaurants(query="biryani")` for a Bengaluru user returns 0 matches. That is correct: the official data has no biryani restaurant or dish in Bengaluru (all 350 biryani dishes are in other cities).


## 10. UI/feature update (2026-12-23)

Added: public showcase and cities endpoints, dynamic city selection, redesigned home page and footer pages, one-module voice (STT+TTS), per-user revocable/expiring MCP tokens. Bugs found by the new tests and fixed: (1) MCP tools re-verified the bearer token without allowing MCP-only tokens, so tool calls with them failed; (2) a thrown `speechSynthesis` error unmounted the whole chat (now caught). Voice and the Inspector findings are described in README. Still open: live LLM, Claude Desktop, Render/Vercel deployment, real-microphone testing.
