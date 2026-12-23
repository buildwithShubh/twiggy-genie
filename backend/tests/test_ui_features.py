"""Dynamic cities, public showcase, profile city, and the per-user MCP token lifecycle."""
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from backend.app.database.session import session_scope
from backend.app.models import McpToken, Restaurant
from backend.tests.conftest import BASE
from mcp_server.client import open_session
import asyncio


def anon():
    return httpx.Client(base_url=BASE, timeout=30, trust_env=False)


def test_cities_come_from_the_database_and_exclude_cities_with_nothing_open():
    cities = anon().get("/api/cities").json()
    assert {c["city"] for c in cities} == {"Bengaluru", "Chennai", "Delhi", "Hyderabad", "Mumbai", "Pune"}
    assert all(c["open_restaurants"] > 0 for c in cities)
    with session_scope() as db:  # a new city with only a closed restaurant must not be offered
        db.add(Restaurant(id="R9990", name="Closed Place", city="Testville", cuisine="Chinese", description="x", lat=1, lng=1,
                          rating=4, open_hours="10:00-11:00", is_open=False, price_band=1))
        db.add(Restaurant(id="R9991", name="Open Place", city="Openville", cuisine="Chinese", description="x", lat=2, lng=2,
                          rating=4, open_hours="10:00-23:00", is_open=True, price_band=1))
    try:
        names = {c["city"] for c in anon().get("/api/cities").json()}
        assert "Testville" not in names and "Openville" in names  # driven by data, not a hardcoded list
    finally:
        with session_scope() as db:
            db.delete(db.get(Restaurant, "R9990"))
            db.delete(db.get(Restaurant, "R9991"))


def test_showcase_is_public_city_scoped_and_only_shows_open_available_dishes():
    r = anon().get("/api/showcase", params={"city": "Pune"})
    assert r.status_code == 200
    data = r.json()
    assert data["stats"]["restaurants"] > 0 and data["trending"] and data["top_restaurants"]
    assert {d["city"] for d in data["trending"] + data["specials"]} == {"Pune"}
    assert all(x["city"] == "Pune" for x in data["top_restaurants"])
    assert len({d["name"].split(" (")[0] for d in data["trending"]}) == len(data["trending"])  # one card per dish
    assert all(d["name"].endswith("(Special)") for d in data["specials"])
    assert anon().get("/api/showcase", params={"city": "Nowhere"}).json()["trending"] == []  # empty, not an error


def test_changing_profile_city_changes_listings_and_delivery_estimates(account):
    user = account(city="Bengaluru")
    profile = user.http.get("/api/profile").json()
    profile.update(lat=12.97, lng=77.59)  # a Bengaluru address
    assert user.http.put("/api/profile", json=profile).status_code == 200
    before = user.http.get("/api/restaurants", params={"limit": 5}).json()
    assert {r["city"] for r in before["restaurants"]} == {"Bengaluru"}
    profile["city"] = "Mumbai"  # the form still carries the old coordinates
    saved = user.http.put("/api/profile", json=profile).json()
    assert saved["city"] == "Mumbai" and saved["lat"] is None  # stale coordinates dropped
    after = user.http.get("/api/restaurants", params={"limit": 5}).json()
    assert {r["city"] for r in after["restaurants"]} == {"Mumbai"}
    assert all(r["min_eta_minutes"] < 90 for r in after["restaurants"] if r["min_eta_minutes"])  # local, not cross-country


def mcp_list(token):
    async def go():
        async with open_session(f"{BASE}/mcp", token) as client:
            return [t.name for t in (await client.list_tools()).tools]
    return asyncio.run(go())


def make_token(user, **body):
    r = user.http.post("/api/mcp-tokens", json={"label": "test", **body})
    assert r.status_code == 201, r.text
    return r.json()


def test_mcp_token_lifecycle_scope_revocation_and_expiry(account):
    user = account()
    info = user.http.get("/api/mcp-tokens/info").json()
    assert info["mcp_url"].endswith("/mcp") and len(info["tools"]) == 8
    created = make_token(user, expires_in_days=7)
    token = created["token"]
    assert created["status"] == "active" and "token" not in user.http.get("/api/mcp-tokens").json()[0]  # shown once
    assert len(mcp_list(token)) == 8  # works as an MCP bearer token
    assert httpx.get(f"{BASE}/api/profile", headers={"Authorization": f"Bearer {token}"}, trust_env=False).status_code == 401  # not for REST
    assert user.http.get("/api/mcp-tokens").json()[0]["last_used_at"] is not None

    assert user.http.delete(f"/api/mcp-tokens/{created['id']}").status_code == 204
    with pytest.raises(Exception):
        mcp_list(token)  # revoked at once
    assert user.http.get("/api/mcp-tokens").json()[0]["status"] == "revoked"
    assert user.http.get("/api/profile").status_code == 200  # the login session is untouched

    expiring = make_token(user)
    with session_scope() as db:
        db.get(McpToken, expiring["id"]).expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    with pytest.raises(Exception):
        mcp_list(expiring["token"])  # the row says expired even though the JWT itself is still valid
    assert user.http.get("/api/mcp-tokens").json()[0]["status"] == "expired"


def test_mcp_tokens_are_user_specific(account):
    alice, bob = account(), account()
    token = make_token(alice)
    assert bob.http.get("/api/mcp-tokens").json() == []
    assert bob.http.delete(f"/api/mcp-tokens/{token['id']}").status_code == 404  # cannot revoke or even see it
    assert len(mcp_list(token["token"])) == 8
    # the token acts as Alice: her cart, not Bob's
    assert alice.mcp("add_to_cart", dish_id="D0001")[0] is False
    async def go():
        async with open_session(f"{BASE}/mcp", token["token"]) as c:
            return (await c.call_tool("view_cart", {})).structured_content
    assert asyncio.run(go())["items"]
    assert bob.http.get("/api/cart").json()["items"] == []


def test_mcp_token_limits_and_bad_input(account):
    user = account()
    assert user.http.post("/api/mcp-tokens", json={"label": "x", "expires_in_days": 9999}).status_code == 422
    assert user.http.post("/api/mcp-tokens", json={"label": "", "expires_in_days": 5}).status_code == 422
    for _ in range(10):
        make_token(user)
    assert user.http.post("/api/mcp-tokens", json={"label": "one too many"}).status_code == 422
    assert httpx.post(f"{BASE}/mcp", headers={"Authorization": "Bearer nope", "accept": "application/json, text/event-stream"},
                      json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, trust_env=False).status_code == 401
