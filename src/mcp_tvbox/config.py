"""Configuration: environment variables, defaults, validation.

Moved verbatim from the original script (section "Logging and configuration").
No behavioural changes.
"""

from __future__ import annotations

import logging
import os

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
    "http://192.168.1.50",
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
        f"localhost:{MCP_PORT},127.0.0.1:{MCP_PORT}",
    ).split(",")
    if host.strip()
]

ALLOWED_ORIGINS = [
    f"http://{host}"
    for host in ALLOWED_HOSTS
]


def is_delete_recording_enabled() -> bool:
    """Check whether deleting recordings is explicitly enabled.

    Reading the environment at call time (not import time) ensures the
    configuration is evaluated consistently for every delete operation.
    """

    return os.getenv(
        "TVBOX_ENABLE_DELETE_RECORDING",
        "0",
    ).strip().casefold() in ("1", "true", "yes")