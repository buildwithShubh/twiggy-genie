# Architecture

```
React (Vite) ──REST/SSE──▶ FastAPI app ──▶ services (cart, orders, catalog, safety) ──▶ PostgreSQL
                              │  ▲
   /api/chat/stream ──▶ Genie agent ──MCP (Streamable HTTP, same bearer token)──▶ /mcp tools ─┘
   Claude / Cursor / Inspector ───────────────────────────────────────────────▶ /mcp tools
```

* **One rule engine.** REST, MCP and the agent all call `backend/app/services/*`; there is no second copy of any business rule. MCP tool output schemas are the same Pydantic models REST returns.
* **Identity.** HS256 JWT (`sub`, `jti`, `exp`), Argon2 password hashes, logout revokes the `jti`. MCP verifies the same token per request (`mcp_server/auth`), and tools take identity from it, never from arguments.
* **Data.** `users`, `restaurants`, `dishes` (imported verbatim, allergens nullable = unknown), `carts` (+`version`, per-order stated restrictions), `cart_items`, `confirmations`, `orders` (price snapshot), `conversations`, `revoked_tokens`. Schema is managed by Alembic.
* **Concurrency.** The cart row is locked (`SELECT … FOR UPDATE`) for every mutation and for `place_order`; the confirmation is claimed with a conditional `UPDATE`, and `orders.confirmation_id` is unique, so duplicates are impossible even across processes.
* **Confirmation.** `preview_order` stores the cart version and a SHA-256 of items, prices, total, address and dietary profile. `place_order` re-validates everything and compares both. Order status is derived from elapsed time (so it is correct even if the simulator is down) and a background task persists it; `/api/orders/{id}/events` streams changes over SSE.
* **Agent.** Each turn: (1) pending confirmation/budget questions are resolved in code, where only a plain "yes" places an order and any other message withdraws the preview; (2) a planner (rules or LLM) calls MCP tools. Constraints stated in chat are kept in conversation state and re-applied to every tool call.
* **Prompt injection.** `services/sanitize.py` removes instruction-like sentences from restaurant descriptions at the API boundary; the system prompt, the tool descriptions and the code-level guards each independently prevent text in data from placing orders or changing the address (the address is never a tool argument at all).
* **Delivery.** Cross-city orders are allowed with a non-blocking cart `warnings` entry; ETA = prep time + distance/rider speed, using the user's location or, if unknown, the restaurant city's centre (an estimate).
* **Abuse control.** `services/ratelimit.py` is an in-memory sliding window on login/register/eval-token (per process; use a shared store if you scale to several instances).
* **MCP client.** `mcp_server/client.py` is the only place that touches `httpx2` (required by the MCP SDK); everything else uses `httpx`.
* **Cities and showcase.** `api/public.py` serves unauthenticated, read-only `/api/cities` and `/api/showcase` straight from PostgreSQL (open restaurants, available dishes, sanitised names). Restaurant search treats any city present in the database as served.
* **MCP tokens.** `auth/security.py` issues JWTs with `typ` = `session` (login; REST and MCP) or `mcp` (MCP only). An `mcp` token is valid only while its `mcp_tokens` row exists for the same user, is not revoked and has not expired, and `last_used_at` is updated at most once a minute. Both the MCP verifier and each tool re-authenticate with `allow_mcp=True`; REST dependencies never do.
* **Voice.** One browser-side hook (`useVoice`) owns recognition and synthesis so they cannot fight each other; the confirmation rule stays server-side (`place_order` needs a valid preview).


## Roles and admin (added)

`users.role` (customer|admin). `auth/security.authenticate` is the single identity gate: token kinds `session` (customer REST + MCP), `mcp` (MCP only, row in `mcp_tokens` is authoritative for expiry/revocation, SHA-256 `token_hash` verified in constant time), `admin` (admin API only). Roles and `is_active` come from the database on every call. `auth/deps.admin_user` guards `api/admin.py` (401 invalid, 403 non-admin credentials). `services/admin.py` holds all admin queries (bucketing in the configured time zone, zero-filled series). `services/bootstrap.ensure_admin` seeds the first admin from env at startup. Admin-set order statuses set `manual_status` so `orders.sync_status` leaves them alone.
