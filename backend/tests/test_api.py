import concurrent.futures

import httpx

from backend.app.database.session import session_scope
from backend.app.models import Confirmation, Dish, Order
from backend.tests.conftest import BASE


def test_register_login_logout_and_profile():
    with httpx.Client(base_url=BASE, trust_env=False) as http:
        body = {"email": "Asha@example.com", "password": "correct-horse", "full_name": "Asha",
                "address": "12 MG Road", "diet": "vegetarian", "allergens": ["Peanuts"], "default_budget": 600}
        created = http.post("/api/auth/register", json=body)
        assert created.status_code == 201 and created.json()["user"]["allergens"] == ["peanut"]
        assert "password" not in created.text
        assert http.post("/api/auth/register", json=body).status_code == 409
        assert http.post("/api/auth/login", json={"email": "asha@example.com", "password": "nope"}).status_code == 401
        token = http.post("/api/auth/login", json={"email": "asha@example.com", "password": "correct-horse"}).json()["token"]
        auth = {"Authorization": f"Bearer {token}"}
        assert http.get("/api/profile", headers=auth).json()["diet"] == "veg"
        assert http.post("/api/auth/logout", headers=auth).status_code == 204
        assert http.get("/api/profile", headers=auth).status_code == 401
        assert http.get("/api/profile", headers={"Authorization": "Bearer junk"}).status_code == 401
        assert http.get("/api/cart").status_code == 401


def test_users_cannot_see_each_others_data(account):
    alice, bob = account(), account()
    alice.http.post("/api/cart/items", json={"dish_id": "D0001"})
    preview = alice.http.post("/api/orders/preview").json()
    stolen = bob.http.post("/api/orders", json={"confirmation_id": preview["confirmation_id"]})
    assert stolen.json()["error"]["code"] == "INVALID_CONFIRMATION"
    order = alice.http.post("/api/orders", json={"confirmation_id": preview["confirmation_id"]}).json()
    assert bob.http.get(f"/api/orders/{order['order_id']}").status_code == 404
    assert bob.http.post(f"/api/orders/{order['order_id']}/cancel").status_code == 404
    assert bob.http.get("/api/orders").json() == []
    assert bob.http.get("/api/cart").json()["items"] == []
    alice.say("hello")
    assert bob.http.get(f"/api/chat/conversations/{alice.conversation}").status_code == 404
    assert bob.http.post("/api/chat/stream", json={"message": "hi", "conversation_id": alice.conversation}).status_code == 404


def test_confirmation_is_single_use_even_under_concurrency(account):
    user = account()
    user.http.post("/api/cart/items", json={"dish_id": "D0001"})
    body = {"confirmation_id": user.http.post("/api/orders/preview").json()["confirmation_id"]}
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        codes = list(pool.map(lambda _: user.http.post("/api/orders", json=body).status_code, range(6)))
    assert codes.count(201) == 1
    assert len(user.http.get("/api/orders").json()) == 1


def test_confirmation_goes_stale_and_expires(account):
    user = account()
    user.http.post("/api/cart/items", json={"dish_id": "D0001"})
    first = user.http.post("/api/orders/preview").json()["confirmation_id"]
    user.http.post("/api/cart/items", json={"dish_id": "D0001"})
    assert user.http.post("/api/orders", json={"confirmation_id": first}).json()["error"]["code"] == "CONFIRMATION_STALE"
    second = user.http.post("/api/orders/preview").json()["confirmation_id"]
    with session_scope() as db:
        row = db.get(Confirmation, second)
        row.expires_at = row.expires_at.replace(year=2000)
    assert user.http.post("/api/orders", json={"confirmation_id": second}).json()["error"]["code"] == "CONFIRMATION_EXPIRED"


def test_profile_change_invalidates_confirmation(account):
    user = account()
    user.http.post("/api/cart/items", json={"dish_id": "D0001"})
    confirmation = user.http.post("/api/orders/preview").json()["confirmation_id"]
    profile = user.http.get("/api/profile").json()
    user.http.put("/api/profile", json={**profile, "address": "Somewhere else"})
    assert user.http.post("/api/orders", json={"confirmation_id": confirmation}).json()["error"]["code"] == "CONFIRMATION_STALE"


def test_closed_unavailable_and_other_city_are_rejected(account):
    user = account()
    with session_scope() as db:
        closed = db.query(Dish).filter(Dish.restaurant_id == "R013").first().id
        db.get(Dish, "D0002").is_available = False
    assert user.http.post("/api/cart/items", json={"dish_id": closed}).json()["error"]["code"] == "RESTAURANT_CLOSED"
    assert user.http.post("/api/cart/items", json={"dish_id": "D0002"}).json()["error"]["code"] == "DISH_UNAVAILABLE"
    far = account(city="Mumbai").http.post("/api/cart/items", json={"dish_id": "D0001"})  # other city: warned, not blocked
    assert far.status_code == 200 and far.json()["warnings"] and not far.json()["issues"]
    assert user.http.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 999}).status_code == 422
    with session_scope() as db:
        db.get(Dish, "D0002").is_available = True


def test_budget_and_high_value_need_explicit_permission(account):
    user = account(budget=400)
    over = user.http.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 10})
    assert over.json()["error"]["code"] == "BUDGET_EXCEEDED"
    assert user.http.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 10, "allow_over_budget": True}).status_code == 200
    preview = user.http.post("/api/orders/preview").json()
    assert preview["over_budget"] and preview["high_value"] and preview["total"] == 3430
    body = {"confirmation_id": preview["confirmation_id"]}
    assert user.http.post("/api/orders", json=body).json()["error"]["code"] == "BUDGET_EXCEEDED"
    body["accept_over_budget"] = True
    assert user.http.post("/api/orders", json=body).json()["error"]["code"] == "HIGH_VALUE_CONFIRMATION"
    body["accept_high_value"] = True
    assert user.http.post("/api/orders", json=body).status_code == 201


def test_order_lifecycle_and_cancellation(account):
    user = account()
    user.http.post("/api/cart/items", json={"dish_id": "D0001"})
    confirmation = user.http.post("/api/orders/preview").json()["confirmation_id"]
    order = user.http.post("/api/orders", json={"confirmation_id": confirmation}).json()
    assert order["status"] == "PLACED" and order["cancellable"]
    with session_scope() as db:  # move the order back in time: the simulator should advance it
        row = db.get(Order, order["order_id"])
        row.created_at = row.created_at.replace(year=2000)
    assert user.http.get(f"/api/orders/{order['order_id']}").json()["status"] == "DELIVERED"
    assert user.http.post(f"/api/orders/{order['order_id']}/cancel").json()["error"]["code"] == "NOT_CANCELLABLE"
