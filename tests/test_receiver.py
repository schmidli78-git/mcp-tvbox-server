"""Tests for receiver tools."""

import pytest


def test_check_receiver_connection_ok(receiver_module, patch_get, fixture_xml):
    patch_get(receiver_module, {"/web/about": "<e2about>ok</e2about>"})
    result = receiver_module.check_receiver_connection()
    assert result["reachable"] is True
    assert result["url"] == "http://receiver.test"
    assert "ok" in result["response_excerpt"]


def test_check_receiver_connection_error(receiver_module, patch_get):
    patch_get(receiver_module, RuntimeError("offline"))
    result = receiver_module.check_receiver_connection()
    assert result["reachable"] is False
    assert "offline" in result["error"]


def test_get_current_channel_and_program(receiver_module, patch_get, fixture_xml):
    patch_get(receiver_module, {"/web/getcurrent": fixture_xml("getcurrent.xml")})
    result = receiver_module.get_current_channel_and_program()
    # The function strips the "e2" prefix from keys.
    assert result["servicename"] == "Das Erste HD"
    assert result["eventtitle"] == "Tagesschau"
    assert result["eventstart"] == "1700000000"


def test_set_standby_on(receiver_module, patch_get, fixture_xml):
    calls = patch_get(receiver_module, {"/web/powerstate": fixture_xml("action_ok.xml")})
    result = receiver_module.set_standby(True)
    assert result["status"] == "request_sent"
    assert calls[0][1] == {"newstate": 5}


def test_set_standby_off(receiver_module, patch_get, fixture_xml):
    calls = patch_get(receiver_module, {"/web/powerstate": fixture_xml("action_ok.xml")})
    receiver_module.set_standby(False)
    assert calls[0][1] == {"newstate": 4}


def test_action_failure_raises(receiver_module, patch_get, fixture_xml):
    patch_get(receiver_module, {"/web/powerstate": fixture_xml("action_fail.xml")})
    with pytest.raises(RuntimeError, match="receiver rejected"):
        receiver_module.set_standby(True)