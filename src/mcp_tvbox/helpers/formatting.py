"""Formatting helpers: normalisation, time formatting, duration parsing.

Moved verbatim from the original script. These are the shared helpers
used across the tool modules.
"""

from __future__ import annotations

import re
import time
from typing import Any

# German number words are normalized because they occur in channel names.

_NUMBER_WORDS = {
    "eins": "1",
    "zwei": "2",
    "drei": "3",
}


def normalize_service_record(
    row: dict[str, str],
    *,
    reference_field: str,
) -> dict[str, str]:
    """Add normalized name and reference fields to an OpenWebif service record."""

    name = (
        row.get("servicename")
        or row.get("name")
        or ""
    )

    reference = (
        row.get("servicereference")
        or row.get("reference")
        or ""
    )

    return {
        **row,
        "name": name,
        reference_field: reference,
    }


def fmt_time(ts: int) -> str:
    """
    Format Unix seconds as local time.

    Uses the container timezone. Set TZ, e.g. Europe/Zurich.
    """

    return time.strftime(
        "%Y-%m-%d %H:%M",
        time.localtime(ts),
    )


def with_event_times(
    row: dict[str, str],
) -> dict[str, Any]:
    """Add human-readable time fields to a raw EPG event record."""

    out: dict[str, Any] = dict(row)

    try:
        start = int(row.get("eventstart") or 0)
        duration = int(row.get("eventduration") or 0)

    except (TypeError, ValueError):
        return out

    if start:
        now = int(time.time())

        out["start_time"] = fmt_time(start)
        out["end_time"] = fmt_time(start + duration)
        out["duration_min"] = duration // 60
        out["running"] = start <= now < start + duration

    return out


def with_timer_times(
    row: dict[str, str],
) -> dict[str, Any]:
    """
    Add normalized timer fields while preserving original Enigma2 fields.

    Original fields:
        servicereference
        timebegin
        timeend

    Normalized fields:
        service_reference
        start_unix
        end_unix
        start_time
        end_time
    """

    out: dict[str, Any] = dict(row)

    try:
        begin = int(row.get("timebegin") or 0)
        end = int(row.get("timeend") or 0)

    except (TypeError, ValueError):
        return out

    out["service_reference"] = (
        row.get("servicereference")
        or row.get("service_reference")
        or ""
    )

    out["start_unix"] = begin
    out["end_unix"] = end

    if begin:
        out["start_time"] = fmt_time(begin)

    if end:
        out["end_time"] = fmt_time(end)

    return out


def norm(text: str) -> str:
    """Normalize channel names for case-insensitive matching."""

    normalized = text.casefold()
    for word, digit in _NUMBER_WORDS.items():
        normalized = normalized.replace(word, digit)

    return "".join(char for char in normalized if char.isalnum())


def channel_variant_name(name: str) -> str:
    """Normalize a channel name while ignoring a standalone HD marker."""

    without_hd = re.sub(r"\bHD\b", " ", name, flags=re.IGNORECASE)
    return norm(without_hd)


def parse_recording_duration(value: Any) -> int:
    """Convert an OpenWebif recording duration to seconds.

    OpenWebif commonly returns MM:SS; HH:MM:SS and numeric seconds are
    accepted as well. Invalid or negative values return 0.
    """

    if value is None:
        return 0

    if isinstance(value, (int, float)):
        try:
            return max(0, int(value))
        except (ValueError, OverflowError):
            return 0

    duration_text = str(value).strip()
    if not duration_text:
        return 0

    if ":" not in duration_text:
        try:
            return max(0, int(float(duration_text)))
        except (TypeError, ValueError, OverflowError):
            return 0

    parts = duration_text.split(":")
    try:
        numbers = [int(part) for part in parts]
    except (TypeError, ValueError):
        return 0

    if len(numbers) == 2:
        minutes, seconds = numbers
        if minutes < 0 or not 0 <= seconds < 60:
            return 0
        return minutes * 60 + seconds

    if len(numbers) == 3:
        hours, minutes, seconds = numbers
        if hours < 0 or not 0 <= minutes < 60 or not 0 <= seconds < 60:
            return 0
        return hours * 3600 + minutes * 60 + seconds

    return 0