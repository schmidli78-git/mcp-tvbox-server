"""Tool registry: central, simple registration via regular FastMCP.

Phase 3: All tools are registered directly. No visibility logic,
no search_tools, no execute_tool, no custom filtering.
"""

from __future__ import annotations

from collections.abc import Callable

from mcp_tvbox.server import mcp


def register_tool(fn: Callable) -> Callable:
    """Register a tool directly with FastMCP.

    This is a thin wrapper around mcp.tool() for consistency.
    The tool function's docstring becomes the tool description.
    """
    return mcp.tool()(fn)


def register_all_tools() -> None:
    """Register all tool modules with the FastMCP server.

    Imports each tool module and registers all public functions
    that are intended to be MCP tools.
    """
    from mcp_tvbox.tools import (
        channels,
        epg,
        receiver,
        recordings,
        remote,
        timers,
    )

    # Receiver tools
    register_tool(receiver.check_receiver_connection)
    register_tool(receiver.get_current_channel_and_program)
    register_tool(receiver.set_standby)

    # Channel tools
    register_tool(channels.list_bouquets)
    register_tool(channels.list_channels)
    register_tool(channels.switch_channel)
    register_tool(channels.switch_to_channel_by_name)

    # EPG tools
    register_tool(epg.get_epg_for_service)
    register_tool(epg.search_epg)
    register_tool(epg.watch_now)

    # Timer tools
    register_tool(timers.list_timers)
    register_tool(timers.create_timer_by_event)
    register_tool(timers.create_timer_by_name)
    register_tool(timers.delete_timer)
    register_tool(timers.delete_timer_by_name)

    # Recording tools
    register_tool(recordings.list_recordings)
    register_tool(recordings.play_recording)
    register_tool(recordings.play_last_recording)
    register_tool(recordings.play_recording_by_title)
    register_tool(recordings.delete_recording)
    register_tool(recordings.delete_recording_by_title)

    # Remote control tools
    register_tool(remote.press_remote_key)
    register_tool(remote.volume_up)
    register_tool(remote.volume_down)
    register_tool(remote.toggle_mute)