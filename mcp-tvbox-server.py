
"""
TV Box MCP Server
=================
Controls Enigma2 receivers (VU+, OpenATV, ...) via OpenWebif over MCP.

Configuration (environment variables)
-------------------------------------
ENIGMA2_URL                      OpenWebif base URL (default: http://192.168.1.100)
ENIGMA2_USER / ENIGMA2_PASSWORD  Optional OpenWebif credentials
ENIGMA2_MOVIE_DIR                Recording directory (default: /media/hdd/movie)
ENIGMA2_TIMEOUT                  HTTP timeout (default: 12 seconds)
ENIGMA2_CONNECT_TIMEOUT          Connection timeout (default: 5 seconds)
ENIGMA2_RETRY_COUNT              Connection retry count (default: 3)
ENIGMA2_RETRY_DELAY              Delay between retries (default: 1.0 seconds)
MCP_HOST                         Bind address (default: 0.0.0.0)
MCP_PORT                         Port (default: 8765)
MCP_PATH                         Streamable HTTP path (default: /mcp)
MCP_ALLOWED_HOSTS                Comma-separated accepted Host header values
MCP_LOG_LEVEL                    Log level (default: INFO)
MCP_LOG_FILE                     Optional log file
TVBOX_DIRECT_TOOLS               Comma-separated tools exposed in MCP tools/list
TVBOX_DISABLED_TOOLS             Comma-separated tools not registered or searchable
TVBOX_ENABLE_DELETE_RECORDING     Explicit opt-in for the destructive delete_recording tool

Tool visibility
---------------
Tools are either direct (visible in tools/list), searchable (found through
search_tools), or disabled (not registered and not discoverable).
search_tools is always directly available. suggested_followup_tools are static
recommendations only; no automatic chaining takes place.

Example
-------
TVBOX_DIRECT_TOOLS=get_current_channel_and_program,switch_to_channel_by_name,search_epg,create_timer_by_name,set_standby,press_remote_key,list_timers,play_last_recording
TVBOX_DISABLED_TOOLS=volume_up,volume_down,toggle_mute,delete_recording"""

from __future__ import annotations

import atexit
import logging
import os
import inspect
import json
import re
import time
import xml.etree.ElementTree as ET

from dataclasses import dataclass
from typing import Annotated, Any, Callable, Literal

import httpx
from pydantic import Field, ValidationError
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings


# ==============================================================================
# Logging and configuration
# ==============================================================================

logger = logging.getLogger("TVBoxMCPServer")
logger.setLevel(os.getenv("MCP_LOG_LEVEL", "INFO").upper())
logger.propagate = False

if not logger.handlers:
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    log_file = os.getenv("MCP_LOG_FILE", "").strip()

    if log_file:
        try:
            file_handler = logging.FileHandler(log_file, encoding="utf-8")
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
        except OSError as exc:
            logger.warning(
                "Datei-Logging deaktiviert (%s): %s",
                log_file,
                exc,
            )


BOX_URL = os.getenv(
    "ENIGMA2_URL",
    "http://192.168.1.100",
).rstrip("/")

BOX_USER = os.getenv("ENIGMA2_USER", "")
BOX_PASSWORD = os.getenv("ENIGMA2_PASSWORD", "")

TIMEOUT = float(os.getenv("ENIGMA2_TIMEOUT", "12"))
CONNECT_TIMEOUT = float(os.getenv("ENIGMA2_CONNECT_TIMEOUT", "5"))

RETRY_COUNT = max(1, int(os.getenv("ENIGMA2_RETRY_COUNT", "3")))
RETRY_DELAY = max(0.0, float(os.getenv("ENIGMA2_RETRY_DELAY", "1.0")))

MOVIE_DIR = os.getenv("ENIGMA2_MOVIE_DIR", "/media/hdd/movie")

MCP_HOST = os.getenv("MCP_HOST", "0.0.0.0")
MCP_PORT = int(os.getenv("MCP_PORT", "8765"))
MCP_PATH = os.getenv("MCP_PATH", "/mcp")


ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv(
        "MCP_ALLOWED_HOSTS",
        f"192.168.1.109:{MCP_PORT},localhost:{MCP_PORT},127.0.0.1:{MCP_PORT}",
    ).split(",")
    if host.strip()
]

ALLOWED_ORIGINS = [
    f"http://{host}"
    for host in ALLOWED_HOSTS
]


class TVBoxFastMCP(FastMCP):
    """FastMCP server that hides searchable tools from the initial tool list."""

    async def list_tools(self):
        tools = await super().list_tools()
        return [
            tool
            for tool in tools
            if tool.name in DIRECT_TOOLS
        ]


mcp = TVBoxFastMCP(
    "mcp_tvbox_server",
    host=MCP_HOST,
    port=MCP_PORT,
    streamable_http_path=MCP_PATH,
    stateless_http=True,
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=ALLOWED_HOSTS,
        allowed_origins=ALLOWED_ORIGINS,
    ),
)


# ==============================================================================
# Tool visibility and registration
# ==============================================================================

def _env_tool_names(variable: str, default: str) -> set[str]:
    value = os.getenv(variable, default)
    return {name.strip() for name in value.split(",") if name.strip()}


DIRECT_TOOLS = _env_tool_names(
    "TVBOX_DIRECT_TOOLS",
    "get_current_channel_and_program,switch_to_channel_by_name,search_epg,create_timer_by_name,set_standby,press_remote_key,list_timers,play_last_recording",
)
DISABLED_TOOLS = _env_tool_names(
    "TVBOX_DISABLED_TOOLS",
    "volume_up,volume_down,toggle_mute,delete_recording",
)
# These tools are intentionally excluded from the TVBox LLM interface.
DISABLED_TOOLS.update({"volume_up", "volume_down", "toggle_mute"})
# Deleting recordings requires an explicit opt-in, even if an old .env file
# replaces TVBOX_DISABLED_TOOLS with a shorter list.
if os.getenv("TVBOX_ENABLE_DELETE_RECORDING", "0").strip().casefold() not in ("1", "true", "yes"):
    DISABLED_TOOLS.add("delete_recording")
else:
    DISABLED_TOOLS.discard("delete_recording")

# Infrastructure tools must always be available directly.
DIRECT_TOOLS.update({"search_tools", "execute_tool"})


@dataclass(frozen=True)
class ToolDefinition:
    """Metadata and implementation for one tool, including its visibility."""

    name: str
    description: str
    visibility: str
    function: Callable[..., Any]
    keywords: tuple[str, ...] = ()
    suggested_followup_tools: tuple[str, ...] = ()
    searchable: bool = False


TOOL_REGISTRY: dict[str, ToolDefinition] = {}


def tvbox_tool(
    *,
    keywords: tuple[str, ...] = (),
    suggested_followup_tools: tuple[str, ...] = (),
    searchable: bool = False,
):
    """Register a tool as direct, searchable, or disabled."""

    def decorator(fn):
        name = fn.__name__

        if name in TOOL_REGISTRY:
            raise RuntimeError(f"Duplicate tool registration: {name}")

        if name in DISABLED_TOOLS:
            visibility = "disabled"
        elif name in DIRECT_TOOLS:
            visibility = "direct"
        else:
            visibility = "searchable"

        TOOL_REGISTRY[name] = ToolDefinition(
            name=name,
            description=(fn.__doc__ or "").strip(),
            visibility=visibility,
            function=fn,
            keywords=tuple(keywords),
            suggested_followup_tools=tuple(suggested_followup_tools),
            searchable=searchable,
        )

        # Both direct and searchable tools are registered with FastMCP.
        # TVBoxFastMCP.list_tools() only exposes direct tools to MCP clients.
        if visibility != "disabled":
            mcp.tool()(fn)

        return fn

    return decorator


# ==============================================================================
# HTTP client
# ==============================================================================

_auth = (BOX_USER, BOX_PASSWORD) if BOX_USER else None

_http_client = httpx.Client(
    base_url=BOX_URL,
    auth=_auth,
    timeout=httpx.Timeout(
        TIMEOUT,
        connect=CONNECT_TIMEOUT,
    ),
    follow_redirects=True,
    limits=httpx.Limits(
        max_connections=20,
        max_keepalive_connections=10,
    ),
)

atexit.register(_http_client.close)


def get(
    path: str,
    params: dict[str, Any] | None = None,
) -> str:
    """
    Send an OpenWebif GET request, retrying connection-establishment failures only.

    Read and write timeouts are not retried: for control commands, it would
    otherwise be unclear whether the receiver has already executed the action.
    """

    last_error: Exception | None = None

    for attempt in range(1, RETRY_COUNT + 1):
        try:
            response = _http_client.get(
                path,
                params=params,
            )

            response.raise_for_status()

            logger.debug(
                "OpenWebif GET %s erfolgreich",
                path,
            )

            return response.text

        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            last_error = exc

            logger.warning(
                "OpenWebif connection error on attempt %s/%s for %s: %s",
                attempt,
                RETRY_COUNT,
                path,
                exc,
            )

            if attempt < RETRY_COUNT:
                time.sleep(RETRY_DELAY * attempt)

        except httpx.HTTPStatusError as exc:
            logger.error(
                "OpenWebif HTTP error for %s: status %s; response: %s",
                path,
                exc.response.status_code,
                exc.response.text[:500],
            )

            raise RuntimeError(
                f"OpenWebif HTTP {exc.response.status_code} bei {path}"
            ) from exc

        except httpx.RequestError:
            logger.exception(
                "OpenWebif request error for %s",
                path,
            )
            raise

    raise RuntimeError(
        f"OpenWebif unter {BOX_URL} nach {RETRY_COUNT} "
        f"Verbindungsversuchen nicht erreichbar. "
        f"Last error: {last_error}"
    ) from last_error


# ==============================================================================
# XML helpers
# ==============================================================================

def parse(xml: str) -> ET.Element:
    """Parse an XML response from OpenWebif."""

    try:
        return ET.fromstring(xml)

    except ET.ParseError as exc:
        logger.exception("OpenWebif returned invalid XML")

        raise RuntimeError(
            "OpenWebif response was not valid XML; "
            "check endpoint, URL and authentication."
        ) from exc


def records(
    xml: str,
    tag: str,
) -> list[dict[str, str]]:
    """Extract records with the requested XML tag."""

    root = parse(xml)

    result: list[dict[str, str]] = []
    wanted = tag.casefold()

    for item in root.iter():
        local_tag = item.tag.rsplit("}", 1)[-1].casefold()

        if local_tag != wanted:
            continue

        row: dict[str, str] = {}

        for child in list(item):
            child_tag = child.tag.rsplit("}", 1)[-1]

            if child_tag.startswith("e2"):
                child_tag = child_tag[2:]

            row[child_tag] = (child.text or "").strip()

        if row:
            result.append(row)

    return result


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


def action_result(xml: str) -> dict[str, str]:
    """Interpret an OpenWebif action response."""

    root = parse(xml)

    state = (
        root.findtext(".//e2state")
        or root.findtext(".//e2result")
    )

    message = (
        root.findtext(".//e2statetext")
        or root.findtext(".//e2resulttext")
        or "Request returned by OpenWebif."
    )

    if state and state.strip().lower() not in ("true", "1"):
        raise RuntimeError(message)

    return {
        "status": "request_sent",
        "message": message,
    }


# ==============================================================================
# Recording helpers
# ==============================================================================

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


# ==============================================================================
# Receiver information
# ==============================================================================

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


def _fmt_time(ts: int) -> str:
    """
    Format Unix seconds as local time.

    Uses the container timezone. Set TZ, e.g. Europe/Zurich.
    """

    return time.strftime(
        "%Y-%m-%d %H:%M",
        time.localtime(ts),
    )


def _with_event_times(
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

        out["start_time"] = _fmt_time(start)
        out["end_time"] = _fmt_time(start + duration)
        out["duration_min"] = duration // 60
        out["running"] = start <= now < start + duration

    return out


def _with_timer_times(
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
        out["start_time"] = _fmt_time(begin)

    if end:
        out["end_time"] = _fmt_time(end)

    return out


# ==============================================================================
# Channel handling
# ==============================================================================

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

        except Exception as exc:
            errors.append(f"{path}: {exc}")

    raise RuntimeError(
        "Could not load channel list. "
        + " | ".join(errors)
    )


# ==============================================================================
# Receiver tools
# ==============================================================================

@tvbox_tool(
    keywords=(
        "receiver status",
        "connection",
        "health",
        "reachability",
    ),
)
def check_receiver_connection() -> dict[str, Any]:
    """Check the receiver connection through OpenWebif. Returns reachable as a boolean and diagnostic details; credentials are never returned."""

    try:
        response = get("/web/about")
        return {
            "url": BOX_URL,
            "reachable": True,
            "response_excerpt": response[:400],
        }

    except Exception as exc:
        return {
            "url": BOX_URL,
            "reachable": False,
            "error": str(exc),
        }


@tvbox_tool(
    keywords=(
        "current channel",
        "now playing",
        "current programme",
        "what is playing",
    ),
)
def get_current_channel_and_program() -> dict[str, str]:
    """Get the channel currently tuned on the receiver and the programme playing now, including EPG start and end times."""

    return current_info()


# ==============================================================================
# Channel tools
# ==============================================================================

@tvbox_tool(
    keywords=(
        "bouquet list",
        "list bouquets",
        "channel groups",
        "tv packages",
        "favoritenliste",
        "bouquets anzeigen",
        "senderpakete",
        "radio bouquets",
        "tv bouquets",
    ),
    suggested_followup_tools=("list_channels",),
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


# German number words are normalized because they occur in channel names.

_NUMBER_WORDS = {
    "eins": "1",
    "zwei": "2",
    "drei": "3",
}


def _norm(text: str) -> str:
    """Normalize channel names for case-insensitive matching."""

    normalized = text.casefold()
    for word, digit in _NUMBER_WORDS.items():
        normalized = normalized.replace(word, digit)

    return "".join(char for char in normalized if char.isalnum())


def _channel_variant_name(name: str) -> str:
    """Normalize a channel name while ignoring a standalone HD marker."""

    without_hd = re.sub(r"\bHD\b", " ", name, flags=re.IGNORECASE)
    return _norm(without_hd)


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

    query = _norm(search) if search else ""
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
        if query and query not in _norm(name):
            continue

        # A service can occur in multiple bouquets. Keep one entry per reference.
        unique.setdefault(reference, {
            "name": name,
            "service_reference": reference,
        })

    return sorted(
        unique.values(),
        key=lambda item: _norm(item["name"]),
    )


@tvbox_tool(
    keywords=(
        "channel list",
        "list channels",
        "stations in bouquet",
        "senderliste",
        "sender anzeigen",
        "kanalliste",
        "channel search",
        "find station",
        "find channel",
        "sender suchen",
        "kanal finden",
        "kanalsuche",
        "sender finden",
        "fernsehsender",
    ),
    suggested_followup_tools=("switch_channel",),
)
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


@tvbox_tool(
    keywords=(
        "zap",
        "tune",
        "select channel",
        "switch channel",
        "change station",
        "sender wechseln",
        "kanal wechseln",
        "sender einstellen",
        "kanal einstellen",
    ),
)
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


@tvbox_tool(
    keywords=(
        "change channel by name",
        "zap by name",
        "switch channel by name",
        "sender nach namen wechseln",
        "sender wechseln nach name",
        "kanal nach namen wechseln",
        "sender wechseln",
    ),
    suggested_followup_tools=("switch_channel",),
)
def switch_to_channel_by_name(
    channel_name: str,
) -> dict[str, Any]:
    """Find a TV channel by its name and switch to it when exactly one channel matches. Exact name matches take priority over partial matches. If several channels match, nothing is changed; present the choices and use switch_channel with the selected service_reference."""

    if not channel_name.strip():
        raise ValueError("channel_name must not be empty")

    query = _norm(channel_name)
    all_matches = _channel_items(search=channel_name)

    exact_matches = [
        item
        for item in all_matches
        if _norm(item["name"]) == query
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
            _channel_variant_name(match["name"])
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


# ==============================================================================
# EPG tools
# ==============================================================================

@tvbox_tool(
    keywords=(
        "programme guide",
        "program guide",
        "epg for channel",
        "schedule for channel",
        "channel schedule",
        "sendungsliste",
        "programmübersicht",
        "programm für sender",
        "was läuft auf sender",
        "epg anzeigen",
    ),
)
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
        item = _with_event_times(row)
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


@tvbox_tool(
    keywords=(
        "programme search",
        "program search",
        "tv guide search",
        "broadcast search",
        "search tv programme",
        "find programme",
        "sendung suchen",
        "sendung finden",
        "programm suchen",
        "was läuft wann",
        "epg suche",
        "fernsehprogramm suchen",
    ),
    suggested_followup_tools=("create_timer_by_event",),
)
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
        _norm(channel) if channel and channel.strip() else None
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
        if normalized_channel and normalized_channel not in _norm(channel_name):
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
            "start_time": _fmt_time(start),
            "end_time": _fmt_time(end),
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

# ==============================================================================
# Timer tools
# ==============================================================================

@tvbox_tool(
    keywords=(
        "recording schedule",
        "scheduled recordings",
        "timer list",
        "timerliste",
        "aufnahmetimer anzeigen",
        "geplante aufnahmen",
        "programmierte aufnahmen",
        "aufnahmen geplant",
        "aufnahmeplan",
        "timer anzeigen",
        "search timer by title",
        "find timer by name",
        "timer nach titel suchen",
        "timer nach name suchen",
    ),
    suggested_followup_tools=("delete_timer", "delete_timer_by_name"),
    searchable=True,
)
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
    title_query = _norm(title) if title and title.strip() else ""
    channel_query = _norm(channel) if channel and channel.strip() else ""
    items = []

    for raw in records(get("/web/timerlist"), "e2timer"):
        timer = _with_timer_times(raw)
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
            title_query in _norm(value)
            for value in timer_title_fields
            if isinstance(value, str) and value.strip()
        ):
            continue
        if channel_query and channel_query not in _norm(channel_name):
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


@tvbox_tool(
    keywords=(
        "schedule recording",
        "create timer",
        "record exact programme",
        "timer for epg event",
        "aufnahme planen",
        "aufnahme programmieren",
        "sendung zur aufnahme vormerken",
        "aufnahmetimer erstellen",
        "sendung aufnehmen",
    ),
    suggested_followup_tools=("list_timers",),
)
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


@tvbox_tool(
    keywords=(
        "record programme",
        "record show",
        "record by title",
        "schedule by programme name",
        "sendung aufnehmen",
        "sendung nach titel aufnehmen",
        "aufnahme nach namen planen",
        "aufnahme suchen und planen",
        "sendung programmieren",
    ),
    suggested_followup_tools=("create_timer_by_event",),
)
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

    normalized_query = _norm(query)
    exact = [hit for hit in hits if _norm(hit["title"]) == normalized_query]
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


@tvbox_tool(
    keywords=(
        "delete timer",
        "cancel timer",
        "cancel scheduled recording",
        "cancel recording timer",
        "timer löschen",
        "aufnahmetimer löschen",
        "timer abbrechen",
        "timer entfernen",
    ),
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


@tvbox_tool(
    keywords=(
        "delete timer by title",
        "remove recording by name",
        "cancel timer by title",
        "aufnahme nach titel löschen",
        "timer nach titel löschen",
        "geplante sendung entfernen",
        "timer anhand titel löschen",
    ),
    suggested_followup_tools=("delete_timer",),
)
def delete_timer_by_name(
    title: str,
) -> dict[str, Any]:
    """Find a scheduled timer by programme title and delete it only when exactly one timer matches. Partial title matching is supported. If multiple timers match, nothing is deleted; choose one and call delete_timer with its exact identifiers."""

    if not isinstance(title, str) or not title.strip():
        raise ValueError("title must be a non-empty string")

    query = _norm(title)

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
                query in _norm(value)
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


# ==============================================================================
# Recording tools
# ==============================================================================

def _parse_recording_duration(value: Any) -> int:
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
        duration = _parse_recording_duration(duration_value)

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


@tvbox_tool(
    keywords=(
        "recorded programmes",
        "recorded programs",
        "movie list",
        "recording files",
        "list recordings",
        "aufnahmen",
        "aufnahmeliste",
        "gespeicherte aufnahmen",
        "aufgezeichnete sendungen",
        "aufnahmen anzeigen",
        "filmliste",
        "search recordings",
        "find recording by title",
        "recordings by channel",
        "aufnahmen suchen",
        "aufnahmen nach titel",
        "aufnahmen nach sender",
    ),
    suggested_followup_tools=(
        "play_recording",
        "play_last_recording",
    ),
)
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

    title_query = _norm(title.strip()) if isinstance(title, str) and title.strip() else ""
    channel_query = _norm(channel.strip()) if isinstance(channel, str) and channel.strip() else ""

    recordings = _all_recordings()
    filtered: list[dict[str, Any]] = []

    for recording in recordings:
        if title_query and title_query not in _norm(str(recording.get("title", ""))):
            continue
        if channel_query and channel_query not in _norm(str(recording.get("servicename", ""))):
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


@tvbox_tool(
    keywords=(
        "play recording",
        "watch recording",
        "start movie",
        "play movie file",
        "aufnahme abspielen",
        "aufnahme wiedergeben",
        "aufzeichnung ansehen",
        "film wiedergeben",
        "film abspielen",
    ),
)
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


@tvbox_tool(
    searchable=True,
    keywords=(
        "play last recording",
        "play latest recording",
        "last completed recording",
        "latest completed recording",
        "letzte aufnahme abspielen",
        "zuletzt abgeschlossene aufnahme",
        "letzte abgeschlossene aufzeichnung",
        "neueste aufnahme wiedergeben",
    ),
)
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


@tvbox_tool(
    keywords=(
        "delete recording",
        "remove recording file",
        "delete movie",
        "erase recording",
        "aufgezeichnete aufnahme löschen",
        "aufnahme-datei löschen",
        "aufzeichnung löschen",
        "film löschen",
        "filmdatei löschen",
    ),
)
def delete_recording(
    filename: str,
) -> dict[str, Any]:
    """Delete a recorded file using its exact filename from list_recordings. The file must be inside the configured recording directory; do not pass a path or an approximate title. No force deletion is used."""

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


@tvbox_tool(
    keywords=(
        "play recording by title",
        "watch recording by title",
        "play recording by name",
        "aufnahme nach titel abspielen",
        "aufnahme abspielen",
        "aufzeichnung abspielen",
        "recording abspielen",
    ),
    suggested_followup_tools=("play_recording",),
)
def play_recording_by_title(
    title: str,
) -> dict[str, Any]:
    """Find a recording by title and play it when exactly one matches. Partial title matching is supported; exact title matches take priority. If several recordings match, nothing is played; choose one and call play_recording with its filename."""

    if not isinstance(title, str) or not title.strip():
        raise ValueError("title must be a non-empty string")

    query = _norm(title)
    result = list_recordings(title=title, limit=100)
    matches = result["items"]

    exact = [
        item for item in matches
        if _norm(str(item.get("title", ""))) == query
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


@tvbox_tool(
    keywords=(
        "watch now",
        "watch programme now",
        "zap to programme",
        "switch to channel of programme",
        "tune to running programme",
        "sendung ansehen",
        "sendung jetzt ansehen",
        "kanal zur sendung wechseln",
        "was läuft jetzt wo",
    ),
    suggested_followup_tools=("switch_channel",),
)
def watch_now(
    query: str,
) -> dict[str, Any]:
    """Switch to the channel currently broadcasting a programme with the given title. Exact title matches take priority. If several channels broadcast a match, nothing is changed; choose one and call switch_channel with its service_reference."""

    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must not be empty")

    epg_result = search_epg(query, only_upcoming=False, limit=100)
    running = [item for item in epg_result["items"] if item.get("running")]

    query_norm = _norm(query)
    exact = [
        item for item in running
        if _norm(item.get("title", "")) == query_norm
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


@tvbox_tool(
    keywords=(
        "delete recording by title",
        "remove recording by name",
        "aufnahme nach titel löschen",
        "aufzeichnung löschen",
    ),
    suggested_followup_tools=("delete_recording",),
)
def delete_recording_by_title(
    title: str,
) -> dict[str, Any]:
    """Find a recording by title and delete it only when exactly one matches. Partial title matching is supported; exact matches take priority. If several recordings match, nothing is deleted; choose one and call delete_recording with its filename. Requires TVBOX_ENABLE_DELETE_RECORDING, like delete_recording itself."""

    if not isinstance(title, str) or not title.strip():
        raise ValueError("title must be a non-empty string")

    if TOOL_REGISTRY.get("delete_recording") is None or \
            TOOL_REGISTRY["delete_recording"].visibility == "disabled":
        raise RuntimeError(
            "Deleting recordings is disabled; set TVBOX_ENABLE_DELETE_RECORDING=1 to allow it."
        )

    query = _norm(title)
    result = list_recordings(title=title, limit=100)
    matches = result["items"]

    exact = [
        item for item in matches
        if _norm(str(item.get("title", ""))) == query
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


# ==============================================================================
# Remote control tools
# ==============================================================================

@tvbox_tool(
    keywords=(
        "standby",
        "wake receiver",
        "receiver sleep",
        "put receiver to sleep",
        "receiver einschalten",
        "receiver ausschalten",
        "receiver aufwecken",
        "receiver in standby",
        "box standby",
    ),
)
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


# ==============================================================================
# Volume tools
# ==============================================================================

@tvbox_tool(
    keywords=(
        "volume up",
        "increase volume",
        "raise volume",
        "louder",
        "lauter",
        "lautstärke erhöhen",
        "ton lauter",
        "lauter stellen",
    ),
)
def volume_up() -> dict[str, str]:
    """Increase receiver volume by one step."""

    return action_result(
        get(
            "/web/remotecontrol",
            {"command": VOLUME_KEYS["UP"]},
        )
    )


@tvbox_tool(
    keywords=(
        "volume down",
        "decrease volume",
        "lower volume",
        "quieter",
        "leiser",
        "lautstärke verringern",
        "lautstärke reduzieren",
        "ton leiser",
        "leiser stellen",
    ),
)
def volume_down() -> dict[str, str]:
    """Decrease receiver volume by one step."""

    return action_result(
        get(
            "/web/remotecontrol",
            {"command": VOLUME_KEYS["DOWN"]},
        )
    )


@tvbox_tool(
    keywords=(
        "mute",
        "unmute",
        "sound on",
        "sound off",
        "toggle mute",
        "ton stumm",
        "ton einschalten",
        "ton ausschalten",
        "stummschalten",
        "stumm aus",
    ),
)
def toggle_mute() -> dict[str, str]:
    """Toggle receiver mute state."""

    return action_result(
        get(
            "/web/remotecontrol",
            {"command": VOLUME_KEYS["MUTE"]},
        )
    )


# ==============================================================================
# Generic remote control
# ==============================================================================

@tvbox_tool(
    keywords=(
        "remote control",
        "navigation key",
        "press button",
        "remote button",
        "send remote key",
        "fernbedienung taste",
        "taste drücken",
        "fernbedienung bedienen",
        "navigationstaste",
    ),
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


# ==============================================================================
# Dynamic tool discovery and execution
# ==============================================================================

def _available_tools() -> list[ToolDefinition]:
    """Return tools that can be discovered through search_tools."""

    return [
        tool
        for tool in TOOL_REGISTRY.values()
        if tool.visibility == "searchable" or tool.searchable
    ]


def _visible_followups(
    tool: ToolDefinition,
) -> list[str]:
    """Return only follow-up tools that are currently registered."""

    return [
        name
        for name in tool.suggested_followup_tools
        if (
            name in TOOL_REGISTRY
            and TOOL_REGISTRY[name].visibility != "disabled"
        )
    ]


def _registered_tool_schema(name: str) -> dict[str, Any]:
    """Read the input schema generated by FastMCP for a registered tool."""

    registered = mcp._tool_manager.get_tool(name)
    if registered is None:
        raise RuntimeError(
            f"Tool '{name}' is missing from the FastMCP tool registry"
        )

    # FastMCP creates this schema from the actual registered callable and its
    # annotations. This avoids maintaining a second, potentially divergent schema.
    return registered.parameters


# ==============================================================================
# Infrastructure tools
# ==============================================================================

def search_tools(
    query: str,
    limit: Annotated[int, Field(ge=1, le=20)] = 5,
    offset: Annotated[int, Field(ge=0)] = 0,
) -> dict[str, Any]:
    """Search searchable TV box tools by name, description and keywords."""

    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must not be empty")

    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 20:
        raise ValueError("limit must be between 1 and 20")

    if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
        raise ValueError("offset must be zero or greater")

    q = query.casefold().strip()
    query_tokens = [token for token in re.findall(r"[\wäöüß]+", q) if token]
    available = _available_tools()

    scored: list[tuple[int, ToolDefinition]] = []
    for tool in available:
        name = tool.name.casefold()
        description = tool.description.casefold()
        keywords = [item.casefold() for item in tool.keywords]
        searchable = " ".join((name, description, " ".join(keywords)))
        score = 0
        if name == q:
            score += 100
        elif q in name:
            score += 35
        for token in query_tokens:
            if token in name.split("_"):
                score += 12
            elif token in name:
                score += 8
            if any(token in keyword for keyword in keywords):
                score += 6
            elif token in description:
                score += 2
        if q in searchable:
            score += 10
        if score:
            scored.append((score, tool))

    ordered = [tool for _, tool in sorted(
        scored,
        key=lambda item: (-item[0], item[1].name),
    )]

    total_matches = len(ordered)
    page = ordered[offset:offset + limit]

    results = []
    for tool in page:
        results.append({
            "name": tool.name,
            "description": tool.description,
            "parameters": _registered_tool_schema(tool.name),
            "suggested_followup_tools": _visible_followups(tool),
        })

    return {
        "tools": results,
        "total_matches": total_matches,
        "limit": limit,
        "offset": offset,
        "has_more": offset + len(page) < total_matches,
    }


def execute_tool(
    tool_name: str,
    arguments: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute one tool discovered through search_tools.

    Direct and searchable tools can be executed through this dispatcher. Disabled
    and unknown tools are never executable through this dispatcher.
    """

    if not isinstance(tool_name, str) or not tool_name.strip():
        raise ValueError("tool_name must not be empty")

    if arguments is None:
        arguments = {}
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be an object")

    name = tool_name.strip()
    tool = TOOL_REGISTRY.get(name)

    if tool is None:
        raise ValueError(f"Unknown or disabled tool: {name}")
    if tool.visibility not in ("searchable", "direct"):
        raise ValueError(f"Tool '{name}' is disabled and cannot be executed")

    # Keep Python's signature check for clear missing/unexpected-argument errors.
    # FastMCP's generated Pydantic model then enforces JSON types and Field constraints.
    try:
        inspect.signature(tool.function).bind(**arguments)
    except TypeError as exc:
        raise ValueError(f"Invalid arguments for '{name}': {exc}") from exc

    registered = mcp._tool_manager.get_tool(name)
    if registered is None:
        raise RuntimeError(
            f"Tool '{name}' is missing from the FastMCP tool registry"
        )

    try:
        validated = registered.fn_metadata.arg_model.model_validate(
            arguments,
            strict=False,
        )
    except ValidationError as exc:
        details = "; ".join(
            f"{'.'.join(str(part) for part in error['loc']) or 'arguments'}: "
            f"{error['msg']}"
            for error in exc.errors(include_url=False)
        )
        schema = json.dumps(registered.parameters, ensure_ascii=False, separators=(",", ":"))
        raise ValueError(
            f"Invalid arguments for '{name}': {details}. Expected JSON schema: {schema}"
        ) from exc

    # Omit defaults that were not supplied so the original function applies
    # its own defaults exactly as it does for a direct call.
    validated_arguments = validated.model_dump(exclude_unset=True)

    result = tool.function(**validated_arguments)
    if inspect.isawaitable(result):
        raise RuntimeError(
            f"Tool '{name}' returned an awaitable; async tools are not supported by this dispatcher"
        )

    return {
        "tool_name": name,
        "result": result,
    }


# ==============================================================================
# MCP registration
# ==============================================================================

mcp.tool()(search_tools)


def _catalog() -> str:
    """Compact name/summary catalogue for direct dispatcher calls."""
    entries = []
    for tool in TOOL_REGISTRY.values():
        if tool.visibility == "disabled":
            continue
        summary = tool.description.split(".", 1)[0].strip()
        entries.append(f"{tool.name}: {summary}")
    return "; ".join(entries)


EXECUTE_TOOL_DESCRIPTION = (
    "Run a TVBox tool by exact name. You may call direct or searchable tools "
    "without searching first when you know the name and arguments. Invalid "
    "arguments return the expected JSON schema. Disabled tools cannot run. "
    "Available tools: " + _catalog()
)
mcp.tool(description=EXECUTE_TOOL_DESCRIPTION)(execute_tool)

# Fail fast at startup if the installed FastMCP version no longer exposes the
# generated argument schemas through the SDK's tool manager.
for _tool_name, _tool_definition in TOOL_REGISTRY.items():
    if _tool_definition.visibility == "disabled":
        continue
    _registered = mcp._tool_manager.get_tool(_tool_name)
    if _registered is None or not isinstance(_registered.parameters, dict):
        raise RuntimeError(
            f"FastMCP schema registration check failed for tool: {_tool_name}"
        )


# ==============================================================================
# Startup
# ==============================================================================

_known_tool_names = set(TOOL_REGISTRY) | {"search_tools", "execute_tool"}
for _configured_name in sorted((DIRECT_TOOLS | DISABLED_TOOLS) - _known_tool_names):
    logger.warning("Unknown tool name in visibility configuration: %s", _configured_name)

_overlap = DIRECT_TOOLS & DISABLED_TOOLS
for _name in sorted(_overlap):
    logger.warning("Tool '%s' is both direct and disabled; disabled takes precedence", _name)

if __name__ == "__main__":
    mcp.run(transport="streamable-http")
