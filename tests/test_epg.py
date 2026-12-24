"""Tests for EPG tools."""

import time

import pytest


def _now():
    return int(time.time())


def test_get_epg_for_service(epg_module, patch_get, fixture_xml):
    now = _now()
    xml = fixture_xml("epgservice.xml", START=now + 3600, START2=now + 4500)
    calls = patch_get(epg_module, {"/web/epgservice": xml})
    result = epg_module.get_epg_for_service("1:0:1:75E:801:7E4:FFFF0000:0:0:0:")
    assert result["total"] == 2
    # Sorted by start time.
    assert result["items"][0]["event_id"] == "1001"
    assert result["items"][0]["start_time"]
    assert result["items"][0]["duration_min"] == 15
    assert calls[0][1]["endTime"] == 360  # 6 hours * 60


def test_get_epg_for_service_empty_ref(epg_module):
    with pytest.raises(ValueError):
        epg_module.get_epg_for_service("")


def test_get_epg_for_service_hours_range(epg_module):
    with pytest.raises(ValueError):
        epg_module.get_epg_for_service("ref", hours=100)


def test_search_epg_only_upcoming(epg_module, patch_get, fixture_xml):
    now = _now()
    xml = fixture_xml(
        "epgsearch.xml",
        NOW=now,
        PAST=now - 7200,
        FUTURE=now + 3600,
    )
    patch_get(epg_module, {"/web/epgsearch": xml})
    result = epg_module.search_epg("Tagesschau")
    # The past broadcast is excluded; two upcoming remain.
    assert result["total"] == 2
    assert all(item["start_unix"] > now - 900 for item in result["items"])


def test_search_epg_channel_filter(epg_module, patch_get, fixture_xml):
    now = _now()
    xml = fixture_xml("epgsearch.xml", NOW=now, PAST=now - 7200, FUTURE=now + 3600)
    patch_get(epg_module, {"/web/epgsearch": xml})
    result = epg_module.search_epg("Tagesschau", channel="Das Erste")
    assert result["total"] == 1
    assert result["items"][0]["channel"] == "Das Erste HD"


def test_search_epg_within_hours(epg_module, patch_get, fixture_xml):
    now = _now()
    xml = fixture_xml("epgsearch.xml", NOW=now, PAST=now - 7200, FUTURE=now + 3600)
    patch_get(epg_module, {"/web/epgsearch": xml})
    result = epg_module.search_epg("Tagesschau", within_hours=2)
    # FUTURE (+1h) is inside 2h; NOW is running and inside.
    assert result["total"] == 2


def test_search_epg_empty_query(epg_module):
    with pytest.raises(ValueError):
        epg_module.search_epg("")


def test_search_epg_sorted_and_paged(epg_module, patch_get, fixture_xml):
    now = _now()
    xml = fixture_xml("epgsearch.xml", NOW=now, PAST=now - 7200, FUTURE=now + 3600)
    patch_get(epg_module, {"/web/epgsearch": xml})
    result = epg_module.search_epg("Tagesschau", limit=1, offset=0)
    assert result["items"][0]["start_unix"] == now
    assert result["has_more"] is True


def test_watch_now(epg_module, channels_module, patch_get, fixture_xml):
    now = _now()
    xml = fixture_xml("epgsearch.xml", NOW=now, PAST=now - 7200, FUTURE=now + 3600)

    def respond(path, params):
        if path == "/web/epgsearch":
            return xml
        return fixture_xml("action_ok.xml")

    # Patch both epg and channels modules (watch_now calls switch_channel).
    patch_get(epg_module, respond)
    patch_get(channels_module, {"/web/zap": fixture_xml("action_ok.xml")})
    result = epg_module.watch_now("Tagesschau")
    assert result["channel"] == "Das Erste HD"
    assert result["programme"] == "Tagesschau"
    assert result["status"] == "request_sent"


def test_watch_now_not_found(epg_module, patch_get, fixture_xml):
    # The fake get ignores query params (OpenWebif does the filtering),
    # so return an empty EPG list to simulate no matches.
    patch_get(epg_module, {"/web/epgsearch": "<?xml version='1.0'?><e2epgsearch/>"})
    result = epg_module.watch_now("nonexistent")
    assert result["status"] == "not_found"