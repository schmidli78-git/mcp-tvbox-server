"""EPG tools: per-service EPG, search, watch now.

Moved verbatim from the original script (section "EPG tools").
"""

from __future__ import annotations

import time
from typing import Annotated, Any

from pydantic import Field

from mcp_tvbox.client import get
from mcp_tvbox.helpers.formatting import (
    fmt_time,
    norm,
    with_event_times,
)
from mcp_tvbox.helpers.xml import records
from mcp_tvbox.tools.channels import switch_channel


def get_epg_for_service(
    service_reference: str,
    start_unix: int | None = None,
    hours: Annotated[int, Field(ge=1, le=48)] = 6,
    limit: Annotated[int, Field(ge=1, le=100)] = 20,
    offset: Annotated[int, Field(ge=0)] = 0,
) -> dict[str, Any]:
    """Get paginated EPG events for one service over a time window.

    start_unix is the Unix timestamp for the beginning of the query. If
    omitted, the current time is used. hours must be between 1 and 48.
    Event descriptions are limited to 300 characters.
    """

    if not isinstance(service_reference, str) or not service_reference.strip():
        raise ValueError("service_reference must not be empty")
    if not 1 <= hours <= 48:
        raise ValueError("hours must be between 1 and 48")
    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
    if offset < 0:
        raise ValueError("offset must be >= 0")

    start = int(start_unix if start_unix is not None else time.time())
    xml = get(
        "/web/epgservice",
        {
            "sRef": service_reference.strip(),
            "time": start,
            "endTime": hours * 60,
        },
    )

    items = []
    for row in records(xml, "e2event"):
        item = with_event_times(row)
        description = (
            row.get("eventdescription")
            or row.get("eventdescriptionextended")
            or ""
        )
        item["description"] = description[:300]
        if "eventdescription" in item:
            item["eventdescription"] = item["eventdescription"][:300]
        if "eventdescriptionextended" in item:
            item["eventdescriptionextended"] = item["eventdescriptionextended"][:300]
        item["event_id"] = str(
            row.get("eventid") or row.get("event_id") or ""
        )
        items.append(item)

    items.sort(key=lambda item: int(item.get("eventstart") or 0))
    total = len(items)
    page = items[offset:offset + limit]

    return {
        "items": page,
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": offset + len(page) < total,
    }


def search_epg(
    query: str,
    only_upcoming: bool = True,
    within_hours: Annotated[int | None, Field(ge=1, le=336)] = None,
    limit: Annotated[int, Field(ge=1, le=100)] = 10,
    offset: Annotated[int, Field(ge=0)] = 0,
    channel: str | None = None,
) -> dict[str, Any]:
    """Search the receiver's EPG for programmes by title or search term, across channels or on one optional channel.

    only_upcoming excludes programmes that have already ended. within_hours
    restricts programme start times to the next 1..336 hours. Results are
    sorted by start time and include event_id, service_reference, start_unix
    and end_unix, which can be passed unchanged to create_timer_by_event.
    Descriptions are limited to 300 characters. limit and offset paginate
    the filtered results.
    """

    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must not be empty")
    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
    if offset < 0:
        raise ValueError("offset must be >= 0")
    if within_hours is not None and not 1 <= within_hours <= 336:
        raise ValueError("within_hours must be between 1 and 336")
    if channel is not None and not isinstance(channel, str):
        raise ValueError("channel must be a string or None")

    now = int(time.time())
    params: dict[str, Any] = {"search": query.strip()}
    if within_hours is not None:
        params["endtime"] = now + within_hours * 3600

    rows = records(get("/web/epgsearch", params), "e2event")
    normalized_channel = (
        norm(channel) if channel and channel.strip() else None
    )
    results: list[dict[str, Any]] = []

    for row in rows:
        try:
            start = int(row.get("eventstart") or 0)
            duration = int(row.get("eventduration") or 0)
        except (TypeError, ValueError):
            continue

        end = start + duration
        if only_upcoming and end <= now:
            continue
        if within_hours is not None and start > now + within_hours * 3600:
            continue

        channel_name = row.get("eventservicename", "")
        if normalized_channel and normalized_channel not in norm(channel_name):
            continue

        description = (
            row.get("eventdescription")
            or row.get("eventdescriptionextended")
            or ""
        )
        results.append({
            "event_id": str(row.get("eventid") or row.get("event_id") or ""),
            "channel": channel_name,
            "service_reference": row.get("eventservicereference", ""),
            "title": row.get("eventtitle", ""),
            "description": description[:300],
            "start_unix": start,
            "end_unix": end,
            "start_time": fmt_time(start),
            "end_time": fmt_time(end),
            "duration_min": duration // 60,
            "running": start <= now < end,
        })

    results.sort(key=lambda item: item["start_unix"])
    total = len(results)
    page = results[offset:offset + limit]

    return {
        "items": page,
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": offset + len(page) < total,
    }


def watch_now(
    query: str,
) -> dict[str, Any]:
    """Switch to the channel currently broadcasting a programme with the given title. Exact title matches take priority. If several channels broadcast a match, nothing is changed; choose one and call switch_channel with its service_reference."""

    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must not be empty")

    epg_result = search_epg(query, only_upcoming=False, limit=100)
    running = [item for item in epg_result["items"] if item.get("running")]

    query_norm = norm(query)
    exact = [
        item for item in running
        if norm(item.get("title", "")) == query_norm
    ]
    running = exact or running

    if not running:
        return {
            "status": "not_found",
            "query": query,
            "hint": "No running programme matches the search.",
        }

    if len(running) > 1:
        return {
            "status": "ambiguous",
            "matches": [
                {
                    "channel": item["channel"],
                    "title": item["title"],
                    "service_reference": item["service_reference"],
                    "start_time": item["start_time"],
                }
                for item in running[:10]
            ],
            "hint": "Call switch_channel with the selected service_reference.",
        }

    item = running[0]
    result = switch_channel(item["service_reference"])
    return {
        "channel": item["channel"],
        "programme": item["title"],
        **result,
    }