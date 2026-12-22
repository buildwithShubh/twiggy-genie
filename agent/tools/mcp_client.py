"""The agent reaches food ordering only through MCP, exactly like any external client."""
import json
import re
import time
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager

from mcp import Client

from backend.app.config import get_settings
from mcp_server.client import open_session

Emit = Callable[[dict], Awaitable[None]]


class ToolFailure(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code, self.message = code, message


def summarise(name: str, data: dict) -> str:
    if name == "search_restaurants":
        return f"{data['total_matches']} restaurants in {data['city']}"
    if name == "get_menu":
        return f"{len(data['dishes'])} dishes from {data['restaurant']['name']}"
    if name in ("add_to_cart", "view_cart"):
        return f"{len(data['items'])} line(s), total ₹{data['total']}"
    if name == "preview_order":
        return f"preview ₹{data['total']}, confirmation issued"
    return f"{data['order_id']} is {data['status']}"


class McpTools:
    def __init__(self, client: Client, emit: Emit):
        self.client, self.emit, self.calls = client, emit, []

    async def definitions(self) -> list:
        return (await self.client.list_tools()).tools

    async def call(self, name: str, args: dict | None = None) -> dict:
        args = {k: v for k, v in (args or {}).items() if v not in (None, [], "")}
        shown = {k: (v[:10] + "…" if k == "confirmation_id" else v) for k, v in args.items()}
        await self.emit({"type": "tool_call", "name": name, "args": shown})
        started = time.perf_counter()
        result = await self.client.call_tool(name, args)
        elapsed = round((time.perf_counter() - started) * 1000)
        record = {"name": name, "args": shown, "ms": elapsed, "ok": not result.is_error}
        self.calls.append(record)
        if result.is_error:
            raw = result.content[0].text if result.content else "Tool failed"
            match = re.search(r"\b([A-Z][A-Z_]{3,}): (.*)", raw, re.S)
            code, message = (match.group(1), match.group(2)) if match else ("INVALID_INPUT", raw)
            record["summary"] = f"{code}: {message}"
            await self.emit({"type": "tool_result", **record})
            raise ToolFailure(code, message)
        data = result.structured_content or json.loads(result.content[0].text)
        record["summary"] = summarise(name, data)
        await self.emit({"type": "tool_result", **record})
        if name in ("add_to_cart", "view_cart"):
            await self.emit({"type": "cart", "cart": data})
        return data


@asynccontextmanager
async def connect(token: str, emit: Emit):
    async with open_session(get_settings().mcp_url, token) as client:
        yield McpTools(client, emit)
