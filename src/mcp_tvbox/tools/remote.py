"""Remote control tools: keys, volume, mute.

Moved verbatim from the original script (sections "Remote control tools",
"Volume tools" and "Generic remote control").
"""

from __future__ import annotations

from mcp_tvbox.client import get
from mcp_tvbox.helpers.xml import action_result

KEYS = {
    "OK": 352,
    "EXIT": 174,
    "MENU": 139,
    "INFO": 358,
    "EPG": 365,
    "UP": 103,
    "DOWN": 108,
    "LEFT": 105,
    "RIGHT": 106,
    "CHANNEL_UP": 402,
    "CHANNEL_DOWN": 403,
    "PLAY": 207,
    "PAUSE": 119,
    "STOP": 128,
    "REWIND": 168,
    "FAST_FORWARD": 208,
    "RED": 398,
    "GREEN": 399,
    "YELLOW": 400,
    "BLUE": 401,
    "0": 11,
    "1": 2,
    "2": 3,
    "3": 4,
    "4": 5,
    "5": 6,
    "6": 7,
    "7": 8,
    "8": 9,
    "9": 10,
}


VOLUME_KEYS = {
    "UP": 115,
    "DOWN": 114,
    "MUTE": 113,
}


def volume_up() -> dict[str, str]:
    """Increase receiver volume by one step."""

    return action_result(
        get(
            "/web/remotecontrol",
            {"command": VOLUME_KEYS["UP"]},
        )
    )


def volume_down() -> dict[str, str]:
    """Decrease receiver volume by one step."""

    return action_result(
        get(
            "/web/remotecontrol",
            {"command": VOLUME_KEYS["DOWN"]},
        )
    )


def toggle_mute() -> dict[str, str]:
    """Toggle receiver mute state."""

    return action_result(
        get(
            "/web/remotecontrol",
            {"command": VOLUME_KEYS["MUTE"]},
        )
    )


def press_remote_key(
    key: str,
) -> dict[str, str]:
    """Send one supported remote-control key to the receiver. Use a key name such as OK, EXIT, MENU, EPG, PLAY, PAUSE or STOP; unsupported names are rejected."""

    if not isinstance(key, str) or not key.strip():
        raise ValueError("key must be a non-empty string")

    normalized = (
        key.strip()
        .upper()
        .replace(" ", "_")
        .replace("-", "_")
    )

    if normalized not in KEYS:
        raise ValueError(
            "Unsupported key. Supported: "
            + ", ".join(KEYS)
        )

    return action_result(
        get(
            "/web/remotecontrol",
            {"command": KEYS[normalized]},
        )
    )