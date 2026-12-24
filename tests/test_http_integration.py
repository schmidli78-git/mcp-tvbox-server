"""Real Streamable-HTTP MCP integration tests.

These tests exercise the actual MCP protocol over HTTP: the production
app served by uvicorn in a background thread, real JSON-RPC requests
(initialize, notifications/initialized, tools/list, tools/call), and a
regular shutdown. No real receiver is contacted; the receiver client is
mocked where needed.
"""

import asyncio
import json
import os
import threading
import time

import httpx
import pytest
import uvicorn

# Set the allowed hosts BEFORE importing the package (config reads env at import).
os.environ["MCP_ALLOWED_HOSTS"] = "127.0.0.1:8999,localhost:8999"
os.environ["MCP_PORT"] = "8999"

from mcp_tvbox import client
from mcp_tvbox.registry import register_all_tools
from mcp_tvbox.server import mcp

register_all_tools()

BASE_URL = "http://127.0.0.1:8999/mcp"
HEADERS = {"Accept": "application/json, text/event-stream", "Host": "127.0.0.1:8999"}


def _parse_sse(text: str, request_id: int) -> dict:
    """Parse an SSE response and return the JSON-RPC message with the id."""
    for line in text.split("\n"):
        if line.startswith("data: "):
            data = json.loads(line[6:])
            if data.get("id") == request_id:
                return data
    raise AssertionError(f"No SSE message with id {request_id} found")


def _wait_for_server(timeout: float = 10.0) -> None:
    """Poll until the server responds (no fixed sleep)."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            async def check():
                async with httpx.AsyncClient() as http:
                    r = await http.post(
                        BASE_URL,
                        json={
                            "jsonrpc": "2.0", "id": 1, "method": "initialize",
                            "params": {
                                "protocolVersion": "2024-11-05", "capabilities": {},
                                "clientInfo": {"name": "test", "version": "1.0"},
                            },
                        },
                        headers=HEADERS,
                    )
                    return r.status_code
            if asyncio.run(check()) == 200:
                return
        except (httpx.HTTPError, OSError):
            time.sleep(0.1)
    raise RuntimeError("Server did not start in time")


@pytest.fixture(scope="session")
def http_server():
    """Serve the production app with uvicorn in a background thread.

    The thread runs its own event loop, independent of the test loop.
    """
    def run_server():
        app = mcp.streamable_http_app()
        uvicorn.run(app, host="127.0.0.1", port=8999, log_level="warning")

    thread = threading.Thread(target=run_server, daemon=True)
    thread.start()
    _wait_for_server()
    yield BASE_URL
    # The thread is a daemon; it stops when the process exits.


@pytest.mark.asyncio
async def test_initialize_and_tools_list(http_server):
    """Real MCP initialize + tools/list over HTTP: exactly 25 tools."""
    async with httpx.AsyncClient() as http:
        r = await http.post(
            http_server,
            json={
                "jsonrpc": "2.0", "id": 1, "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05", "capabilities": {},
                    "clientInfo": {"name": "test", "version": "1.0"},
                },
            },
            headers=HEADERS,
        )
        assert r.status_code == 200

        # notifications/initialized (stateless: no session needed)
        r = await http.post(
            http_server,
            json={"jsonrpc": "2.0", "method": "notifications/initialized"},
            headers=HEADERS,
        )
        assert r.status_code == 202

        r = await http.post(
            http_server,
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            headers=HEADERS,
        )
        assert r.status_code == 200
        data = _parse_sse(r.text, 2)
        tools = data["result"]["tools"]
        assert len(tools) == 25
        names = {t["name"] for t in tools}
        assert "check_receiver_connection" in names
        assert "switch_to_channel_by_name" in names


@pytest.mark.asyncio
async def test_tools_call_invalid_tool(http_server):
    """A tools/call with an unknown tool returns an error result."""
    async with httpx.AsyncClient() as http:
        r = await http.post(
            http_server,
            json={
                "jsonrpc": "2.0", "id": 3, "method": "tools/call",
                "params": {"name": "nonexistent_tool", "arguments": {}},
            },
            headers=HEADERS,
        )
        assert r.status_code == 200
        data = _parse_sse(r.text, 3)
        assert data["result"]["isError"] is True
        assert "Unknown tool" in data["result"]["content"][0]["text"]


@pytest.mark.asyncio
async def test_tools_call_with_mocked_receiver(http_server, monkeypatch):
    """A real tool call over HTTP with the receiver client mocked."""
    monkeypatch.setattr(
        "mcp_tvbox.tools.receiver.get",
        lambda path, params=None: "<e2response><about><title>TestBox</title></about></e2response>",
    )
    async with httpx.AsyncClient() as http:
        r = await http.post(
            http_server,
            json={
                "jsonrpc": "2.0", "id": 4, "method": "tools/call",
                "params": {"name": "check_receiver_connection", "arguments": {}},
            },
            headers=HEADERS,
        )
        assert r.status_code == 200
        data = _parse_sse(r.text, 4)
        assert data["result"]["isError"] is False


@pytest.mark.asyncio
async def test_server_shutdown_closes_client(http_server):
    """The HTTP client is closed when the server shuts down.

    The lifespan closes the client via close_client(); verify the client
    is closed after a regular shutdown.
    """
    async with httpx.AsyncClient() as http:
        r = await http.post(
            http_server,
            json={
                "jsonrpc": "2.0", "id": 5, "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05", "capabilities": {},
                    "clientInfo": {"name": "test", "version": "1.0"},
                },
            },
            headers=HEADERS,
        )
        assert r.status_code == 200

    # Trigger a regular shutdown via the lifespan and verify the client closes
    from mcp_tvbox.server import _lifespan

    async with _lifespan(None):
        pass
    assert client._http_client.is_closed


@pytest.mark.asyncio
async def test_disallowed_host_rejected():
    """A request with a disallowed Host header is rejected (421).

    Uses a fresh FastMCP instance (the shared one already ran its session
    manager in the http_server fixture).
    """
    from mcp.server.fastmcp import FastMCP
    from mcp.server.transport_security import TransportSecuritySettings

    fresh = FastMCP(
        "test",
        host="127.0.0.1",
        port=8998,
        streamable_http_path="/mcp",
        stateless_http=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=["127.0.0.1:8999", "localhost:8999"],
            allowed_origins=["http://127.0.0.1:8999", "http://localhost:8999"],
        ),
    )
    app = fresh.streamable_http_app()
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=8998, log_level="warning")
    )
    task = asyncio.create_task(server.serve())
    for _ in range(50):
        if server.started:
            break
        await asyncio.sleep(0.1)
    assert server.started

    async with httpx.AsyncClient() as http:
        r = await http.post(
            "http://127.0.0.1:8998/mcp",
            json={
                "jsonrpc": "2.0", "id": 1, "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05", "capabilities": {},
                    "clientInfo": {"name": "test", "version": "1.0"},
                },
            },
            headers={"Accept": "application/json, text/event-stream", "Host": "evil.example.com"},
        )
        assert r.status_code == 421

    server.should_exit = True
    await task