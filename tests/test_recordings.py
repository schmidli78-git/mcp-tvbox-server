"""Tests for recording tools, including the delete opt-in."""

import os
import time

import pytest

from conftest import MOVIE_DIR


def _movie_xml(fixture_xml):
    now = int(time.time())
    return fixture_xml(
        "movielist.xml",
        MOVIE1=os.path.join(MOVIE_DIR, "movie1.ts"),
        MOVIE2=os.path.join(MOVIE_DIR, "movie2.ts"),
        OLD_TIME=now - 86400,
        NEW_TIME=now - 3600,
    )


def test_list_recordings(recordings_module, patch_get, fixture_xml):
    patch_get(recordings_module, {"/web/movielist": _movie_xml(fixture_xml)})
    result = recordings_module.list_recordings(limit=100)
    assert result["total"] == 2
    # Sorted newest first.
    assert result["items"][0]["title"] == "Wetter"
    assert result["items"][0]["duration"] == 600
    assert result["items"][0]["size"] == 200000


def test_list_recordings_title_filter(recordings_module, patch_get, fixture_xml):
    patch_get(recordings_module, {"/web/movielist": _movie_xml(fixture_xml)})
    result = recordings_module.list_recordings(title="tagesschau")
    assert result["total"] == 1
    assert result["items"][0]["title"] == "Tagesschau"


def test_list_recordings_channel_filter(recordings_module, patch_get, fixture_xml):
    patch_get(recordings_module, {"/web/movielist": _movie_xml(fixture_xml)})
    result = recordings_module.list_recordings(channel="zdf")
    assert result["total"] == 1


def test_list_recordings_date_filter(recordings_module, patch_get, fixture_xml):
    patch_get(recordings_module, {"/web/movielist": _movie_xml(fixture_xml)})
    today = time.strftime("%Y-%m-%d")
    result = recordings_module.list_recordings(date_from=today)
    # OLD_TIME is 86400s ago (yesterday), NEW_TIME is 3600s ago (today).
    # Only the newer recording matches today.
    assert result["total"] == 1
    assert result["items"][0]["title"] == "Wetter"


def test_list_recordings_invalid_date(recordings_module, patch_get, fixture_xml):
    patch_get(recordings_module, {"/web/movielist": _movie_xml(fixture_xml)})
    with pytest.raises(ValueError):
        recordings_module.list_recordings(date_from="not-a-date")


def test_play_recording(recordings_module, patch_get, fixture_xml):
    def respond(path, params):
        if path == "/web/movielist":
            return _movie_xml(fixture_xml)
        return fixture_xml("action_ok.xml")

    calls = patch_get(recordings_module, respond)
    result = recordings_module.play_recording(os.path.join(MOVIE_DIR, "movie1.ts"))
    assert result["title"] == "Tagesschau"
    assert result["status"] == "request_sent"
    assert calls[-1][0] == "/web/zap"


def test_play_recording_outside_dir(recordings_module, patch_get, fixture_xml):
    patch_get(recordings_module, {"/web/movielist": _movie_xml(fixture_xml)})
    with pytest.raises(ValueError, match="outside"):
        recordings_module.play_recording("/etc/passwd")


def test_play_recording_not_found(recordings_module, patch_get, fixture_xml):
    patch_get(recordings_module, {"/web/movielist": _movie_xml(fixture_xml)})
    with pytest.raises(ValueError, match="not found"):
        recordings_module.play_recording(os.path.join(MOVIE_DIR, "missing.ts"))


def test_play_last_recording(recordings_module, patch_get, fixture_xml):
    def respond(path, params):
        if path == "/web/movielist":
            return _movie_xml(fixture_xml)
        return fixture_xml("action_ok.xml")

    patch_get(recordings_module, respond)
    result = recordings_module.play_last_recording()
    # The newest completed recording is movie2.ts ("Wetter").
    assert result["title"] == "Wetter"
    assert result["selection"] == "latest_completed_recording"


def test_delete_recording_disabled_by_default(recordings_module, patch_get, fixture_xml):
    patch_get(recordings_module, {"/web/movielist": _movie_xml(fixture_xml)})
    with pytest.raises(RuntimeError, match="disabled"):
        recordings_module.delete_recording_by_title("Tagesschau")


def test_delete_recording_enabled(recordings_module, monkeypatch, fixture_xml):
    # Enable delete opt-in for this test.
    monkeypatch.setattr(recordings_module, "_DELETE_ENABLED", True)
    calls = []

    def fake_get(path, params=None):
        calls.append((path, params))
        if path == "/web/movielist":
            return _movie_xml(fixture_xml)
        return fixture_xml("action_ok.xml")

    monkeypatch.setattr(recordings_module, "get", fake_get)
    result = recordings_module.delete_recording(
        os.path.join(MOVIE_DIR, "movie1.ts")
    )
    assert result["deleted"] == "Tagesschau"
    assert result["status"] == "request_sent"
    assert calls[-1][0] == "/web/moviedelete"


def test_delete_recording_by_title_unique(recordings_module, monkeypatch, fixture_xml):
    # delete_recording_by_title checks os.getenv directly, not _DELETE_ENABLED.
    # delete_recording checks _DELETE_ENABLED (module-level constant).
    monkeypatch.setenv("TVBOX_ENABLE_DELETE_RECORDING", "1")
    monkeypatch.setattr(recordings_module, "_DELETE_ENABLED", True)

    def fake_get(path, params=None):
        if path == "/web/movielist":
            return _movie_xml(fixture_xml)
        return fixture_xml("action_ok.xml")

    monkeypatch.setattr(recordings_module, "get", fake_get)
    result = recordings_module.delete_recording_by_title("Tagesschau")
    assert result["title"] == "Tagesschau"
    assert result["deleted"] == "Tagesschau"


def test_delete_recording_by_title_ambiguous(recordings_module, monkeypatch, fixture_xml):
    monkeypatch.setenv("TVBOX_ENABLE_DELETE_RECORDING", "1")

    def fake_get(path, params=None):
        if path == "/web/movielist":
            return _movie_xml(fixture_xml)
        return fixture_xml("action_ok.xml")

    monkeypatch.setattr(recordings_module, "get", fake_get)
    # 'e' matches both recordings -> ambiguous.
    result = recordings_module.delete_recording_by_title("e")
    assert result["status"] == "ambiguous"


def test_play_recording_by_title_ambiguous(recordings_module, patch_get, fixture_xml):
    patch_get(recordings_module, {"/web/movielist": _movie_xml(fixture_xml)})
    result = recordings_module.play_recording_by_title("e")
    assert result["status"] == "ambiguous"


def test_parse_recording_duration(recordings_module):
    from mcp_tvbox.helpers.formatting import parse_recording_duration

    assert parse_recording_duration("45:30") == 2730
    assert parse_recording_duration("1:30:00") == 5400
    assert parse_recording_duration("3600") == 3600
    assert parse_recording_duration(None) == 0
    assert parse_recording_duration("garbage") == 0