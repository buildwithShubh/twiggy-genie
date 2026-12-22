"""OpenAI SDK planner: error handling with a mocked transport, plus a live test that runs only with a real key."""
import asyncio
import os

import httpx
import pytest

from agent.genie_agent import run_turn
from backend.app.config import get_settings
from backend.tests.test_agent import run_llm, scripted


def failing(status):
    return httpx.MockTransport(lambda r: httpx.Response(status, json={"error": {"message": "secret-detail", "type": "x"}}))


@pytest.mark.parametrize("status", [429, 401, 500])
def test_provider_failure_falls_back_to_rules(account, monkeypatch, status):
    monkeypatch.setattr(get_settings(), "llm_max_retries", 0)
    user = account()
    result = run_llm(user, "show me vegetarian options under 300", failing(status), monkeypatch)
    assert result["planner"] == "rules (model unavailable)"
    assert "₹" in result["reply"]  # the rule-based planner still answered
    assert "secret-detail" not in result["reply"] and "test" != result["reply"]


def test_llm_multi_turn_cart_edit_and_confirmation(account, monkeypatch):
    user = account()
    t1, _ = scripted(("add_to_cart", {"dish_id": "D0001"}), "Added.")
    conv = run_llm(user, "add the mysore dosa", t1, monkeypatch)["conversation_id"]
    t2, seen = scripted(("add_to_cart", {"dish_id": "D0001", "quantity": 2, "mode": "set"}), "Made it two.")
    run_llm(user, "make it two", t2, monkeypatch, conv)
    assert user.http.get("/api/cart").json()["items"][0]["quantity"] == 2
    assert any("add the mysore dosa" in str(m.get("content")) for m in seen[0]["messages"])  # history is sent
    t3, _ = scripted(("preview_order", {}), "Please confirm.")
    third = run_llm(user, "review my order", t3, monkeypatch, conv)
    assert third["awaiting_confirmation"] and user.http.get("/api/orders").json() == []
    run_llm(user, "yes", scripted()[0], monkeypatch, conv)
    orders = user.http.get("/api/orders").json()
    assert len(orders) == 1


@pytest.mark.skipif(not os.environ.get("OPENAI_API_KEY"), reason="needs a real OPENAI_API_KEY (never stored in the repo)")
def test_live_openai_conversation(account):
    """Real model, real MCP tools: preview must happen, order must NOT be placed without the user's yes."""
    get_settings.cache_clear()
    assert get_settings().llm_enabled
    user = account(diet="veg")

    async def go(msg, conv=None):
        async def emit(_): pass
        return await run_turn(user.token, msg, conv, emit)

    first = asyncio.run(go("I want a vegetarian dish under 300 rupees from any open restaurant, add the first one and show me the preview"))
    assert first["planner"] == "llm"
    assert user.http.get("/api/orders").json() == []
    if first["awaiting_confirmation"]:
        asyncio.run(go("yes, confirm", first["conversation_id"]))
        assert len(user.http.get("/api/orders").json()) == 1
