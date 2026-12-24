"""XML helpers: parse, records, action_result.

Moved verbatim from the original script (section "XML helpers").
"""

from __future__ import annotations

import logging
import xml.etree.ElementTree as ET

logger = logging.getLogger("TVBoxMCPServer")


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

            child_tag = child_tag.removeprefix("e2")

            row[child_tag] = (child.text or "").strip()

        if row:
            result.append(row)

    return result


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