"""HTTP client: central httpx client, auth, timeouts, retries, error handling.

Moved verbatim from the original script (section "HTTP client").
"""

from __future__ import annotations

import atexit
import logging
import time
from typing import Any

import httpx

from mcp_tvbox.config import (
    BOX_PASSWORD,
    BOX_URL,
    BOX_USER,
    CONNECT_TIMEOUT,
    RETRY_COUNT,
    RETRY_DELAY,
    TIMEOUT,
)

logger = logging.getLogger("TVBoxMCPServer")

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

def close_client() -> None:
    """Close the shared HTTP client.

    Idempotent: calling it several times is safe. Used by the server
    lifespan on shutdown; the atexit registration remains as a fallback.
    """
    _http_client.close()


atexit.register(close_client)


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