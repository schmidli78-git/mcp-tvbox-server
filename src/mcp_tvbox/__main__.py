"""Entry point: python -m mcp_tvbox."""

from __future__ import annotations

import argparse

from mcp_tvbox import __version__
from mcp_tvbox.registry import register_all_tools
from mcp_tvbox.server import mcp


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="mcp-tvbox-server",
        description="MCP server for Enigma2 receivers (VU+, OpenATV) via OpenWebif",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args()
    del args  # only --version is handled here

    # Register all tools before starting the server.
    register_all_tools()
    mcp.run(transport="streamable-http")


if __name__ == "__main__":
    main()