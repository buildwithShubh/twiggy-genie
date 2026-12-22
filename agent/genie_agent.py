"""One conversational turn: confirmation handling in code, then the LLM or rule-based planner."""
import asyncio
import functools
import logging
import re
import time
import uuid

from sqlalchemy import select

from agent import actions, nlu
from agent.context import Profile, Turn
from agent.planners import llm, rules
from agent.tools.mcp_client import Emit, ToolFailure, connect
from backend.app.auth.security import authenticate
from backend.app.config import get_settings
from backend.app.database.session import session_scope
from backend.app.models import Conversation, Dish, Restaurant
from backend.app.services.errors import DomainError

log = logging.getLogger("twiggy.agent")
_locks: dict[str, asyncio.Lock] = {}


@functools.lru_cache
def catalogue_words() -> tuple[frozenset[str], tuple[str, ...]]:
    """Food words and restaurant names, read from the database (nothing is hard-coded)."""
    with session_scope() as db:
        words = {w for name in db.scalars(select(Dish.name).distinct()) for w in re.findall(r"[a-z]+", name.lower())}
        names = tuple(db.scalars(select(Restaurant.name)))
    return frozenset(words), names


def load(token: str, conversation_id: str | None):
    with session_scope() as db:
        user, _ = authenticate(db, token)
        profile = Profile(user.diet, list(user.allergens), user.city, user.default_budget)
        conversation = db.get(Conversation, conversation_id) if conversation_id else None
        if conversation_id and (not conversation or conversation.user_id != user.id):
            raise DomainError("NOT_FOUND", "Conversation not found.")
        if not conversation:
            conversation = Conversation(id=str(uuid.uuid4()), user_id=user.id, state={}, messages=[])
            db.add(conversation)
        return conversation.id, profile, dict(conversation.state), list(conversation.messages)


def save(conversation_id: str, state: dict, messages: list[dict]) -> None:
    with session_scope() as db:
        conversation = db.get(Conversation, conversation_id)
        conversation.state, conversation.messages = state, messages[-60:]


async def apply_confirmation_rules(turn: Turn) -> bool:
    """Handle yes/no to a pending preview or budget question. Returns True when the turn is done."""
    text = turn.parsed.text
    approve = turn.state.pop("approve_add", None)
    if approve:
        if nlu.AFFIRM.match(text) or re.match(r"^(yes|haan|add it)\b", text):
            if await actions.add(turn, approve["option"], approve["quantity"], approved=True, mode=approve["mode"]):
                await actions.preview(turn)
            return True
        if nlu.DENY.match(text):
            await turn.say("Okay, I didn't add it. Tell me a smaller quantity or a cheaper dish.")
            return True
    if turn.state.get("pending_confirmation"):
        if nlu.AFFIRM.match(text):
            await actions.place(turn)
            return True
        if nlu.SOFT_YES.match(text):
            await turn.say('To be safe I need a clear yes. Reply "yes, confirm" to place the order.')
            return True
        # Anything else withdraws the offer: a later "yes" needs a fresh preview.
        turn.state.pop("pending_confirmation")
        if nlu.DENY.match(text) and not turn.parsed.has_food_request:
            await turn.say("Okay, I haven't placed it. Your cart is unchanged.")
            return True
    return False


async def apply_new_restrictions(turn: Turn) -> None:
    """A newly mentioned allergy or diet also applies to what is already in the cart."""
    cart = await turn.tools.call("view_cart")
    for item in cart["items"]:
        try:
            await turn.tools.call("add_to_cart", {
                "dish_id": item["dish_id"], "quantity": item["quantity"], "mode": "set",
                "exclude_allergens": turn.constraints["allergens"], "diet": turn.constraints["diet"],
                "allow_over_budget": True})
        except ToolFailure as failure:
            if failure.code == "UNSAFE_DISH":
                await turn.tools.call("add_to_cart", {"dish_id": item["dish_id"], "quantity": 0, "mode": "set"})
                turn.state["last_added"] = None
                await turn.say(f"I removed {item['name']} from your cart: {failure.message}")


async def run_turn(token: str, message: str, conversation_id: str | None, emit: Emit, *,
                   llm_transport=None) -> dict:
    started = time.perf_counter()
    conversation_id, profile, state, history = await asyncio.to_thread(load, token, conversation_id)
    async with _locks.setdefault(conversation_id, asyncio.Lock()):
        _, profile, state, history = await asyncio.to_thread(load, token, conversation_id)
        await emit({"type": "start", "conversation_id": conversation_id})
        words, names = await asyncio.to_thread(catalogue_words)
        parsed = nlu.parse(message, set(words), list(names))
        planner = "llm" if get_settings().llm_enabled else "rules"
        async with connect(token, emit) as tools:
            turn = Turn(message, parsed, profile, state, tools, emit, history)
            new_allergens = turn.absorb_constraints()
            try:
                if new_allergens or parsed.diet:
                    await apply_new_restrictions(turn)
                if not await apply_confirmation_rules(turn):
                    if planner == "llm":
                        try:
                            await llm.handle(turn, llm_transport)
                        except (llm.LlmError, OSError, llm.httpx.HTTPError) as exc:  # incl. rate limits and bad keys
                            log.warning("LLM unavailable, using rule-based planner: %s", exc)
                            planner = "rules (model unavailable)"
                            turn.reply = ""
                            await emit({"type": "replace", "text": ""})
                            await rules.handle(turn)
                    else:
                        await rules.handle(turn)
            except ToolFailure as failure:
                await turn.say(f"That didn't work. {failure.message}")
            calls = tools.calls
        s = get_settings()
        cost = (turn.usage["input_tokens"] * s.llm_input_cost_per_mtok
                + turn.usage["output_tokens"] * s.llm_output_cost_per_mtok) / 1_000_000
        meta = {"conversation_id": conversation_id, "planner": planner, "tool_calls": len(calls),
                "latency_ms": round((time.perf_counter() - started) * 1000), **turn.usage,
                "cost_usd": round(cost, 6), "awaiting_confirmation": bool(state.get("pending_confirmation"))}
        history += [{"role": "user", "content": message},
                    {"role": "assistant", "content": turn.reply, "trace": calls}]
        await asyncio.to_thread(save, conversation_id, turn.state, history)
    await emit({"type": "done", **meta})
    return {**meta, "reply": turn.reply, "trace": calls}
