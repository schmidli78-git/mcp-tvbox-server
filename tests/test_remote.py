"""Tests for remote control tools."""

import pytest


def test_press_remote_key_ok(remote_module, patch_get, fixture_xml):
    calls = patch_get(remote_module, {"/web/remotecontrol": fixture_xml("action_ok.xml")})
    result = remote_module.press_remote_key("OK")
    assert result["status"] == "request_sent"
    assert calls[0][1] == {"command": 352}


def test_press_remote_key_normalization(remote_module, patch_get, fixture_xml):
    calls = patch_get(remote_module, {"/web/remotecontrol": fixture_xml("action_ok.xml")})
    remote_module.press_remote_key("channel-up")
    assert calls[0][1] == {"command": 402}


def test_press_remote_key_unsupported(remote_module):
    with pytest.raises(ValueError, match="Unsupported key"):
        remote_module.press_remote_key("TURBO")


def test_press_remote_key_empty(remote_module):
    with pytest.raises(ValueError):
        remote_module.press_remote_key("")


def test_volume_up(remote_module, patch_get, fixture_xml):
    calls = patch_get(remote_module, {"/web/remotecontrol": fixture_xml("action_ok.xml")})
    remote_module.volume_up()
    assert calls[0][1] == {"command": 115}


def test_volume_down(remote_module, patch_get, fixture_xml):
    calls = patch_get(remote_module, {"/web/remotecontrol": fixture_xml("action_ok.xml")})
    remote_module.volume_down()
    assert calls[0][1] == {"command": 114}


def test_toggle_mute(remote_module, patch_get, fixture_xml):
    calls = patch_get(remote_module, {"/web/remotecontrol": fixture_xml("action_ok.xml")})
    remote_module.toggle_mute()
    assert calls[0][1] == {"command": 113}