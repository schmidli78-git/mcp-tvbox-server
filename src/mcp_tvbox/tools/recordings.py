"""Recording tools: list, play, delete.

Moved verbatim from the original script (sections "Recording helpers"
and "Recording tools").

Note: the delete opt-in check (TOOL_REGISTRY visibility) is handled in
registry/server during Phase 3; here the pure tool functions are kept.
"""

from __future__ import annotations

import logging
import os
import time
from typing import Annotated, Any

from pydantic import Field

from mcp_tvbox.client import get
from mcp_tvbox.config import MOVIE_DIR
from mcp_tvbox.helpers.formatting import (
    norm,
    parse_recording_duration,
)
from mcp_tvbox.helpers.xml import action_result, records

logger = logging.getLogger("TVBoxMCPServer")

# Delete opt-in: check environment variable directly.
_DELETE_ENABLED = os.getenv("TVBOX_ENABLE_DELETE_RECORDING", "0").strip().casefold() in ("1", "true", "yes")


def _find_recording(
    filename: str,
) -> dict[str, str]:
    """
    Find a recording by its exact filename.

    The filename must be returned by list_recordings and must be located
    inside the configured movie directory.
    """

    if not isinstance(filename, str) or not filename.strip():
        raise ValueError("filename must be a non-empty string")

    requested = os.path.normpath(filename.strip())
    movie_dir = os.path.abspath(MOVIE_DIR)
    requested_path = os.path.abspath(requested)

    try:
        common_path = os.path.commonpath(
            [movie_dir, requested_path]
        )
    except ValueError as exc:
        raise ValueError(
            "filename is outside the configured recording directory"
        ) from exc

    if (
        common_path != movie_dir
        or requested_path == movie_dir
    ):
        raise ValueError(
            "filename is outside the configured recording directory"
        )

    recordings = _all_recordings()

    matches = [
        recording
        for recording in recordings
        if (
            recording.get("filename")
            and os.path.normpath(recording["filename"]) == requested_path
        )
    ]

    if not matches:
        raise ValueError(
            "Recording not found. Use the exact filename returned by list_recordings."
        )

    if len(matches) > 1:
        raise RuntimeError(
            "Multiple recordings returned the same filename; refusing to continue."
        )

    recording = matches[0]

    if not recording.get("service_reference"):
        raise RuntimeError(
            "Recording has no service reference; cannot perform this action."
        )

    return recording


def _all_recordings() -> list[dict[str, Any]]:
    """Fetch and normalize every recording from the configured movie directory."""

    raw_recordings = records(
        get(
            "/web/movielist",
            {"dirname": MOVIE_DIR},
        ),
        "e2movie",
    )

    result: list[dict[str, Any]] = []
    movie_dir = os.path.abspath(MOVIE_DIR)

    for raw in raw_recordings:
        raw_filename = (
            raw.get("filename")
            or raw.get("file")
            or raw.get("filenamewithpath")
            or ""
        ).strip()
        if not raw_filename:
            continue

        filename = os.path.abspath(
            raw_filename
            if os.path.isabs(raw_filename)
            else os.path.join(movie_dir, raw_filename)
        )
        try:
            if os.path.commonpath([movie_dir, filename]) != movie_dir:
                logger.warning("Ignoring recording outside configured movie directory")
                continue
        except ValueError:
            continue

        timestamp_value = raw.get("time") or raw.get("recordingtime") or ""
        try:
            timestamp = int(float(timestamp_value))
            recording_date = time.strftime(
                "%Y-%m-%d %H:%M:%S",
                time.localtime(timestamp),
            )
        except (TypeError, ValueError, OverflowError, OSError):
            recording_date = str(timestamp_value)

        duration_value = raw.get("length") or raw.get("duration") or "0"
        duration = parse_recording_duration(duration_value)

        size_value = raw.get("filesize") or raw.get("size") or "0"
        try:
            size = int(float(size_value))
        except (TypeError, ValueError):
            size = 0

        result.append({
            "filename": filename,
            "title": raw.get("title") or raw.get("name") or os.path.basename(filename),
            "description": raw.get("description") or "",
            "recording_date": recording_date,
            "duration": duration,
            "size": size,
            "service_reference": raw.get("servicereference") or raw.get("reference") or "",
            "servicename": raw.get("servicename") or raw.get("channel") or "",
        })

    result.sort(
        key=lambda item: item.get("recording_date", ""),
        reverse=True,
    )
    return result


def list_recordings(
    title: str | None = None,
    channel: str | None = None,
    date_from: str | None = None,
    date_until: str | None = None,
    limit: Annotated[int, Field(ge=1, le=100)] = 20,
    offset: Annotated[int, Field(ge=0)] = 0,
) -> dict[str, Any]:
    """List recordings with optional title, channel and inclusive date filters. Title and channel use case-insensitive partial matching. Dates use YYYY-MM-DD. Results are filtered before pagination. Each item includes the exact filename, title, description, recording date, duration, size, service_reference and channel name. Use the filename with play_recording."""

    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
    if offset < 0:
        raise ValueError("offset must not be negative")

    def parse_filter_date(value: str | None, name: str) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            return None
        try:
            parsed = time.strptime(normalized, "%Y-%m-%d")
            if time.strftime("%Y-%m-%d", parsed) != normalized:
                raise ValueError
        except (TypeError, ValueError, OverflowError):
            raise ValueError(f"{name} must use YYYY-MM-DD") from None
        return normalized

    start_date = parse_filter_date(date_from, "date_from")
    end_date = parse_filter_date(date_until, "date_until")
    if start_date and end_date and start_date > end_date:
        raise ValueError("date_from must be on or before date_until")

    title_query = norm(title.strip()) if isinstance(title, str) and title.strip() else ""
    channel_query = norm(channel.strip()) if isinstance(channel, str) and channel.strip() else ""

    recordings = _all_recordings()
    filtered: list[dict[str, Any]] = []

    for recording in recordings:
        if title_query and title_query not in norm(str(recording.get("title", ""))):
            continue
        if channel_query and channel_query not in norm(str(recording.get("servicename", ""))):
            continue

        if start_date or end_date:
            recording_date = str(recording.get("recording_date", ""))
            recorded_day = recording_date[:10]
            try:
                parsed_day = time.strptime(recorded_day, "%Y-%m-%d")
                if time.strftime("%Y-%m-%d", parsed_day) != recorded_day:
                    continue
            except (TypeError, ValueError, OverflowError):
                continue
            if start_date and recorded_day < start_date:
                continue
            if end_date and recorded_day > end_date:
                continue

        filtered.append(recording)

    total = len(filtered)
    items = filtered[offset:offset + limit]

    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": offset + len(items) < total,
    }


def play_recording(
    filename: str,
) -> dict[str, Any]:
    """Start playback of a recording using its exact filename from list_recordings. The file must be inside the configured recording directory; do not pass a path or an approximate title."""

    recording = _find_recording(filename)

    result = action_result(
        get(
            "/web/zap",
            {"sRef": recording["service_reference"]},
        )
    )

    return {
        "status": "request_sent",
        "title": recording.get("title", ""),
        "channel": recording.get("servicename", ""),
        "filename": recording["filename"],
        **result,
    }


def play_last_recording() -> dict[str, Any]:
    """Play the most recently completed recording from the configured movie directory. No filename is required. Currently running or not reliably dated recordings are not selected."""

    recordings = _all_recordings()
    now = time.time()
    completed_recordings: list[dict[str, Any]] = []

    for recording in recordings:
        duration = recording.get("duration", 0)
        recording_date = recording.get("recording_date", "")
        service_reference = recording.get("service_reference", "")

        if not isinstance(duration, (int, float)) or duration <= 0:
            continue
        if not service_reference:
            continue

        try:
            start_time = time.mktime(
                time.strptime(recording_date, "%Y-%m-%d %H:%M:%S")
            )
        except (TypeError, ValueError, OverflowError, OSError):
            continue

        # A recording is considered completed only when its start time plus
        # the reported duration is already in the past.
        if start_time + duration < now:
            completed_recordings.append(recording)

    if not completed_recordings:
        raise ValueError("No completed recording is available to play.")

    latest = max(
        completed_recordings,
        key=lambda item: item.get("recording_date", ""),
    )
    result = play_recording(latest["filename"])
    return {
        **result,
        "selection": "latest_completed_recording",
    }


def delete_recording(
    filename: str,
) -> dict[str, Any]:
    """Delete a recorded file using its exact filename from list_recordings. The file must be inside the configured recording directory; do not pass a path or an approximate title. No force deletion is used."""

    # Phase 3: Delete opt-in check.
    if not _DELETE_ENABLED:
        raise RuntimeError(
            "Deleting recordings is disabled; set TVBOX_ENABLE_DELETE_RECORDING=1 to allow it."
        )

    recording = _find_recording(filename)

    result = action_result(
        get(
            "/web/moviedelete",
            {
                "sRef": recording["service_reference"],
            },
        )
    )

    return {
        "status": "request_sent",
        "deleted": recording.get("title", ""),
        "channel": recording.get("servicename", ""),
        "filename": recording["filename"],
        **result,
    }


def play_recording_by_title(
    title: str,
) -> dict[str, Any]:
    """Find a recording by title and play it when exactly one matches. Partial title matching is supported; exact title matches take priority. If several recordings match, nothing is played; choose one and call play_recording with its filename."""

    if not isinstance(title, str) or not title.strip():
        raise ValueError("title must be a non-empty string")

    query = norm(title)
    result = list_recordings(title=title, limit=100)
    matches = result["items"]

    exact = [
        item for item in matches
        if norm(str(item.get("title", ""))) == query
    ]
    matches = exact or matches

    if not matches:
        return {
            "status": "not_found",
            "query": title,
            "hint": "Call list_recordings to see available recordings.",
        }

    if len(matches) > 1:
        return {
            "status": "ambiguous",
            "matches": [
                {"filename": item["filename"], "title": item.get("title", "")}
                for item in matches[:10]
            ],
            "hint": "Call play_recording with the exact filename.",
        }

    recording = matches[0]
    return {
        "title": recording.get("title", ""),
        **play_recording(recording["filename"]),
    }


def delete_recording_by_title(
    title: str,
) -> dict[str, Any]:
    """Find a recording by title and delete it only when exactly one matches. Partial title matching is supported; exact matches take priority. If several recordings match, nothing is deleted; choose one and call delete_recording with its filename. Requires TVBOX_ENABLE_DELETE_RECORDING, like delete_recording itself."""

    if not isinstance(title, str) or not title.strip():
        raise ValueError("title must be a non-empty string")

    # Phase 3: Delete opt-in check moved here from registry.
    # The original script checked TOOL_REGISTRY visibility; now we check
    # the environment variable directly.
    if os.getenv("TVBOX_ENABLE_DELETE_RECORDING", "0").strip().casefold() not in ("1", "true", "yes"):
        raise RuntimeError(
            "Deleting recordings is disabled; set TVBOX_ENABLE_DELETE_RECORDING=1 to allow it."
        )

    query = norm(title)
    result = list_recordings(title=title, limit=100)
    matches = result["items"]

    exact = [
        item for item in matches
        if norm(str(item.get("title", ""))) == query
    ]
    matches = exact or matches

    if not matches:
        return {
            "status": "not_found",
            "query": title,
            "hint": "Call list_recordings to see available recordings.",
        }

    if len(matches) > 1:
        return {
            "status": "ambiguous",
            "matches": [
                {"filename": item["filename"], "title": item.get("title", "")}
                for item in matches[:10]
            ],
            "hint": "Call delete_recording with the exact filename.",
        }

    recording = matches[0]
    return {
        "title": recording.get("title", ""),
        **delete_recording(recording["filename"]),
    }