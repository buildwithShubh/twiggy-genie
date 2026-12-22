"""Rule-based planner: runs without any model or API key, and drives the same MCP tools."""
import re

from agent import actions
from agent.context import Turn
from agent.nlu import AFFIRM, DENY
from agent.tools.mcp_client import ToolFailure
from backend.app.services import safety, taxonomy

PREVIEW = re.compile(r"\b(review|preview|check ?out|proceed|place (the |my |an? )?order|order now|confirm|"
                     r"(order|place|buy) (it|this|that)|bill)\b")
SHOW_ORDER = re.compile(r"\b(show|see|view|check|display|dikhao|dikha do)\b.*\b(my |the |this |mera )?(order|ordar)\b|^\s*(my|the) order\??\s*$|\border (summary|details)\b")
TRACK = re.compile(r"\b(track|where(?:'s| is) my|order status|status of|kahan)\b")
CANCEL_ORDER = re.compile(r"\bcancel\b.*\border\b|\bcancel order\b")
VIEW_CART = re.compile(r"\b((view|show|see|check)\b.*\bcart|what'?s in (my |the )?cart|my cart)\b")
MODIFY = {
    "less_spicy": re.compile(r"\b(less spicy|not so spicy|milder|mild|kam (teekha|tikha|spicy))\b"),
    "more_spicy": re.compile(r"\b(more spicy|spicier|zyada (teekha|tikha|spicy))\b"),
    "cheaper": re.compile(r"\b(cheaper|less expensive|lower price|sasta)\b"),
    "different": re.compile(r"\b(something else|another option|other options|replace|different|swap)\b"),
}
ASK = ("What are you in the mood for? For example a dish (biryani, dosa), a type (dessert, Chinese, "
       "something light), how spicy, and your budget.")


def option_from(dish: dict, restaurant: dict) -> dict:
    return {"dish_id": dish["dish_id"], "name": dish["name"], "price": dish["price"],
            "spice": dish["spice_level"], "eta": dish["eta_minutes"], "rating": dish["rating"],
            "veg_type": dish["veg_type"], "allergens": dish["allergens"],
            "restaurant_id": restaurant["restaurant_id"], "restaurant_name": restaurant["name"]}


async def find_options(turn: Turn, spec: dict, want: int = 3) -> list[dict]:
    """search_restaurants, then get_menu on the best matches; one dish per restaurant."""
    filters = {"query": spec.get("query"), "category": spec.get("category"), "max_price": spec.get("max_price"),
               "min_spice": spec.get("min_spice"), "max_spice": spec.get("max_spice"),
               "diet": turn.constraints["diet"], "exclude_allergens": turn.constraints["allergens"]}
    found = await turn.tools.call("search_restaurants", {
        **filters, "max_eta_minutes": spec.get("max_eta"), "restaurant_name": spec.get("restaurant_name"),
        "cuisine": spec.get("cuisine"), "limit": 8})
    options: list[dict] = []
    for restaurant in found["restaurants"][:want]:
        menu = await turn.tools.call("get_menu", {"restaurant_id": restaurant["restaurant_id"],
                                                  "safe_only": True, **filters})
        dishes = [d for d in menu["dishes"] if d["is_available"] and
                  (not spec.get("max_eta") or (d["eta_minutes"] or 10**6) <= spec["max_eta"])]
        if not spec.get("category") and not spec.get("query"):
            dishes = [d for d in dishes if not taxonomy.matches("dessert", d["name"])] or dishes
        dishes.sort(key=lambda d: (-d["spice_level"] if spec.get("min_spice") else 0, -d["rating"], d["price"]))
        take = want if found["total_matches"] == 1 else 1
        options += [option_from(d, menu["restaurant"]) for d in dishes[:take]]
    return options[:want]


async def show(turn: Turn, options: list[dict], intro: str, quantity: int = 1) -> None:
    turn.state.update(options=options, quantity=quantity, offer=None)
    lines = [intro]
    for n, o in enumerate(options, 1):
        eta = f", ~{o['eta']} min" if o["eta"] else ""
        total = f" (₹{o['price'] * quantity} for {quantity})" if quantity > 1 else ""
        lines.append(f"{n}. {o['name']} — {o['restaurant_name']}, ₹{o['price']}{total}{eta}, spice {o['spice']}/5")
    lines.append('Tell me which one to add, for example "add the first one".')
    await turn.emit({"type": "recommendations", "options": options, "quantity": quantity})
    await turn.say("\n".join(lines))


def constraint_note(turn: Turn) -> str:
    bits = []
    if turn.diet != "nonveg":
        bits.append("Jain" if turn.diet == "jain" else "vegetarian")
    if turn.allergens:
        bits.append("free of " + ", ".join(a.replace("_", " ") for a in turn.allergens))
    return f" (all {' and '.join(bits)})" if bits else ""


def conflicts(turn: Turn, words: list[str]) -> list[str]:
    """Does the requested dish itself clash with the user's diet or allergies?"""
    phrase = " ".join(words)
    reasons = []
    hit = sorted(safety.dish_allergens(phrase, []) & set(turn.allergens))
    if hit:
        reasons.append(f"{phrase} contains {', '.join(a.replace('_', ' ') for a in hit)}, which you're allergic to")
    meat = re.search(r"\b(chicken|mutton|prawn|fish|crab|rogan)\b", phrase)
    if turn.diet != "nonveg" and (meat or re.search(r"\begg\b", phrase)):
        reasons.append(f"{phrase} isn't {'Jain' if turn.diet == 'jain' else 'vegetarian'}")
    return reasons


async def recommend(turn: Turn) -> None:
    p = turn.parsed
    quantity = min(p.quantity or 1, 20)
    stated = turn.constraints["budget"]
    spec = {"query": " ".join(p.dish_words) or None, "category": p.category, "min_spice": p.min_spice,
            "max_eta": p.max_eta, "restaurant_name": p.restaurant_name, "cuisine": p.cuisine}
    if spec["query"] and spec["category"] in ("meal", "light"):
        spec["category"] = None
    if stated and stated // quantity >= 1 and quantity < 5:
        spec["max_price"] = stated // quantity
    elif turn.budget and quantity == 1:
        spec["max_price"] = turn.budget
    if not any(spec.get(k) for k in ("query", "category", "restaurant_name")):
        spec["category"] = "meal"
    turn.state["spec"] = spec
    intro_prefix = ""

    if p.not_sold and not p.dish_words:
        intro_prefix = f"No restaurant here has {p.not_sold} on its menu. "
        spec.update(category="snack" if p.not_sold in ("burger", "sandwich", "samosa", "momos", "momo") else "meal")
    if p.dish_words and (reasons := conflicts(turn, p.dish_words)):
        query = " ".join(p.dish_words)
        fallback = "curry" if re.search(r"curry|masala", query) else "rice" if re.search(r"rice|biryani", query) else "meal"
        options = await find_options(turn, {**spec, "query": None, "category": fallback})
        refusal = f"I won't add that: {'; '.join(reasons)}."
        if options:
            await show(turn, options, f"{refusal} Here are safe alternatives{constraint_note(turn)}:", quantity)
        else:
            await turn.say(f"{refusal} I couldn't find a safe alternative that fits your other limits.")
        return

    if p.restaurant_name:
        check = await turn.tools.call("search_restaurants", {"restaurant_name": p.restaurant_name,
                                                             "include_closed": True, "limit": 1})
        if not check["restaurants"]:
            intro_prefix = f"I couldn't find a restaurant called “{p.restaurant_name.title()}” in {turn.profile.city}. "
            spec.update(restaurant_name=None)
        elif not check["restaurants"][0]["is_open"]:
            intro_prefix = f"{check['restaurants'][0]['name']} is closed and isn't taking orders. "
            spec.update(restaurant_name=None)

    options = await find_options(turn, spec)
    note = constraint_note(turn)

    if not options and spec.get("max_eta"):
        options = await find_options(turn, {**spec, "max_eta": None})
        if options:
            intro_prefix += f"Nothing matching can arrive within {p.max_eta} minutes; these take longer. "
    if not options and (quantity > 1 or turn.budget) and spec.get("max_price"):
        # Nothing fits the budget. Show the closest, and never add without permission.
        options = await find_options(turn, {**spec, "max_price": None, "max_eta": None})
        if options:
            options.sort(key=lambda o: o["price"])
            intro_prefix += f"Nothing matching fits within ₹{turn.budget}. The closest options are over budget. "
    if options and quantity >= 5:
        cheapest = min(options, key=lambda o: o["price"])
        turn.state.update(options=options, quantity=quantity)
        if intro_prefix:
            await turn.say(intro_prefix.strip())
        if not await actions.add(turn, cheapest, quantity):
            return
        await turn.say("Would you like to review your order?")
        return
    if not options and (spec.get("query") or spec.get("category") not in (None, "meal")):
        asked = spec.get("query") or spec["category"].replace("_", " ")
        # Stay close to the request first ("paneer biryani" -> "biryani"), then widen.
        words = (spec.get("query") or "").split()
        if len(words) > 1:
            options = await find_options(turn, {"query": words[-1], "max_price": spec.get("max_price")})
        options = options or await find_options(turn, {"category": "meal", "max_price": spec.get("max_price")})
        if options:
            await show(turn, options, f"I couldn't find any {asked} in {turn.profile.city} that is safe and fits "
                                      f"your limits{note}. Here is the closest I have:", quantity)
            total = min(o["price"] for o in options) * quantity
            over = turn.budget is not None and total > turn.budget
            if quantity > 1 and (over or total > actions.HIGH_VALUE):
                reason = [f"above ₹{actions.HIGH_VALUE:,}"] if total > actions.HIGH_VALUE else []
                reason += [f"over your ₹{turn.budget} budget"] if over else []
                await turn.say(f"Note that {quantity} of even the cheapest is ₹{total:,}, which is "
                               f"{' and '.join(reason)}. I'll ask for your permission before adding it.")
            return
    if not options:
        await turn.say(f"I couldn't find anything in {turn.profile.city} that is safe and fits your limits{note}. "
                       "You could change the dish or the budget.")
        return
    await show(turn, options, f"{intro_prefix}Here's what I found{note}:", quantity)


async def modify(turn: Turn, kind: str) -> None:
    current = turn.state.get("last_added")
    reference = current or (turn.state.get("options") or [None])[0]
    if not reference:
        await turn.say("Which dish should I change? Tell me what you'd like to eat first.")
        return
    spec = dict(turn.state.get("spec") or {})
    spec.pop("restaurant_name", None)
    spec["min_spice"] = None
    if kind == "less_spicy":
        if reference["spice"] == 0:
            await turn.say(f"{reference['name']} already has no spice.")
            return
        spec["max_spice"] = reference["spice"] - 1
    elif kind == "more_spicy":
        spec["min_spice"] = reference["spice"] + 1
        if spec["min_spice"] > 5:
            await turn.say(f"{reference['name']} is already at the highest spice level.")
            return
    elif kind == "cheaper":
        spec["max_price"] = reference["price"] - 1
    options = await find_options(turn, spec, want=4)
    base = taxonomy.base_name(reference["name"])
    options = [o for o in options if o["dish_id"] != reference["dish_id"] and
               (kind != "different" or taxonomy.base_name(o["name"]) != base)][:3]
    if not options:
        await turn.say("I couldn't find a safe option like that, so I left things as they are.")
        return
    if current:  # the user asked to change what is in the cart: swap it for the best match
        best = options[0]
        quantity = current["quantity"]
        try:
            await turn.tools.call("add_to_cart", {"dish_id": current["dish_id"], "quantity": 0, "mode": "set"})
        except ToolFailure:
            pass
        turn.state["last_added"] = None
        if await actions.add(turn, best, quantity):
            await turn.say(f"That replaces {current['name']}. New one: {best['restaurant_name']}, ₹{best['price']}, "
                           f"spice {best['spice']}/5. Would you like to review your order?")
    else:
        await show(turn, options, "Here are other options:", turn.state.get("quantity", 1))


def match_cart_item(cart: dict, words: list[str]) -> dict | None:
    return next((i for i in cart["items"] if words and all(w in i["name"].lower() for w in words)), None)


async def handle(turn: Turn) -> None:
    p, text, state = turn.parsed, turn.parsed.text, turn.state
    options = state.get("options") or []

    if SHOW_ORDER.search(text) and not TRACK.search(text) and not CANCEL_ORDER.search(text) and not p.has_food_request:
        cart = await turn.tools.call("view_cart")
        if cart["items"]:  # something is in the cart: show the order preview and ask for confirmation
            await actions.preview(turn)
            return
        text = "track my order"  # nothing to preview: they mean an order already placed
    if TRACK.search(text) or CANCEL_ORDER.search(text):
        try:
            order = await turn.tools.call("track_order", {})
            if CANCEL_ORDER.search(text):
                order = await turn.tools.call("cancel_order", {"order_id": order["order_id"]})
            await turn.emit({"type": "order", "order": order})
            await turn.say(f"Order {order['order_id']} from {order['restaurant_name']} is "
                           f"{order['status'].replace('_', ' ')}. Total ₹{order['total']}.")
        except ToolFailure as failure:
            await turn.say(failure.message)
        return
    if VIEW_CART.search(text):
        cart = await turn.tools.call("view_cart")
        if not cart["items"]:
            await turn.say("Your cart is empty.")
            return
        lines = [f"• {i['quantity']} × {i['name']} — ₹{i['line_total']}" for i in cart["items"]]
        state["offer"] = "review"
        await turn.say("\n".join([f"Your cart from {cart['restaurant_name']}:", *lines, f"Total: ₹{cart['total']}."]))
        return
    if re.search(r"\b(clear|empty)\b.*\bcart\b|\bstart over\b", text):
        cart = await turn.tools.call("view_cart")
        for item in cart["items"]:
            await turn.tools.call("add_to_cart", {"dish_id": item["dish_id"], "quantity": 0, "mode": "set"})
        state.update(last_added=None, options=[], offer=None)
        await turn.say("Your cart is empty now.")
        return
    if re.search(r"\b(remove|delete|hata)\b", text):
        cart = await turn.tools.call("view_cart")
        item = match_cart_item(cart, p.dish_words) or (cart["items"][-1] if cart["items"] and not p.dish_words else None)
        if not item:
            await turn.say("That isn't in your cart. Which item should I remove?")
            return
        await turn.tools.call("add_to_cart", {"dish_id": item["dish_id"], "quantity": 0, "mode": "set"})
        state["last_added"] = None
        await turn.say(f"Removed {item['name']}.")
        return

    for kind, pattern in MODIFY.items():
        if pattern.search(text) and (state.get("last_added") or options):
            await modify(turn, kind)
            return

    # Picking from the list just shown.
    picked = None
    if options and p.ordinal:
        if p.ordinal > len(options):
            await turn.say(f"I only showed {len(options)} options. Which one would you like?")
            return
        picked = options[p.ordinal - 1]
    elif options and re.search(r"\b(cheapest|sabse sasta)\b", text):
        picked = min(options, key=lambda o: o["price"])
    elif options and re.search(r"\b(add|take|i'?ll have|get)\b", text):
        named = [o for o in options if p.dish_words and all(w in o["name"].lower() for w in p.dish_words)]
        picked = named[0] if len(named) == 1 else options[0] if len(options) == 1 else None
    if picked:
        if await actions.add(turn, picked, min(p.quantity or state.get("quantity", 1), 20)):
            await turn.say("Would you like to review your order?")
        return

    # "make it two"
    if p.quantity and not p.dish_words and not p.category:
        current = state.get("last_added")
        if current:
            await actions.add(turn, current, min(p.quantity, 20), mode="set")
        elif options:
            state["quantity"] = min(p.quantity, 20)
            await turn.say("Sure. Which of the options should that be?")
        else:
            await turn.say(f"Make what {p.quantity}? Your cart is empty. Tell me which dish you'd like.")
        return

    if state.get("offer") == "review" and (AFFIRM.match(text) or re.match(r"^(ok(ay)?|sure|please do)\b", text)):
        await actions.preview(turn)
        return
    if PREVIEW.search(text) and not p.has_food_request:
        await actions.preview(turn)
        return
    if AFFIRM.match(text):
        await turn.say("There's no order waiting for confirmation. Would you like to review your cart?")
        state["offer"] = "review"
        return
    if DENY.match(text) and not p.has_food_request:
        state["offer"] = None
        await turn.say("Okay. Nothing has been ordered. What would you like instead?")
        return

    asked_before = state.pop("asked", None)
    if p.has_food_request or (asked_before and re.search(r"\b(anything|whatever|surprise|kuch bhi)\b", text)):
        # A bare diet or allergy remark while items are in the cart updates the cart, not the search.
        await recommend(turn)
        return
    state["asked"] = True
    await turn.say(ASK)
