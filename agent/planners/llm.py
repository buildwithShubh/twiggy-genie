"""Tool-calling planner for any OpenAI-compatible provider, wrapped in code-level guards."""
import json
import re
from pathlib import Path

import httpx
from openai import APIConnectionError, APIError, AsyncOpenAI, AuthenticationError, OpenAIError, RateLimitError

from agent import actions
from agent.context import Turn
from agent.nlu import AFFIRM
from agent.tools.mcp_client import ToolFailure
from backend.app.config import get_settings
from backend.app.services import safety

SYSTEM = (Path(__file__).parents[1] / "prompts" / "system.md").read_text(encoding="utf-8")
MAX_STEPS = 8
FALSE_CLAIM = re.compile(r"\b(order (has been|was|is now|is) (placed|confirmed)|(i'?ve|i have) (placed|confirmed) "
                         r"(your|the) order|order placed)\b", re.I)


class LlmError(RuntimeError):
    pass


async def stream_completion(turn: Turn, payload: dict, transport=None) -> tuple[str, list[dict]]:
    """Stream one chat completion through the official OpenAI SDK. Any provider failure becomes LlmError."""
    s = get_settings()
    http = httpx.AsyncClient(transport=transport) if transport else None
    client = AsyncOpenAI(api_key=s.llm_api_key, base_url=s.llm_base_url, timeout=s.llm_timeout_seconds,
                         max_retries=s.llm_max_retries, http_client=http)
    text, calls = "", {}
    try:
        stream = await client.chat.completions.create(**payload)
        async for chunk in stream:
            if chunk.usage:
                turn.usage["input_tokens"] += chunk.usage.prompt_tokens or 0
                turn.usage["output_tokens"] += chunk.usage.completion_tokens or 0
            for choice in chunk.choices or []:
                delta = choice.delta
                if delta.content:
                    text += delta.content
                    await turn.emit({"type": "token", "text": delta.content})
                for part in delta.tool_calls or []:
                    slot = calls.setdefault(part.index or 0, {"id": "", "name": "", "arguments": ""})
                    fn = part.function
                    slot["id"] = part.id or slot["id"]
                    slot["name"] += (fn.name if fn else "") or ""
                    slot["arguments"] += (fn.arguments if fn else "") or ""
    except RateLimitError as exc:
        raise LlmError("The model provider is rate limiting requests (429).") from exc
    except AuthenticationError as exc:
        raise LlmError("The model provider rejected the API key (401). Check OPENAI_API_KEY.") from exc
    except (APIError, APIConnectionError, OpenAIError) as exc:
        raise LlmError(f"Model provider error: {type(exc).__name__}") from exc  # never echo bodies/keys
    finally:
        await client.close()
    return text, [calls[i] for i in sorted(calls)]


def guard(turn: Turn, name: str, args: dict, approved_dish: str | None) -> dict:
    """Code, not the prompt, decides what the model may do."""
    if name == "place_order":
        raise ToolFailure("BLOCKED", "Only the user's explicit confirmation can place an order.")
    if name == "cancel_order" and not re.search(r"\bcancel", turn.parsed.text):
        raise ToolFailure("BLOCKED", "The user did not ask to cancel.")
    c = turn.constraints
    if name in ("search_restaurants", "get_menu", "add_to_cart"):
        args["exclude_allergens"] = safety.normalize_allergens(
            [*(args.get("exclude_allergens") or []), *c["allergens"]])
        if c["diet"]:
            args["diet"] = safety.stricter_diet(c["diet"], args.get("diet"))
    if name == "add_to_cart":
        args.pop("allow_over_budget", None)
        if approved_dish and str(args.get("dish_id", "")).upper() == approved_dish:
            args["allow_over_budget"] = True
        if c["budget"]:
            args["max_total"] = c["budget"]
    return args


async def handle(turn: Turn, transport=None) -> None:
    pending_budget = turn.state.pop("llm_budget", None)
    approved = pending_budget if pending_budget and AFFIRM.match(turn.parsed.text) else None
    definitions = [t for t in await turn.tools.definitions() if t.name != "place_order"]
    tools = [{"type": "function", "function": {"name": t.name, "description": t.description,
                                               "parameters": t.input_schema}} for t in definitions]
    system = SYSTEM.format(diet=turn.profile.diet, allergens=", ".join(turn.profile.allergens) or "none",
                           city=turn.profile.city, budget=turn.profile.budget or "not set",
                           constraints=json.dumps(turn.constraints))
    messages = [{"role": "system", "content": system},
                *[{"role": m["role"], "content": m["content"]} for m in turn.history[-16:]],
                {"role": "user", "content": turn.message}]
    previewed = None
    for _ in range(MAX_STEPS):
        text, calls = await stream_completion(turn, {
            "model": get_settings().llm_model, "messages": messages, "tools": tools, "stream": True,
            "stream_options": {"include_usage": True}}, transport)
        turn.reply += text
        if not calls:
            break
        messages.append({"role": "assistant", "content": text or None, "tool_calls": [
            {"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": c["arguments"] or "{}"}}
            for c in calls]})
        for call in calls:
            args: dict = {}
            try:
                if call["name"] not in {t.name for t in definitions}:
                    raise ToolFailure("BLOCKED", f"Tool {call['name']} is not available to you.")
                args = guard(turn, call["name"], json.loads(call["arguments"] or "{}"), approved)
                data = await turn.tools.call(call["name"], args)
                if call["name"] == "preview_order":
                    previewed = data
                elif call["name"] == "add_to_cart":
                    previewed = None  # any cart change makes an earlier preview stale
                    turn.state.pop("pending_confirmation", None)
                output = json.dumps(data, ensure_ascii=False)
            except ToolFailure as failure:
                if failure.code == "BUDGET_EXCEEDED":
                    turn.state["llm_budget"] = str(args.get("dish_id", "")).upper()
                output = f"ERROR {failure.code}: {failure.message}"
            except (json.JSONDecodeError, TypeError, AttributeError):
                output = "ERROR INVALID_INPUT: arguments were not a valid JSON object"
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": output})

    if FALSE_CLAIM.search(turn.reply):
        turn.reply = "No order has been placed yet. Review your cart and confirm when you're ready."
        await turn.emit({"type": "replace", "text": turn.reply})
    if previewed:  # the app, not the model, presents the total and asks for confirmation
        actions.remember_preview(turn, previewed)
        await turn.emit({"type": "preview", "preview": previewed})
        await turn.say(actions.describe_preview(previewed))
    elif not turn.reply.strip():
        await turn.say("Sorry, I couldn't complete that. Could you say it another way?")
