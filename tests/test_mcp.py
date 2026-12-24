"""Tests for MCP registration and tool visibility behaviour.

All tools are registered directly. No visibility filtering,
no search_tools, no execute_tool.
"""

import asyncio

import pytest

from mcp_tvbox.registry import register_all_tools
from mcp_tvbox.server import mcp


def _tool_names():
    register_all_tools()
    tools = asyncio.run(mcp.list_tools())
    return {tool.name for tool in tools}


def test_all_tools_registered():
    """All 25 tools are registered and visible in tools/list."""
    names = _tool_names()
    expected = {
        "check_receiver_connection",
        "get_current_channel_and_program",
        "set_standby",
        "list_bouquets",
        "list_channels",
        "switch_channel",
        "switch_to_channel_by_name",
        "get_epg_for_service",
        "search_epg",
        "watch_now",
        "list_timers",
        "create_timer_by_event",
        "create_timer_by_name",
        "delete_timer",
        "delete_timer_by_name",
        "list_recordings",
        "play_recording",
        "play_last_recording",
        "play_recording_by_title",
        "delete_recording",
        "delete_recording_by_title",
        "press_remote_key",
        "volume_up",
        "volume_down",
        "toggle_mute",
    }
    assert names == expected


def test_no_visibility_filtering():
    """All tools are visible; no search_tools or execute_tool."""
    names = _tool_names()
    # volume_up/down/toggle_mute are now visible (no DISABLED_TOOLS filtering).
    assert "volume_up" in names
    assert "volume_down" in names
    assert "toggle_mute" in names
    # search_tools and execute_tool are removed.
    assert "search_tools" not in names
    assert "execute_tool" not in names


def test_delete_recording_visible_but_protected():
    """delete_recording is visible but requires TVBOX_ENABLE_DELETE_RECORDING."""
    names = _tool_names()
    assert "delete_recording" in names
    assert "delete_recording_by_title" in names
    # The protection is at runtime, not registration.
    # (Tested in test_recordings.py)