"""Receiver tools: connection check, current channel/programme, standby.

Moved verbatim from the original script (sections "Receiver information"
and "Receiver tools").
"""

from __future__ import annotations

from typing import Any

import httpx

from mcp_tvbox.client import get
from mcp_tvbox.config import BOX_URL
from mcp_tvbox.helpers.xml import action_result, parse


def current_info() -> dict[str, str]:
    """Return current channel and programme information."""

    root = parse(get("/web/getcurrent"))

    fields = (
        "e2servicename",
        "e2servicereference",
        "e2eventtitle",
        "e2eventdescription",
        "e2eventstart",
        "e2eventduration",
        "e2eventcurrenttime",
        "e2eventremaining",
    )

    return {
        key.removeprefix("e2"): (
            root.findtext(f".//{key}") or ""
        ).strip()
        for key in fields
        if root.findtext(f".//{key}") is not None
    }


def check_receiver_connection() -> dict[str, Any]:
    """Check the receiver connection through OpenWebif. Returns reachable as a boolean and diagnostic details; credentials are never returned."""

    try:
        response = get("/web/about")
        return {
            "url": BOX_URL,
            "reachable": True,
            "response_excerpt": response[:400],
        }

    except (RuntimeError, httpx.RequestError) as exc:
        return {
            "url": BOX_URL,
            "reachable": False,
            "error": str(exc),
        }


def get_current_channel_and_program() -> dict[str, str]:
    """Get the channel currently tuned on the receiver and the programme playing now, including EPG start and end times."""

    return current_info()


def set_standby(
    standby: bool,
) -> dict[str, str]:
    """Change receiver power state. Set standby=true to enter standby, or standby=false to wake the receiver."""

    return action_result(
        get(
            "/web/powerstate",
            {"newstate": 5 if standby else 4},
        )
    )