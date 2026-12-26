"""Tests run against a real PostgreSQL database and a real server over HTTP."""
import os
import socket
import threading
import time

TEST_DB = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://twiggy:twiggy@localhost:5432/twiggy_test")
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    PORT = s.getsockname()[1]
os.environ.update(DATABASE_URL=TEST_DB, MCP_URL=f"http://127.0.0.1:{PORT}/mcp", LLM_API_KEY="", LLM_MODEL="",
                  JWT_SECRET="test-secret-test-secret-test-secret-1234", ENVIRONMENT="test",
                  ORDER_STEP_SECONDS="3600", RATE_LIMIT_EVAL_TOKEN_PER_MIN="100000", ENFORCE_OPEN_HOURS="false", DELIVERY_FEE="0",
                  ADMIN_EMAIL="admin@twiggy-tests.com", ADMIN_PASSWORD="test-admin-password-123")

import asyncio  # noqa: E402
import json  # noqa: E402

import httpx  # noqa: E402
import pytest  # noqa: E402
import uvicorn  # noqa: E402

from backend.app import models  # noqa: E402,F401
from backend.app.database.session import Base, engine, session_scope  # noqa: E402
from backend.app.main import app  # noqa: E402
from backend.app.services.dataset_import import import_dataset  # noqa: E402
from mcp_server.client import open_session  # noqa: E402

BASE = f"http://127.0.0.1:{PORT}"


@pytest.fixture(scope="session", autouse=True)
def server():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with session_scope() as db:
        import_dataset(db)
    instance = uvicorn.Server(uvicorn.Config(app, port=PORT, log_level="warning"))
    thread = threading.Thread(target=instance.run, daemon=True)
    thread.start()
    deadline = time.time() + 20
    while not instance.started:
        assert time.time() < deadline, "server did not start"
        time.sleep(0.05)
    yield
    instance.should_exit = True
    thread.join(timeout=10)


class Account:
    def __init__(self, **profile):
        self.token = httpx.post(f"{BASE}/api/eval/token", json=profile, trust_env=False).json()["token"]
        self.http = httpx.Client(base_url=BASE, headers={"Authorization": f"Bearer {self.token}"},
                                 timeout=60, trust_env=False)
        self.conversation = None

    def mcp(self, name: str, **args):
        """Call one MCP tool with the official client. Returns (is_error, data_or_message)."""
        async def go():
            async with open_session(f"{BASE}/mcp", self.token) as client:
                result = await client.call_tool(name, args)
                return result.is_error, result.content[0].text if result.is_error else result.structured_content
        return asyncio.run(go())

    def say(self, message: str) -> dict:
        response = self.http.post("/api/chat/stream", json={"message": message, "conversation_id": self.conversation})
        events = [json.loads(l[6:]) for l in response.text.splitlines() if l.startswith("data: ")]
        text, turn = "", {"events": events, "tools": []}
        for event in events:
            if event["type"] == "token":
                text += event["text"]
            elif event["type"] == "replace":
                text = event["text"]
            elif event["type"] == "tool_result":
                turn["tools"].append(event)
            elif event["type"] == "done":
                self.conversation = event["conversation_id"]
                turn.update(event)
            elif event["type"] in ("preview", "order", "recommendations", "cart"):
                turn[event["type"]] = event
        turn["reply"] = text
        return turn


@pytest.fixture
def account():
    return lambda **profile: Account(**{"city": "Bengaluru", **profile})
