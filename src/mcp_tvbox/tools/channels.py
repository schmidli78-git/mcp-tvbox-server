"""Channel tools: bouquets, channel list, switching.

Moved verbatim from the original script (sections "Channel handling"
and "Channel tools").
"""

from __future__ import annotations

import re
from typing import Annotated, Any

import httpx
from pydantic import Field

from mcp_tvbox.client import get
from mcp_tvbox.helpers.formatting import (
    channel_variant_name,
    norm,
    normalize_service_record,
)
from mcp_tvbox.helpers.xml import action_result, records


def all_services() -> list[dict[str, str]]:
    """Retrieve and deduplicate services across bouquets."""

    errors = []

    attempts = (
        ("/web/getallservices", None),
        (
            "/web/getservices",
            {"sRef": "1:7:1:0:0:0:0:0:0:0:"},
        ),
        (
            "/web/getservices",
            {"sRef": "bouquets.tv"},
        ),
    )

    for path, params in attempts:
        try:
            xml = get(path, params)
            found = records(xml, "e2service")

            if found:
                normalized = []

                for service in found:
                    name = (
                        service.get("servicename")
                        or service.get("name")
                        or ""
                    )

                    ref = (
                        service.get("servicereference")
                        or service.get("reference")
                        or ""
                    )

                    if name or ref:
                        normalized.append({
                            **service,
                            "servicename": name,
                            "servicereference": ref,
                        })

                if normalized:
                    unique: dict[str, dict[str, str]] = {}
                    without_reference: list[dict[str, str]] = []

                    for item in normalized:
                        ref = item.get(
                            "servicereference",
                            "",
                        ).strip()

                        if ref:
                            unique.setdefault(ref, item)
                        else:
                            without_reference.append(item)

                    return (
                        list(unique.values())
                        + without_reference
                    )

            errors.append(
                f"{path}: response contained no service records"
            )

        except (RuntimeError, httpx.RequestError) as exc:
            errors.append(f"{path}: {exc}")

    raise RuntimeError(
        "Could not load channel list. "
        + " | ".join(errors)
    )


def _channel_items(
    bouquet_reference: str | None = None,
    search: str = "",
) -> list[dict[str, str]]:
    """Load, normalize, filter, and deduplicate channel records."""

    if bouquet_reference:
        xml = get(
            "/web/getservices",
            {"sRef": bouquet_reference.strip()},
        )
        rows = records(xml, "e2service")
    else:
        rows = all_services()

    query = norm(search) if search else ""
    unique: dict[str, dict[str, str]] = {}

    for row in rows:
        name = (
            row.get("servicename")
            or row.get("name")
            or ""
        ).strip()
        reference = (
            row.get("servicereference")
            or row.get("service_reference")
            or row.get("reference")
            or ""
        ).strip()

        if not name or not reference:
            continue
        if query and query not in norm(name):
            continue

        # A service can occur in multiple bouquets. Keep one entry per reference.
        unique.setdefault(reference, {
            "name": name,
            "service_reference": reference,
        })

    return sorted(
        unique.values(),
        key=lambda item: norm(item["name"]),
    )


def list_bouquets(
    service_type: str = "tv",
) -> list[dict[str, str]]:
    """List available TV or radio bouquets. Set service_type to tv or radio. Returns each bouquet name and bouquet_reference; use that reference to list its channels."""

    service_type = service_type.strip().casefold()
    if service_type not in ("tv", "radio"):
        raise ValueError("service_type must be tv or radio")

    if service_type == "tv":
        xml = get("/web/getservices")
    else:
        xml = get(
            "/web/getservices",
            {"sRef": "1:7:2:0:0:0:0:0:0:0:"},
        )

    bouquets = []
    seen: set[str] = set()

    for row in records(xml, "e2service"):
        item = normalize_service_record(
            row,
            reference_field="bouquet_reference",
        )
        name = item["name"].strip()
        reference = item["bouquet_reference"].strip()

        if name and reference and reference not in seen:
            seen.add(reference)
            bouquets.append({
                "name": name,
                "bouquet_reference": reference,
            })

    if not bouquets:
        raise RuntimeError(
            f"No {service_type} bouquets returned by OpenWebif."
        )

    return bouquets


def list_channels(
    bouquet_reference: str | None = None,
    search: str = "",
    limit: Annotated[int, Field(ge=1, le=100)] = 30,
    offset: Annotated[int, Field(ge=0)] = 0,
) -> dict[str, Any]:
    """List TV channels or find channels by a partial name. Omit bouquet_reference to search across all TV bouquets, or provide one from list_bouquets to restrict the list. Search is case-insensitive; for example, 'srf2' also matches 'SRF zwei HD'. Results are deduplicated by service_reference. Use limit and offset to page through results."""

    if bouquet_reference is not None and not bouquet_reference.strip():
        raise ValueError("bouquet_reference must not be empty; omit it to search all channels")
    if not 1 <= limit <= 100:
        raise ValueError("limit must be 1..100")
    if offset < 0:
        raise ValueError("offset must be >= 0")

    items = _channel_items(bouquet_reference, search)
    total = len(items)
    page = items[offset:offset + limit]

    return {
        "items": page,
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": offset + len(page) < total,
    }


def switch_channel(
    service_reference: str,
) -> dict[str, str]:
    """Switch the receiver to the channel identified by an exact service_reference from list_channels. Use this when the channel reference is already known."""

    if not service_reference.strip():
        raise ValueError("service_reference must not be empty")

    return action_result(
        get(
            "/web/zap",
            {"sRef": service_reference.strip()},
        )
    )


def switch_to_channel_by_name(
    channel_name: str,
) -> dict[str, Any]:
    """Find a TV channel by its name and switch to it when exactly one channel matches. Exact name matches take priority over partial matches. If several channels match, nothing is changed; present the choices and use switch_channel with the selected service_reference."""

    if not channel_name.strip():
        raise ValueError("channel_name must not be empty")

    query = norm(channel_name)
    all_matches = _channel_items(search=channel_name)

    exact_matches = [
        item
        for item in all_matches
        if norm(item["name"]) == query
    ]

    matches = exact_matches if exact_matches else all_matches[:20]

    if not matches:
        return {
            "status": "not_found",
            "query": channel_name,
            "hint": "Try a shorter search term.",
        }

    if len(matches) > 1:
        # Prefer HD only when every candidate is the same channel name
        # apart from the standalone HD marker. Never choose HD merely
        # because one unrelated result happens to contain "HD".
        variant_names = {
            channel_variant_name(match["name"])
            for match in matches
        }
        hd = [
            match
            for match in matches
            if re.search(r"\bHD\b", match["name"], re.IGNORECASE)
        ]

        if len(variant_names) == 1 and len(hd) == 1:
            matches = hd

    if len(matches) > 1:
        return {
            "status": "ambiguous",
            "matches": matches,
            "hint": (
                "Choose a result and call switch_channel "
                "with its reference."
            ),
        }

    result = switch_channel(
        matches[0]["service_reference"]
    )

    return {
        "channel": matches[0]["name"],
        **result,
    }