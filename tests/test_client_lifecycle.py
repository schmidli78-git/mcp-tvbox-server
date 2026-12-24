"""Tests for the client lifecycle: close_client and the server lifespan."""

import pytest

from mcp_tvbox import client
from mcp_tvbox.server import _lifespan


def test_close_client_is_idempotent():
    """Calling close_client several times does not raise."""
    client.close_client()
    client.close_client()
    client.close_client()


@pytest.mark.asyncio
async def test_lifespan_closes_client():
    """The lifespan closes the HTTP client when the server shuts down."""
    # Force the client to exist
    client._http_client  # noqa: B018 - just access it

    async with _lifespan(None):
        pass
    # After the context exits, the client must be closed
    assert client._http_client.is_closed


@pytest.mark.asyncio
async def test_lifespan_closes_client_on_error():
    """The client is closed even when an error occurs inside the lifespan."""
    with pytest.raises(RuntimeError):
        async with _lifespan(None):
            raise RuntimeError("boom")
    assert client._http_client.is_closed