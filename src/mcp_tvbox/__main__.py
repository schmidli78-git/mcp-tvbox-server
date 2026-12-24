"""Entry point: python -m mcp_tvbox."""

from __future__ import annotations

from mcp_tvbox.registry import register_all_tools
from mcp_tvbox.server import mcp


def main() -> None:
    # Register all tools before starting the server.
    register_all_tools()
    mcp.run(transport="streamable-http")


if __name__ == "__main__":
    main()