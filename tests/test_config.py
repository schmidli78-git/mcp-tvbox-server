"""Tests for configuration handling in the modular package."""

from conftest import MOVIE_DIR


def test_receiver_defaults(config_module):
    assert config_module.BOX_URL == "http://receiver.test"
    assert config_module.BOX_USER == ""
    assert config_module.BOX_PASSWORD == ""
    assert config_module.TIMEOUT == 2.0
    assert config_module.CONNECT_TIMEOUT == 1.0
    assert config_module.RETRY_COUNT == 2
    assert config_module.RETRY_DELAY == 0.0
    assert config_module.MOVIE_DIR == MOVIE_DIR


def test_mcp_defaults(config_module):
    assert config_module.MCP_HOST == "127.0.0.1"
    assert config_module.MCP_PORT == 8999
    assert config_module.MCP_PATH == "/mcp"
    assert "127.0.0.1:8999" in config_module.ALLOWED_HOSTS
    assert "http://127.0.0.1:8999" in config_module.ALLOWED_ORIGINS


def test_retry_count_minimum(config_module):
    assert config_module.RETRY_COUNT >= 1
    assert config_module.RETRY_DELAY >= 0.0


def test_auth_none_without_user(client_module):
    assert client_module._auth is None