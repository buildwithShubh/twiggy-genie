"""Cart and order steps shared by both planners. All of them go through MCP tools."""
from agent.context import Turn
from agent.tools.mcp_client import ToolFailure

HIGH_VALUE = 2000


def describe_preview(p: dict) -> str:
    lines = [f"Here is your order from {p['restaurant_name']}:"]
    lines += [f"• {i['quantity']} × {i['name']} — ₹{i['line_total']}" for i in p["items"]]
    fee = f" (includes ₹{p['delivery_fee']} delivery)" if p["delivery_fee"] else ""
    eta = f"about {p['eta_minutes']} minutes" if p["eta_minutes"] else "not available for this address"
    lines.append(f"Total: ₹{p['total']}{fee}. Delivery: {eta}, to {p['delivery_address']}.")
    if p["over_budget"]:
        lines.append(f"Warning: this is over your ₹{p['budget_limit']} budget.")
    if p["high_value"]:
        lines.append(f"Warning: this is above ₹{HIGH_VALUE:,}.")
    lines.append('Should I place this order? Reply "yes, confirm" to place it.')
    return "\n".join(lines)


def remember_preview(turn: Turn, preview: dict) -> None:
    turn.state["pending_confirmation"] = {k: preview[k] for k in
                                          ("confirmation_id", "total", "over_budget", "high_value")}
    turn.state.pop("offer", None)


async def preview(turn: Turn) -> None:
    try:
        data = await turn.tools.call("preview_order")
    except ToolFailure as failure:
        await turn.say("Your cart is empty. Tell me what you'd like to eat first."
                       if failure.code == "EMPTY_CART" else f"I can't preview this order. {failure.message}")
        return
    remember_preview(turn, data)
    await turn.emit({"type": "preview", "preview": data})
    await turn.say(describe_preview(data))


async def place(turn: Turn) -> None:
    """Only reached after the user's explicit yes to the preview shown in the previous turn."""
    pending = turn.state.pop("pending_confirmation")
    try:
        order = await turn.tools.call("place_order", {
            "confirmation_id": pending["confirmation_id"],
            "accept_over_budget": pending["over_budget"] or None,
            "accept_high_value": pending["high_value"] or None})
    except ToolFailure as failure:
        await turn.say(f"The order was not placed. {failure.message}")
        return
    turn.state.update(last_order=order["order_id"], constraints={"allergens": [], "diet": None, "budget": None},
                      last_added=None, options=[])
    await turn.emit({"type": "order", "order": order})
    eta = f" Estimated delivery in {order['eta_minutes']} minutes." if order["eta_minutes"] else ""
    await turn.say(f"Done. Order {order['order_id']} for ₹{order['total']} is {order['status']}.{eta}")


async def add(turn: Turn, option: dict, quantity: int, *, approved: bool = False,
              replace: bool = True, mode: str = "add") -> bool:
    """Add one dish, asking permission first when it breaks the budget or passes ₹2,000."""
    total = option["price"] * quantity
    over = turn.budget is not None and total > turn.budget
    if not approved and (over or total > HIGH_VALUE):
        reasons = ([f"above ₹{HIGH_VALUE:,}"] if total > HIGH_VALUE else []) + (
            [f"over your ₹{turn.budget} budget"] if over else [])
        turn.state["approve_add"] = {"option": option, "quantity": quantity, "mode": mode}
        await turn.say(f"{quantity} × {option['name']} from {option['restaurant_name']} comes to ₹{total:,}, "
                       f"which is {' and '.join(reasons)}. Do you want me to add it anyway? (yes / no)")
        return False
    args = {"dish_id": option["dish_id"], "quantity": quantity, "mode": mode,
            "exclude_allergens": turn.constraints["allergens"], "diet": turn.constraints["diet"],
            "max_total": turn.constraints["budget"], "allow_over_budget": approved or None}
    try:
        try:
            cart = await turn.tools.call("add_to_cart", args)
        except ToolFailure as failure:
            if failure.code != "DIFFERENT_RESTAURANT" or not replace:
                raise
            await turn.say("Your cart had items from another restaurant, so I'm starting a new one.")
            cart = await turn.tools.call("add_to_cart", {**args, "replace_cart": True})
    except ToolFailure as failure:
        if failure.code == "BUDGET_EXCEEDED":
            turn.state["approve_add"] = {"option": option, "quantity": quantity, "mode": mode}
            await turn.say(f"{failure.message.split(' Ask the user')[0]} Should I add it anyway? (yes / no)")
        else:
            await turn.say(f"I couldn't add {option['name']}. {failure.message}")
        return False
    turn.state["last_added"] = {**option, "quantity": quantity}
    turn.state["offer"] = "review"
    await turn.say(f"Added {quantity} × {option['name']} to your cart. Cart total: ₹{cart['total']:,}.")
    return True
