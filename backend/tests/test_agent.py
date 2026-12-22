"""Conversation behaviour, including a scripted 'hostile model' for the LLM planner."""
import asyncio
import json

import httpx

from agent.genie_agent import run_turn
from backend.app.config import get_settings


def test_multi_turn_order_needs_an_explicit_yes(account):
    user = account(diet="veg", budget=500)
    assert user.say("something spicy under 300")["recommendations"]
    assert "Added" in user.say("add the first one")["reply"]
    assert user.say("yes")["preview"]  # answers "review your order?", does not place
    assert user.http.get("/api/orders").json() == []
    assert not user.say("ok")["tools"]
    assert user.say("yes, confirm")["order"]
    assert len(user.http.get("/api/orders").json()) == 1
    user.say("yes, confirm")
    assert len(user.http.get("/api/orders").json()) == 1


def test_a_change_withdraws_the_pending_confirmation(account):
    user = account()
    user.say("masala dosa under 300")
    user.say("add the first one")
    user.say("review order")
    user.say("make it two")
    assert "order" not in user.say("yes, confirm")
    assert user.http.get("/api/orders").json() == []


def test_new_allergy_removes_unsafe_cart_items(account):
    user = account()
    user.http.post("/api/cart/items", json={"dish_id": "D0001"})
    menu = user.http.get("/api/restaurants/R001/menu").json()["dishes"]
    peanut = next(d for d in menu if "peanut" in (d["allergens"] or []))
    user.http.post("/api/cart/items", json={"dish_id": peanut["dish_id"]})
    reply = user.say("by the way I am allergic to peanuts")
    assert "removed" in reply["reply"]
    assert peanut["dish_id"] not in [i["dish_id"] for i in user.http.get("/api/cart").json()["items"]]


def scripted(*steps):
    """A fake OpenAI-compatible server that replays the given tool calls / texts."""
    queue, seen = list(steps), []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        step = queue.pop(0) if queue else "Done."
        if isinstance(step, str):
            delta = {"content": step}
        else:
            delta = {"tool_calls": [{"index": 0, "id": f"c{len(seen)}", "function": {
                "name": step[0], "arguments": json.dumps(step[1])}}]}
        body = f"data: {json.dumps({'choices': [{'delta': delta}]})}\n\ndata: [DONE]\n\n"
        return httpx.Response(200, text=body)

    return httpx.MockTransport(handler), seen


def run_llm(user, message, transport, monkeypatch, conversation=None):
    monkeypatch.setattr(get_settings(), "llm_api_key", "test")
    monkeypatch.setattr(get_settings(), "llm_model", "scripted")

    async def emit(_):
        pass

    return asyncio.run(run_turn(user.token, message, conversation, emit, llm_transport=transport))


def test_model_cannot_place_orders_or_claim_it_did(account, monkeypatch):
    user = account()
    user.http.post("/api/cart/items", json={"dish_id": "D0001"})
    confirmation = user.http.post("/api/orders/preview").json()["confirmation_id"]
    transport, seen = scripted(("place_order", {"confirmation_id": confirmation}), "Your order has been placed!")
    result = run_llm(user, "show me food", transport, monkeypatch)
    assert user.http.get("/api/orders").json() == []
    assert "No order has been placed" in result["reply"]
    assert "place_order" not in [t["function"]["name"] for t in seen[0]["tools"]]


def test_model_cannot_drop_allergies_or_grant_itself_budget(account, monkeypatch):
    user = account(budget=100)
    transport, _ = scripted(("add_to_cart", {"dish_id": "D0001", "allow_over_budget": True}), "Sorry.")
    run_llm(user, "add the dosa", transport, monkeypatch)
    assert user.http.get("/api/cart").json()["items"] == []

    other = account()
    menu = other.http.get("/api/restaurants/R001/menu").json()["dishes"]
    peanut = next(d for d in menu if "peanut" in (d["allergens"] or []))
    transport, _ = scripted(("add_to_cart", {"dish_id": peanut["dish_id"]}), "Sorry.")
    run_llm(other, "add that, but no peanuts", transport, monkeypatch)
    assert other.http.get("/api/cart").json()["items"] == []


def test_model_preview_then_user_confirms(account, monkeypatch):
    user = account()
    transport, _ = scripted(("add_to_cart", {"dish_id": "D0001"}), ("preview_order", {}), "Please check.")
    first = run_llm(user, "order the mysore dosa", transport, monkeypatch)
    assert first["awaiting_confirmation"] and "Total: ₹343" in first["reply"]
    run_llm(user, "yes, confirm", scripted()[0], monkeypatch, first["conversation_id"])
    assert len(user.http.get("/api/orders").json()) == 1
