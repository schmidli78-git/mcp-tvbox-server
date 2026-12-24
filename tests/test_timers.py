"""Tests for timer tools."""

import time

import pytest


def _timer_xml(fixture_xml):
    now = int(time.time())
    return fixture_xml(
        "timerlist.xml",
        FUTURE_BEGIN=now + 3600,
        FUTURE_END=now + 7200,
        PAST_BEGIN=now - 86400,
        PAST_END=now - 82800,
    )


def test_list_timers_default_excludes_completed(timers_module, patch_get, fixture_xml):
    patch_get(timers_module, {"/web/timerlist": _timer_xml(fixture_xml)})
    result = timers_module.list_timers()
    assert result["total"] == 1
    assert result["items"][0]["title"] == "Tagesschau"
    assert result["items"][0]["status"] == "upcoming"
    assert result["items"][0]["start_unix"]
    assert result["items"][0]["service_reference"]


def test_list_timers_include_completed(timers_module, patch_get, fixture_xml):
    patch_get(timers_module, {"/web/timerlist": _timer_xml(fixture_xml)})
    result = timers_module.list_timers(include_completed=True)
    assert result["total"] == 2
    statuses = {item["status"] for item in result["items"]}
    assert statuses == {"upcoming", "completed"}


def test_list_timers_title_filter(timers_module, patch_get, fixture_xml):
    patch_get(timers_module, {"/web/timerlist": _timer_xml(fixture_xml)})
    result = timers_module.list_timers(title="wetter", include_completed=True)
    assert result["total"] == 1
    assert result["items"][0]["title"] == "Wetter"


def test_list_timers_channel_filter(timers_module, patch_get, fixture_xml):
    patch_get(timers_module, {"/web/timerlist": _timer_xml(fixture_xml)})
    result = timers_module.list_timers(channel="zdf", include_completed=True)
    assert result["total"] == 1


def test_list_timers_date_filter(timers_module, patch_get, fixture_xml):
    patch_get(timers_module, {"/web/timerlist": _timer_xml(fixture_xml)})
    today = time.strftime("%Y-%m-%d")
    result = timers_module.list_timers(date_from=today, include_completed=True)
    assert result["total"] == 1  # only the future timer is today or later


def test_list_timers_invalid_date(timers_module, patch_get, fixture_xml):
    patch_get(timers_module, {"/web/timerlist": _timer_xml(fixture_xml)})
    with pytest.raises(ValueError):
        timers_module.list_timers(date_from="2026-13-01")


def test_create_timer_by_event(timers_module, patch_get, fixture_xml):
    now = int(time.time())
    calls = patch_get(timers_module, {"/web/timeradd": fixture_xml("action_ok.xml")})
    result = timers_module.create_timer_by_event(
        event_id="2001",
        service_reference="1:0:1:75E:801:7E4:FFFF0000:0:0:0:",
        start_unix=now + 3600,
        end_unix=now + 4500,
        title="Tagesschau",
        description="Nachrichten.",
        pre_padding_min=2,
        post_padding_min=5,
    )
    params = calls[0][1]
    assert params["sRef"] == "1:0:1:75E:801:7E4:FFFF0000:0:0:0:"
    assert params["begin"] == now + 3600 - 120
    assert params["end"] == now + 4500 + 300
    assert params["eit"] == "2001"
    assert params["name"] == "Tagesschau"
    assert params["dirname"] == "/tmp/mcp_tvbox_test_movies"
    assert result["recording"] == "Tagesschau"
    assert result["status"] == "request_sent"


def test_create_timer_by_event_past(timers_module, patch_get, fixture_xml):
    now = int(time.time())
    patch_get(timers_module, {"/web/timeradd": fixture_xml("action_ok.xml")})
    with pytest.raises(ValueError, match="already ended"):
        timers_module.create_timer_by_event(
            event_id="1", service_reference="ref",
            start_unix=now - 7200, end_unix=now - 3600, title="x",
        )


def test_create_timer_by_event_bad_range(timers_module):
    with pytest.raises(ValueError):
        timers_module.create_timer_by_event(
            event_id="1", service_reference="ref",
            start_unix=100, end_unix=50, title="x",
        )


def test_create_timer_by_name_ambiguous(timers_module, epg_module, patch_get, fixture_xml):
    now = int(time.time())
    xml = fixture_xml("epgsearch.xml", NOW=now, PAST=now - 7200, FUTURE=now + 3600)

    def respond(path, params):
        if path == "/web/epgsearch":
            return xml
        return fixture_xml("action_ok.xml")

    # Patch both timers and epg modules (create_timer_by_name calls search_epg).
    patch_get(timers_module, respond)
    patch_get(epg_module, respond)
    # 'Tagesschau' matches two upcoming events (NOW and FUTURE).
    # create_timer_by_name filters out running events, so NOW is excluded.
    # Only FUTURE remains -> single match -> creates timer.
    result = timers_module.create_timer_by_name("Tagesschau", which="ask")
    assert result["status"] == "request_sent"


def test_create_timer_by_name_next(timers_module, epg_module, patch_get, fixture_xml):
    now = int(time.time())
    xml = fixture_xml("epgsearch.xml", NOW=now, PAST=now - 7200, FUTURE=now + 3600)

    def respond(path, params):
        if path == "/web/epgsearch":
            return xml
        return fixture_xml("action_ok.xml")

    # Patch both timers and epg modules.
    patch_get(timers_module, respond)
    patch_get(epg_module, respond)
    # 'next' with exact matches picks the earliest upcoming non-running event.
    # NOW is running (excluded), FUTURE is not running.
    result = timers_module.create_timer_by_name("Tagesschau", which="next")
    assert result["status"] == "request_sent"
    assert result["start_unix"] == now + 3600


def test_create_timer_by_name_not_found(timers_module, epg_module, patch_get, fixture_xml):
    # The fake get ignores query params, so return an empty EPG list.
    empty = "<?xml version='1.0'?><e2epgsearch/>"
    patch_get(timers_module, {"/web/epgsearch": empty})
    patch_get(epg_module, {"/web/epgsearch": empty})
    result = timers_module.create_timer_by_name("nonexistent")
    assert result["status"] == "not_found"


def test_delete_timer(timers_module, patch_get, fixture_xml):
    calls = patch_get(timers_module, {"/web/timerdelete": fixture_xml("action_ok.xml")})
    result = timers_module.delete_timer("1:0:1:75E:801:7E4:FFFF0000:0:0:0:", 1000, 2000)
    assert result["status"] == "request_sent"
    assert calls[0][1] == {
        "sRef": "1:0:1:75E:801:7E4:FFFF0000:0:0:0:",
        "begin": 1000,
        "end": 2000,
    }


def test_delete_timer_invalid_range(timers_module):
    with pytest.raises(ValueError):
        timers_module.delete_timer("ref", 2000, 1000)


def test_delete_timer_by_name_unique(timers_module, patch_get, fixture_xml):
    def respond(path, params):
        if path == "/web/timerlist":
            return _timer_xml(fixture_xml)
        return fixture_xml("action_ok.xml")

    calls = patch_get(timers_module, respond)
    result = timers_module.delete_timer_by_name("Tagesschau")
    assert result["deleted"] == "Tagesschau"
    assert result["status"] == "request_sent"
    assert calls[-1][0] == "/web/timerdelete"


def test_delete_timer_by_name_not_found(timers_module, patch_get, fixture_xml):
    patch_get(timers_module, {"/web/timerlist": _timer_xml(fixture_xml)})
    result = timers_module.delete_timer_by_name("nonexistent")
    assert result["status"] == "not_found"