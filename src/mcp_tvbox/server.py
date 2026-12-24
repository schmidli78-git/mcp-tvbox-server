"""FastMCP server instance and transport configuration.

Phase 3: All tools are registered directly via regular FastMCP mechanisms.
No custom visibility filtering, no TVBoxFastMCP subclass.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from mcp_tvbox.client import close_client
from mcp_tvbox.config import (
    ALLOWED_HOSTS,
    ALLOWED_ORIGINS,
    MCP_HOST,
    MCP_PATH,
    MCP_PORT,
)


@asynccontextmanager
async def _lifespan(app):
    """Close the HTTP client when the server shuts down.

    The close runs in a finally block so the client is also closed when
    the server shuts down because of an error.
    """
    try:
        yield
    finally:
        close_client()


mcp = FastMCP(
    "mcp_tvbox_server",
    host=MCP_HOST,
    port=MCP_PORT,
    streamable_http_path=MCP_PATH,
    stateless_http=True,
    lifespan=_lifespan,
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=ALLOWED_HOSTS,
        allowed_origins=ALLOWED_ORIGINS,
    ),
)