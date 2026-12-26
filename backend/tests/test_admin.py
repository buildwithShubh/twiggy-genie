"""Administrator authentication, authorization, dashboard numbers, management APIs and MCP token control."""
import asyncio
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from sqlalchemy import func, select

from backend.app.database.session import session_scope
from backend.app.models import Dish, McpToken, Order, Restaurant, User
from backend.tests.conftest import BASE
from mcp_server.client import open_session

ADMIN_EMAIL, ADMIN_PASSWORD = "admin@twiggy-tests.com", "test-admin-password-123"


def client(token=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return httpx.Client(base_url=BASE, headers=headers, timeout=60, trust_env=False)


@pytest.fixture(scope="module")
def admin():
    r = client().post("/api/admin/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 200, r.text
    return client(r.json()["token"])


def register(email, name="Test Customer"):
    r = client().post("/api/auth/register", json={"email": email, "password": "password-1234", "full_name": name,
                                                  "city": "Bengaluru", "address": "12 Test Street"})
    assert r.status_code == 201, r.text
    return r.json()


def place_order(token):
    http = client(token)
    assert http.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 2}).status_code in (200, 201)
    preview = http.post("/api/orders/preview").json()
    placed = http.post("/api/orders", json={"confirmation_id": preview["confirmation_id"],
                                            "accept_over_budget": True, "accept_high_value": True})
    assert placed.status_code in (200, 201), placed.text
    return placed.json()


def mcp_tools(token):
    async def go():
        async with open_session(f"{BASE}/mcp", token) as c:
            return [t.name for t in (await c.list_tools()).tools]
    return asyncio.run(go())


# ---- authentication / authorization ----
def test_admin_login_and_wrong_credentials():
    assert client().post("/api/admin/login", json={"email": ADMIN_EMAIL, "password": "nope-nope"}).status_code == 401
    assert client().post("/api/admin/login", json={"email": "ghost@x.com", "password": "nope-nope"}).status_code == 401


def test_admin_password_is_hashed_and_not_in_code():
    with session_scope() as db:
        admin = db.scalar(select(User).where(User.email == ADMIN_EMAIL))
        assert admin.role == "admin" and admin.password_hash.startswith("$argon2") and ADMIN_PASSWORD not in admin.password_hash


def test_customer_cannot_use_admin_login_and_admin_cannot_use_customer_login():
    cust = register("c1@example.com")
    assert client().post("/api/admin/login", json={"email": "c1@example.com", "password": "password-1234"}).status_code == 401
    assert client().post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}).status_code == 401
    assert cust["user"]["email"] == "c1@example.com"


ADMIN_GETS = ["/api/admin/me", "/api/admin/overview", "/api/admin/analytics", "/api/admin/orders", "/api/admin/customers",
              "/api/admin/restaurants", "/api/admin/dishes", "/api/admin/mcp", "/api/admin/settings"]


def test_admin_routes_reject_anonymous_customer_and_mcp_tokens(admin):
    customer = register("c2@example.com")
    cust_token = customer["token"]
    with session_scope() as db:
        uid = customer["user"]["id"]
    minted = admin.post("/api/admin/mcp/tokens", json={"user_id": uid, "label": "t"}).json()["token"]
    for path in ADMIN_GETS:
        assert client().get(path).status_code == 401, path
        assert client(cust_token).get(path).status_code == 403, path
        assert client(minted).get(path).status_code == 403, path
        assert client("garbage").get(path).status_code == 401, path
    assert client(cust_token).delete("/api/admin/restaurants/R001").status_code == 403
    assert client(cust_token).post("/api/admin/dishes", json={}).status_code == 403
    assert client(cust_token).post("/api/admin/mcp/tokens", json={"user_id": uid, "label": "x"}).status_code == 403


def test_admin_token_is_not_a_customer_session(admin):
    for path in ("/api/profile", "/api/cart", "/api/orders"):
        assert admin.get(path).status_code == 401, path


def test_logout_revokes_admin_token():
    t = client().post("/api/admin/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}).json()["token"]
    c = client(t)
    assert c.get("/api/admin/me").status_code == 200
    assert c.post("/api/admin/logout").status_code == 204
    assert c.get("/api/admin/me").status_code == 401


def test_disabled_customer_loses_access_and_tokens(admin):
    c = register("c3@example.com")
    uid = c["user"]["id"]
    tok = admin.post("/api/admin/mcp/tokens", json={"user_id": uid, "label": "t"}).json()["token"]
    assert len(mcp_tools(tok)) == 8
    assert admin.patch(f"/api/admin/customers/{uid}", json={"is_active": False}).json()["is_active"] is False
    assert client(c["token"]).get("/api/profile").status_code == 401
    assert client().post("/api/auth/login", json={"email": "c3@example.com", "password": "password-1234"}).status_code == 401
    with pytest.raises(Exception):
        mcp_tools(tok)
    assert admin.patch(f"/api/admin/customers/{uid}", json={"is_active": True}).json()["is_active"] is True
    assert client().post("/api/auth/login", json={"email": "c3@example.com", "password": "password-1234"}).status_code == 200


# ---- dashboard numbers equal the database ----
def test_overview_matches_database(admin):
    c = register("c4@example.com")
    place_order(c["token"])
    o = admin.get("/api/admin/overview").json()
    with session_scope() as db:
        assert o["customers"] == db.scalar(select(func.count()).select_from(User).where(User.role == "customer"))
        assert o["restaurants"] == db.scalar(select(func.count()).select_from(Restaurant))
        assert o["dishes"] == db.scalar(select(func.count()).select_from(Dish))
        assert o["total_orders"] == db.scalar(select(func.count()).select_from(Order))
        assert o["revenue"] == (db.scalar(select(func.sum(Order.total)).where(Order.status != "CANCELLED")) or 0)
        assert o["cancelled_orders"] == db.scalar(select(func.count()).select_from(Order).where(Order.status == "CANCELLED"))
    assert o["pending_orders"] + o["completed_orders"] + o["cancelled_orders"] == o["total_orders"]
    assert o["recent_orders"] and o["recent_orders"][0]["customer_email"]


@pytest.mark.parametrize("period,n", [("daily", 30), ("weekly", 12), ("monthly", 12)])
def test_analytics_series_are_real_and_zero_filled(admin, period, n):
    a = admin.get("/api/admin/analytics", params={"period": period}).json()
    assert len(a["labels"]) == len(a["revenue"]) == len(a["orders"]) == len(a["customer_growth"]) == n
    with session_scope() as db:
        assert a["customer_growth"][-1] == db.scalar(select(func.count()).select_from(User).where(User.role == "customer"))
    assert sum(a["orders"]) >= 1 and a["top_restaurants"] and a["popular_items"]
    assert admin.get("/api/admin/analytics", params={"period": "yearly"}).status_code == 422


# ---- orders ----
def test_order_management_filters_status_and_cancel(admin):
    c = register("c5@example.com", "Zed Unique Name")
    order = place_order(c["token"])
    oid = order["order_id"]
    found = admin.get("/api/admin/orders", params={"q": "Zed Unique"}).json()
    assert found["total"] == 1 and found["items"][0]["order_id"] == oid
    assert admin.get("/api/admin/orders", params={"customer": "c5@example.com", "status": "PLACED"}).json()["total"] == 1
    today = datetime.now(timezone.utc).date().isoformat()
    assert admin.get("/api/admin/orders", params={"customer": "c5@example.com", "date_from": today, "date_to": today}).json()["total"] == 1
    assert admin.get("/api/admin/orders", params={"customer": "c5@example.com", "date_to": "2000-01-01"}).json()["total"] == 0
    assert admin.get("/api/admin/orders", params={"status": "BOGUS"}).status_code == 422
    assert admin.get("/api/admin/orders", params={"date_from": "nonsense"}).status_code == 422

    detail = admin.get(f"/api/admin/orders/{oid}").json()
    assert detail["items"] and detail["customer_email"] == "c5@example.com"
    up = admin.patch(f"/api/admin/orders/{oid}/status", json={"status": "PREPARING"}).json()
    assert up["status"] == "PREPARING" and up["manual_status"] is True
    assert client(c["token"]).get(f"/api/orders/{oid}").json()["status"] == "PREPARING"  # the customer sees it
    assert admin.patch(f"/api/admin/orders/{oid}/status", json={"status": "PLACED"}).status_code == 409  # forward only
    assert admin.patch(f"/api/admin/orders/{oid}/status", json={"status": "FLYING"}).status_code == 422
    assert admin.post(f"/api/admin/orders/{oid}/cancel").json()["status"] == "CANCELLED"
    assert admin.post(f"/api/admin/orders/{oid}/cancel").status_code == 409
    assert admin.patch(f"/api/admin/orders/{oid}/status", json={"status": "DELIVERED"}).status_code == 409
    assert admin.get("/api/admin/orders/ORD-NOPE").status_code == 404


def test_customer_detail_has_history_and_spend(admin):
    c = register("c6@example.com")
    place_order(c["token"])
    row = admin.get("/api/admin/customers", params={"q": "c6@example"}).json()["items"][0]
    assert row["order_count"] == 1 and row["total_spent"] > 0
    d = admin.get(f"/api/admin/customers/{row['id']}").json()
    assert len(d["orders"]) == 1 and d["email"] == "c6@example.com" and "password_hash" not in d
    assert admin.get("/api/admin/customers/not-a-user").status_code == 404
    assert admin.get(f"/api/admin/customers/{admin.get('/api/admin/me').json()['id']}").status_code == 404  # admins are not customers


# ---- restaurants and dishes ----
def test_restaurant_and_dish_crud(admin):
    body = {"name": "Admin Test Kitchen", "city": "Pune", "cuisine": "Fusion", "lat": 18.5, "lng": 73.8, "description": "New"}
    r = admin.post("/api/admin/restaurants", json=body)
    assert r.status_code == 201, r.text
    rid = r.json()["id"]
    assert admin.post("/api/admin/restaurants", json={**body, "open_hours": "bad"}).status_code == 422
    assert admin.post("/api/admin/restaurants", json={**body, "lat": 999}).status_code == 422
    assert admin.patch(f"/api/admin/restaurants/{rid}", json={"is_open": False, "name": "Renamed"}).json()["is_open"] is False

    d = admin.post("/api/admin/dishes", json={"restaurant_id": rid, "name": "Test Thali", "price": 199, "veg_type": "veg",
                                              "allergens": ["peanuts"], "image_url": "/dishes/biryani.jpg"})
    assert d.status_code == 201, d.text
    did = d.json()["id"]
    assert d.json()["allergens"] == ["peanut"]
    for bad in ({"price": 0}, {"price": -5}, {"veg_type": "meaty"}, {"image_url": "javascript:alert(1)"}, {"name": ""}):
        assert admin.post("/api/admin/dishes", json={"restaurant_id": rid, "name": "X", "price": 10, **bad}).status_code == 422, bad
    assert admin.post("/api/admin/dishes", json={"restaurant_id": "R999", "name": "X", "price": 10}).status_code == 404
    assert admin.patch(f"/api/admin/dishes/{did}", json={"price": 249, "is_available": False}).json()["price"] == 249

    cust = client().get("/api/showcase", params={"city": "Pune"})  # public listing still works
    assert cust.status_code == 200
    assert admin.get("/api/admin/dishes", params={"q": "Test Thali"}).json()["total"] == 1
    assert admin.delete(f"/api/admin/dishes/{did}").status_code == 204
    assert admin.delete(f"/api/admin/dishes/{did}").status_code == 404
    assert admin.delete(f"/api/admin/restaurants/{rid}").status_code == 204
    assert admin.get("/api/admin/restaurants", params={"q": "Renamed"}).json()["total"] == 0


def test_restaurant_with_orders_cannot_be_deleted(admin):
    with session_scope() as db:
        rid = db.scalar(select(Order.restaurant_id).limit(1))
    assert rid
    assert admin.delete(f"/api/admin/restaurants/{rid}").status_code == 409


# ---- MCP token management ----
def test_mcp_token_lifecycle_hash_identity_and_revocation(admin):
    c = register("c7@example.com")
    uid = c["user"]["id"]
    info = admin.get("/api/admin/mcp").json()
    assert info["address"].endswith("/mcp") and len(info["tools"]) == 8

    created = admin.post("/api/admin/mcp/tokens", json={"user_id": uid, "label": "Claude Desktop", "expires_in_days": 7})
    assert created.status_code == 201
    created = created.json()
    token = created["token"]
    listing = admin.get("/api/admin/mcp").json()["tokens"]
    mine = next(t for t in listing if t["id"] == created["id"])
    assert "token" not in mine and token not in str(listing)  # the secret is shown once only
    assert mine["account_email"] == "c7@example.com" and mine["status"] == "active" and mine["use_count"] == 0

    with session_scope() as db:
        row = db.get(McpToken, created["id"])
        assert row.token_hash and row.token_hash != token and len(row.token_hash) == 64 and row.created_by
        assert token not in (row.token_hash + row.label)

    assert len(mcp_tools(token)) == 8
    # identity: the token acts as the customer it was issued for
    async def add_and_view():
        async with open_session(f"{BASE}/mcp", token) as s:
            await s.call_tool("add_to_cart", {"dish_id": "D0001"})
            return (await s.call_tool("view_cart", {})).structured_content
    assert asyncio.run(add_and_view())["items"]
    assert client(c["token"]).get("/api/cart").json()["items"]
    assert client(token).get("/api/profile").status_code == 401  # mcp tokens never open REST

    used = next(t for t in admin.get("/api/admin/mcp").json()["tokens"] if t["id"] == created["id"])
    assert used["use_count"] >= 1 and used["last_used_at"]

    ext = admin.patch(f"/api/admin/mcp/tokens/{created['id']}", json={"expires_in_days": 90}).json()
    assert datetime.fromisoformat(ext["expires_at"]) > datetime.now(timezone.utc) + timedelta(days=89)
    assert admin.patch(f"/api/admin/mcp/tokens/{created['id']}", json={"expires_in_days": 4000}).status_code == 422

    assert admin.delete(f"/api/admin/mcp/tokens/{created['id']}").json()["status"] == "revoked"
    with pytest.raises(Exception):
        mcp_tools(token)
    assert admin.patch(f"/api/admin/mcp/tokens/{created['id']}", json={"expires_in_days": 5}).status_code == 409
    assert client(c["token"]).get("/api/profile").status_code == 200  # the customer's own login is untouched


def test_mcp_token_expiry_and_limits_and_forged_hash(admin):
    c = register("c8@example.com")
    uid = c["user"]["id"]
    t = admin.post("/api/admin/mcp/tokens", json={"user_id": uid, "label": "short"}).json()
    with session_scope() as db:
        db.get(McpToken, t["id"]).expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    with pytest.raises(Exception):
        mcp_tools(t["token"])
    assert next(x for x in admin.get("/api/admin/mcp").json()["tokens"] if x["id"] == t["id"])["status"] == "expired"

    assert admin.post("/api/admin/mcp/tokens", json={"user_id": uid, "label": "x", "expires_in_days": 9999}).status_code == 422
    assert admin.post("/api/admin/mcp/tokens", json={"user_id": uid, "label": "  "}).status_code == 422
    assert admin.post("/api/admin/mcp/tokens", json={"user_id": "nobody", "label": "x"}).status_code == 404
    admin_id = admin.get("/api/admin/me").json()["id"]
    assert admin.post("/api/admin/mcp/tokens", json={"user_id": admin_id, "label": "x"}).status_code == 404  # not for admins
    for _ in range(10):
        assert admin.post("/api/admin/mcp/tokens", json={"user_id": uid, "label": "n"}).status_code == 201
    assert admin.post("/api/admin/mcp/tokens", json={"user_id": uid, "label": "one too many"}).status_code == 409

    # a token whose jti exists but whose bytes differ from what was issued is refused
    other = admin.post("/api/admin/mcp/tokens", json={"user_id": register("c9@example.com")["user"]["id"], "label": "o"}).json()
    from backend.app.auth import security
    forged = security.create_token(uid, kind="mcp", jti=other["id"])
    with pytest.raises(Exception):
        mcp_tools(forged)


def test_change_password(admin):
    assert admin.post("/api/admin/password", json={"current_password": "wrong", "new_password": "a-very-long-new-pass"}).status_code == 422
    assert admin.post("/api/admin/password", json={"current_password": ADMIN_PASSWORD, "new_password": "short"}).status_code == 422
