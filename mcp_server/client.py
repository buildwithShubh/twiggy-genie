"""The single place that opens a client session to the MCP server.

The MCP SDK (2.x) declares `streamable_http_client(http_client: httpx2.AsyncClient)`, and `httpx2`
is a hard dependency of `mcp`, so the SDK's own HTTP client is used here. The rest of the project
(REST calls, the LLM provider) uses plain `httpx`. Agent, tests and evaluations all go through
`open_session`, so no other file imports `httpx2`.
"""
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client


@asynccontextmanager
async def open_session(url: str, token: str, timeout: float = 30) -> AsyncIterator[Client]:
    """Connect to an MCP server over Streamable HTTP, authenticating with a bearer token."""
    async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {token}"}, timeout=timeout,
                                  trust_env=False) as http:
        async with Client(streamable_http_client(url, http_client=http)) as client:
            yield client
