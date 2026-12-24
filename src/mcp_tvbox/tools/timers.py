"""Timer tools: list, create, delete.

Moved verbatim from the original script (section "Timer tools").
"""

from __future__ import annotations

import time
from typing import Annotated, Any, Literal

from pydantic import Field

from mcp_tvbox.client import get
from mcp_tvbox.config import MOVIE_DIR
from mcp_tvbox.helpers.formatting import (
    norm,
    with_timer_times,
)
from mcp_tvbox.helpers.xml import action_result, records
from mcp_tvbox.tools.epg import search_epg


def list_timers(
    title: str | None = None,
    channel: str | None = None,
    date_from: str | None = None,
    date_until: str | None = None,
    include_completed: bool = False,
    limit: Annotated[int, Field(ge=1, le=100)] = 20,
    offset: Annotated[int, Field(ge=0)] = 0,
) -> dict[str, Any]:
    """List scheduled recording and zap timers with optional title, channel and date filters.

    Title and channel use case-insensitive partial matching. By default,
    returns upcoming and currently running timers. Set include_completed=true
    to include completed timers. Dates use YYYY-MM-DD in the
    receiver/container local timezone. Each item contains the exact
    service_reference, start_unix and end_unix required by delete_timer.
    Results are filtered before pagination; use limit and offset to paginate.
    """

    if not 1 <= limit <= 100:
        raise ValueError("limit must be 1..100")
    if offset < 0:
        raise ValueError("offset must be >= 0")

    try:
        from_date = time.strptime(date_from, "%Y-%m-%d") if date_from else None
        until_date = time.strptime(date_until, "%Y-%m-%d") if date_until else None
    except ValueError as exc:
        raise ValueError("date_from and date_until must use YYYY-MM-DD") from exc

    if from_date and until_date and from_date > until_date:
        raise ValueError("date_from must not be later than date_until")

    now = int(time.time())
    title_query = norm(title) if title and title.strip() else ""
    channel_query = norm(channel) if channel and channel.strip() else ""
    items = []

    for raw in records(get("/web/timerlist"), "e2timer"):
        timer = with_timer_times(raw)
        begin = int(timer.get("start_unix") or 0)
        end = int(timer.get("end_unix") or 0)
        state = str(timer.get("state") or "").strip()
        disabled = str(timer.get("disabled") or "0").strip().casefold() in ("1", "true", "yes")
        channel_name = timer.get("servicename", "")

        if begin <= 0 or end <= begin:
            continue

        # Enigma2 states: 0 waiting, 1 prepared, 2 running, 3 ended.
        # Time bounds are also checked because some images expose incomplete
        # state fields.
        if disabled:
            status = "disabled"
        elif state == "2" or begin <= now < end:
            status = "running"
        elif state == "3" or end <= now:
            status = "completed"
        elif state == "1":
            status = "preparing"
        else:
            status = "upcoming"

        timer["status"] = status
        timer["channel"] = channel_name
        # Preserve the original source fields for matching before normalizing
        # the public output title.
        timer_title_fields = (
            timer.get("title"),
            timer.get("name"),
            timer.get("eventtitle"),
        )
        timer_title = str(
            timer.get("name")
            or timer.get("title")
            or timer.get("eventtitle")
            or ""
        )
        timer["title"] = timer_title

        if not include_completed and status in ("completed", "failed"):
            continue
        if title_query and not any(
            title_query in norm(value)
            for value in timer_title_fields
            if isinstance(value, str) and value.strip()
        ):
            continue
        if channel_query and channel_query not in norm(channel_name):
            continue

        timer_date = time.localtime(begin)
        if from_date and timer_date[:3] < from_date[:3]:
            continue
        if until_date and timer_date[:3] > until_date[:3]:
            continue

        items.append(timer)

    items.sort(key=lambda item: item["start_unix"])
    total = len(items)

    page = items[offset:offset + limit]

    return {
        "items": page,
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": offset + len(page) < total,
    }


def create_timer_by_event(
    event_id: str,
    service_reference: str,
    start_unix: int,
    end_unix: int,
    title: str,
    description: str = "",
    pre_padding_min: Annotated[int, Field(ge=0, le=30)] = 2,
    post_padding_min: Annotated[int, Field(ge=0, le=60)] = 5,
) -> dict[str, Any]:
    """Create a recording timer for one specifically selected EPG broadcast.

    Copy event_id, service_reference, start_unix and end_unix unchanged from
    a search_epg result. pre_padding_min and post_padding_min add recording
    time before and after the programme. The event is not searched again, so
    the selected broadcast cannot silently change.
    """

    if not isinstance(event_id, str) or not event_id.strip():
        raise ValueError("event_id must not be empty")

    if not isinstance(service_reference, str) or not service_reference.strip():
        raise ValueError("service_reference must not be empty")

    if end_unix <= start_unix:
        raise ValueError("end_unix must be later than start_unix")

    if not 0 <= pre_padding_min <= 30 or not 0 <= post_padding_min <= 60:
        raise ValueError(
            "pre_padding_min must be 0..30 and post_padding_min 0..60"
        )

    now = int(time.time())
    if end_unix <= now:
        raise ValueError("The selected programme has already ended")

    begin = max(int(start_unix) - pre_padding_min * 60, now)
    end = int(end_unix) + post_padding_min * 60

    params = {
        "sRef": service_reference.strip(),
        "begin": begin,
        "end": end,
        "name": title,
        "description": description,
        "eit": event_id.strip(),
        "justplay": 0,
        "afterevent": 3,
        "dirname": MOVIE_DIR,
        "tags": "",
    }

    result = action_result(get("/web/timeradd", params))
    return {
        "recording": title,
        "event_id": event_id,
        "service_reference": service_reference,
        "start_unix": int(start_unix),
        "end_unix": int(end_unix),
        "begin_unix": begin,
        "recording_end_unix": end,
        **result,
    }


def create_timer_by_name(
    query: str,
    channel: str | None = None,
    pre_padding_min: Annotated[int, Field(ge=0, le=30)] = 2,
    post_padding_min: Annotated[int, Field(ge=0, le=60)] = 5,
    which: Literal["ask", "next"] = "ask",
) -> dict[str, Any]:
    """Find an upcoming EPG programme by title and create a recording timer.

    Optional channel narrows the search. which='ask' refuses ambiguous matches;
    which='next' selects the earliest upcoming event only when multiple exact
    title matches exist (useful for recurring programmes).
    """

    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must not be empty")

    if not 0 <= pre_padding_min <= 30 or not 0 <= post_padding_min <= 60:
        raise ValueError(
            "pre_padding_min must be 0..30 and post_padding_min 0..60"
        )

    epg_result = search_epg(
        query,
        only_upcoming=True,
        limit=100,
        channel=channel,
    )
    hits = [
        hit
        for hit in epg_result["items"]
        if not hit["running"]
    ]

    normalized_query = norm(query)
    exact = [hit for hit in hits if norm(hit["title"]) == normalized_query]
    if exact:
        hits = exact

    if not hits:
        return {
            "status": "not_found",
            "query": query,
            "hint": "No upcoming programme matches the search.",
        }

    if len(hits) > 1 and which == "next" and exact:
        hits = [min(hits, key=lambda hit: int(hit["start_unix"]))]

    if len(hits) > 1:
        return {
            "status": "ambiguous",
            "count": len(hits),
            "matches": [
                {
                    "event_id": hit["event_id"],
                    "service_reference": hit["service_reference"],
                    "title": hit["title"],
                    "channel": hit["channel"],
                    "start_unix": hit["start_unix"],
                    "end_unix": hit["end_unix"],
                    "start_time": hit["start_time"],
                    "end_time": hit["end_time"],
                }
                for hit in hits[:10]
            ],
            "hint": "Ask which broadcast is intended, then call create_timer_by_event with its exact event fields.",
        }

    hit = hits[0]
    if not hit["event_id"]:
        return {
            "status": "error",
            "reason": "The EPG result has no event_id; no timer was created.",
            "match": hit,
        }

    return create_timer_by_event(
        event_id=hit["event_id"],
        service_reference=hit["service_reference"],
        start_unix=hit["start_unix"],
        end_unix=hit["end_unix"],
        title=hit["title"],
        description=hit["description"],
        pre_padding_min=pre_padding_min,
        post_padding_min=post_padding_min,
    )


def delete_timer(
    service_reference: str,
    start_unix: int,
    end_unix: int,
) -> dict[str, str]:
    """Delete exactly one scheduled timer using its exact identifiers. Copy service_reference, start_unix and end_unix unchanged from list_timers; never infer or guess these values."""

    if not service_reference.strip():
        raise ValueError("service_reference must not be empty")

    if start_unix <= 0 or end_unix <= start_unix:
        raise ValueError("Invalid timer time range")

    return action_result(
        get(
            "/web/timerdelete",
            {
                "sRef": service_reference.strip(),
                "begin": start_unix,
                "end": end_unix,
            },
        )
    )


def delete_timer_by_name(
    title: str,
) -> dict[str, Any]:
    """Find a scheduled timer by programme title and delete it only when exactly one timer matches. Partial title matching is supported. If multiple timers match, nothing is deleted; choose one and call delete_timer with its exact identifiers."""

    if not isinstance(title, str) or not title.strip():
        raise ValueError("title must be a non-empty string")

    query = norm(title)

    matches = []
    offset = 0
    while True:
        timer_result = list_timers(
            include_completed=False,
            limit=100,
            offset=offset,
        )
        matches.extend(
            timer
            for timer in timer_result["items"]
            if any(
                query in norm(value)
                for value in (
                    timer.get("title"),
                    timer.get("name"),
                    timer.get("eventtitle"),
                )
                if isinstance(value, str) and value.strip()
            )
        )
        if not timer_result["has_more"]:
            break
        offset += timer_result["limit"]

    if not matches:
        return {
            "status": "not_found",
            "query": title,
            "hint": "Call list_timers to see existing timers.",
        }

    if len(matches) > 1:
        return {
            "status": "ambiguous",
            "matches": matches,
            "hint": (
                "Call delete_timer with service_reference, "
                "start_unix and end_unix from one result."
            ),
        }

    timer = matches[0]

    result = delete_timer(
        timer["service_reference"],
        timer["start_unix"],
        timer["end_unix"],
    )

    return {
        "deleted": timer.get("name", ""),
        "channel": timer.get("servicename", ""),
        **result,
    }