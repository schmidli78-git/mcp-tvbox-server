"""Test fixtures for the modular mcp_tvbox package.

The tests exercise the modular structure directly (config, client,
tools modules) instead of loading the original monolithic script, so
the suite also works from the release ZIP.

Environment variables are set before the package is imported, because
config.py reads them at import time.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIXTURE_DIR = Path(__file__).parent / "fixtures"
MOVIE_DIR = "/tmp/mcp_tvbox_test_movies"

_BASE_ENV = {
    "ENIGMA2_URL": "http://receiver.test",
    "ENIGMA2_USER": "",
    "ENIGMA2_PASSWORD": "",
    "ENIGMA2_TIMEOUT": "2",
    "ENIGMA2_CONNECT_TIMEOUT": "1",
    "ENIGMA2_RETRY_COUNT": "2",
    "ENIGMA2_RETRY_DELAY": "0",
    "ENIGMA2_MOVIE_DIR": MOVIE_DIR,
    "MCP_HOST": "127.0.0.1",
    "MCP_PORT": "8999",
    "MCP_PATH": "/mcp",
    "MCP_ALLOWED_HOSTS": "127.0.0.1:8999",
    "MCP_LOG_LEVEL": "WARNING",
    "MCP_LOG_FILE": "",
}

# Set environment BEFORE importing the package: config.py reads env at import.
os.environ.update(_BASE_ENV)

import mcp_tvbox.config as config  # noqa: E402
import mcp_tvbox.client as client  # noqa: E402
from mcp_tvbox.tools import (  # noqa: E402
    channels,
    epg,
    timers,
    recordings,
    remote,
    receiver,
)

os.makedirs(MOVIE_DIR, exist_ok=True)


@pytest.fixture(scope="session")
def config_module():
    return config


@pytest.fixture(scope="session")
def client_module():
    return client


@pytest.fixture(scope="session")
def channels_module():
    return channels


@pytest.fixture(scope="session")
def epg_module():
    return epg


@pytest.fixture(scope="session")
def timers_module():
    return timers


@pytest.fixture(scope="session")
def recordings_module():
    return recordings


@pytest.fixture(scope="session")
def remote_module():
    return remote


@pytest.fixture(scope="session")
def receiver_module():
    return receiver


@pytest.fixture
def fixture_xml():
    """Read an XML fixture, optionally filling {TOKEN} placeholders."""

    def read(name: str, **fmt) -> str:
        text = (FIXTURE_DIR / name).read_text(encoding="utf-8")
        return text.format(**fmt) if fmt else text

    return read


@pytest.fixture
def patch_get(monkeypatch):
    """Install a scripted `get` on a tool module; returns the call log.

    Usage: patch_get(module, {"/web/path": "<xml>"}) or
    patch_get(module, callable) or patch_get(module, Exception).
    """

    def install(module, responses):
        calls: list[tuple[str, dict | None]] = []

        def fake_get(path, params=None):
            calls.append((path, params))
            if isinstance(responses, Exception):
                raise responses
            if callable(responses):
                return responses(path, params)
            if isinstance(responses, dict):
                entry = responses.get(path)
                if entry is None:
                    raise AssertionError(f"Unexpected request path: {path}")
                if callable(entry):
                    return entry(params)
                return entry
            raise AssertionError("responses must be dict, callable or Exception")

        monkeypatch.setattr(module, "get", fake_get)
        return calls

    return install