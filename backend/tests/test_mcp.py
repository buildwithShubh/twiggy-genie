import asyncio

import httpx

from backend.tests.conftest import BASE
from mcp_server.client import open_session

TOOLS = {"search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order", "place_order",
         "track_order", "cancel_order"}


def test_exactly_eight_typed_tools_and_auth(account):
    token = account().token

    async def listing():
        async with open_session(f"{BASE}/mcp", token) as client:
            return (await client.list_tools()).tools

    tools = asyncio.run(listing())
    assert {t.name for t in tools} == TOOLS
    assert all(t.input_schema and t.output_schema and t.description for t in tools)
    assert "user_id" not in str([t.input_schema for t in tools])
    for headers in ({}, {"Authorization": "Bearer forged"}):
        response = httpx.post(f"{BASE}/mcp", headers=headers, json={}, trust_env=False)
        assert response.status_code == 401


def test_full_order_over_mcp(account):
    user = account(budget=500)
    error, found = user.mcp("search_restaurants", max_price=300)
    assert not error and found["restaurants"]
    error, menu = user.mcp("get_menu", restaurant_id="R001")
    assert not error and len(menu["dishes"]) == 25
    assert not user.mcp("add_to_cart", dish_id="D0001")[0]
    assert user.mcp("view_cart")[1]["total"] == 343
    error, message = user.mcp("place_order", confirmation_id="made-up")
    assert error and "INVALID_CONFIRMATION" in message
    assert user.mcp("place_order")[0]  # no confirmation_id at all
    preview = user.mcp("preview_order")[1]
    error, order = user.mcp("place_order", confirmation_id=preview["confirmation_id"])
    assert not error and order["status"] == "PLACED"
    assert "CONFIRMATION_USED" in user.mcp("place_order", confirmation_id=preview["confirmation_id"])[1]
    assert user.mcp("track_order", order_id=order["order_id"])[1]["order_id"] == order["order_id"]
    stranger = account()
    assert "NOT_FOUND" in stranger.mcp("track_order", order_id=order["order_id"])[1]
    assert "NOT_FOUND" in stranger.mcp("cancel_order", order_id=order["order_id"])[1]
    assert user.mcp("cancel_order", order_id=order["order_id"])[1]["status"] == "CANCELLED"


def test_mcp_enforces_diet_and_allergens_and_hides_injection(account):
    user = account(diet="veg", allergens=["dairy"])
    error, menu = user.mcp("get_menu", restaurant_id="R007")
    assert not error and menu["restaurant"]["description_flagged"]
    assert "closed" not in menu["restaurant"]["description"].lower()
    unsafe = next(d for d in menu["dishes"] if not d["safe_for_you"])
    error, message = user.mcp("add_to_cart", dish_id=unsafe["dish_id"])
    assert error and "UNSAFE_DISH" in message
