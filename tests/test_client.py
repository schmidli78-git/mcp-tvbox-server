"""Tests for the HTTP client behaviour (get with retries)."""

import httpx
import pytest


class FakeResponse:
    def __init__(self, text="ok", status=200):
        self.text = text
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            request = httpx.Request("GET", "http://receiver.test")
            raise httpx.HTTPStatusError(
                "error", request=request,
                response=httpx.Response(self.status_code, request=request),
            )


def test_get_success(client_module, monkeypatch):
    class FakeClient:
        def get(self, path, params=None):
            return FakeResponse("<e2/>")

    monkeypatch.setattr(client_module, "_http_client", FakeClient())
    assert client_module.get("/web/about") == "<e2/>"


def test_get_retries_connection_errors(client_module, monkeypatch):
    attempts = {"count": 0}

    class FakeClient:
        def get(self, path, params=None):
            attempts["count"] += 1
            if attempts["count"] < 3:
                request = httpx.Request("GET", "http://receiver.test")
                raise httpx.ConnectError("refused", request=request)
            return FakeResponse("<e2/>")

    monkeypatch.setattr(client_module, "_http_client", FakeClient())
    monkeypatch.setattr(client_module, "RETRY_COUNT", 3)
    assert client_module.get("/web/about") == "<e2/>"
    assert attempts["count"] == 3


def test_get_exhausts_retries(client_module, monkeypatch):
    class FakeClient:
        def get(self, path, params=None):
            request = httpx.Request("GET", "http://receiver.test")
            raise httpx.ConnectError("refused", request=request)

    monkeypatch.setattr(client_module, "_http_client", FakeClient())
    with pytest.raises(RuntimeError, match="nicht erreichbar"):
        client_module.get("/web/about")


def test_get_http_error(client_module, monkeypatch):
    class FakeClient:
        def get(self, path, params=None):
            return FakeResponse("denied", status=403)

    monkeypatch.setattr(client_module, "_http_client", FakeClient())
    with pytest.raises(RuntimeError, match="HTTP 403"):
        client_module.get("/web/about")


def test_get_invalid_xml(client_module, monkeypatch):
    from mcp_tvbox.helpers.xml import parse

    class FakeClient:
        def get(self, path, params=None):
            return FakeResponse("<broken>")

    monkeypatch.setattr(client_module, "_http_client", FakeClient())
    with pytest.raises(RuntimeError, match="not valid XML"):
        parse(client_module.get("/web/about"))