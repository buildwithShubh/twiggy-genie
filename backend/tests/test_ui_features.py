"""Dynamic cities, public showcase, profile city, and the customer-side MCP removal."""
import httpx
import pytest  # noqa: F401

from backend.app.database.session import session_scope
from backend.app.models import Restaurant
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


def test_customers_have_no_mcp_token_management_api(account):
    user = account()
    for method, path in [("get", "/api/mcp-tokens"), ("get", "/api/mcp-tokens/info"), ("post", "/api/mcp-tokens"),
                         ("delete", "/api/mcp-tokens/abc")]:
        assert getattr(user.http, method)(path).status_code in (404, 405), path
    assert user.http.get("/api/admin/mcp").status_code == 403
    assert httpx.post(f"{BASE}/mcp", headers={"Authorization": "Bearer nope", "accept": "application/json, text/event-stream"},
                      json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, trust_env=False).status_code == 401
