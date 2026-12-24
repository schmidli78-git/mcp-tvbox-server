"""Tests for channel tools."""

import pytest


def test_list_bouquets_tv(channels_module, patch_get, fixture_xml):
    calls = patch_get(channels_module, {"/web/getservices": fixture_xml("bouquets.xml")})
    result = channels_module.list_bouquets()
    assert [b["name"] for b in result] == ["Favoriten", "Popcorn"]
    assert calls[0][1] is None  # tv uses no sRef


def test_list_bouquets_radio(channels_module, patch_get, fixture_xml):
    calls = patch_get(channels_module, {"/web/getservices": fixture_xml("bouquets.xml")})
    channels_module.list_bouquets("radio")
    assert calls[0][1] == {"sRef": "1:7:2:0:0:0:0:0:0:0:"}


def test_list_bouquets_invalid_type(channels_module):
    with pytest.raises(ValueError):
        channels_module.list_bouquets("newspaper")


def test_list_channels_all(channels_module, patch_get, fixture_xml):
    patch_get(channels_module, {"/web/getallservices": fixture_xml("services.xml")})
    result = channels_module.list_channels(limit=100)
    names = [item["name"] for item in result["items"]]
    # Deduplicated by reference; duplicate "Das Erste HD" removed.
    assert result["total"] == 5
    assert "Das Erste HD" in names
    assert result["has_more"] is False


def test_list_channels_search_case_insensitive(channels_module, patch_get, fixture_xml):
    patch_get(channels_module, {"/web/getallservices": fixture_xml("services.xml")})
    result = channels_module.list_channels(search="srf2", limit=100)
    # 'srf2' also matches 'SRF zwei HD' and 'SRF zwei' via number words.
    assert result["total"] == 2


def test_list_channels_bouquet_reference(channels_module, patch_get, fixture_xml):
    calls = patch_get(channels_module, {"/web/getservices": fixture_xml("services.xml")})
    result = channels_module.list_channels(bouquet_reference="1:7:1:FFFFFF00:0:0:0:0:0:0:")
    assert calls[0][1] == {"sRef": "1:7:1:FFFFFF00:0:0:0:0:0:0:"}
    assert result["total"] == 5


def test_list_channels_pagination(channels_module, patch_get, fixture_xml):
    patch_get(channels_module, {"/web/getallservices": fixture_xml("services.xml")})
    result = channels_module.list_channels(limit=2, offset=0)
    assert len(result["items"]) == 2
    assert result["has_more"] is True
    result2 = channels_module.list_channels(limit=2, offset=4)
    assert len(result2["items"]) == 1
    assert result2["has_more"] is False


def test_list_channels_empty_bouquet_reference(channels_module):
    with pytest.raises(ValueError):
        channels_module.list_channels(bouquet_reference="   ")


def test_switch_channel(channels_module, patch_get, fixture_xml):
    calls = patch_get(channels_module, {"/web/zap": fixture_xml("action_ok.xml")})
    result = channels_module.switch_channel("1:0:1:75E:801:7E4:FFFF0000:0:0:0:")
    assert result["status"] == "request_sent"
    assert calls[0][1] == {"sRef": "1:0:1:75E:801:7E4:FFFF0000:0:0:0:"}


def test_switch_channel_empty(channels_module):
    with pytest.raises(ValueError):
        channels_module.switch_channel("")


def test_switch_to_channel_by_name_exact(channels_module, patch_get, fixture_xml):
    def respond(path, params):
        if path == "/web/getallservices":
            return fixture_xml("services.xml")
        return fixture_xml("action_ok.xml")

    patch_get(channels_module, respond)
    result = channels_module.switch_to_channel_by_name("ZDF")
    assert result["channel"] == "ZDF"
    assert result["status"] == "request_sent"


def test_switch_to_channel_by_name_partial(channels_module, patch_get, fixture_xml):
    def respond(path, params):
        if path == "/web/getallservices":
            return fixture_xml("services.xml")
        return fixture_xml("action_ok.xml")

    patch_get(channels_module, respond)
    result = channels_module.switch_to_channel_by_name("tagesschau")
    assert result["channel"] == "tagesschau24"


def test_switch_to_channel_by_name_hd_variant(channels_module, patch_get, fixture_xml):
    def respond(path, params):
        if path == "/web/getallservices":
            return fixture_xml("services.xml")
        return fixture_xml("action_ok.xml")

    patch_get(channels_module, respond)
    # 'srf' matches both 'SRF zwei HD' and 'SRF zwei'. Since both normalize
    # to the same variant name and exactly one carries the HD marker,
    # the HD variant wins.
    result = channels_module.switch_to_channel_by_name("srf")
    assert result["channel"] == "SRF zwei HD"


def test_switch_to_channel_by_name_exact_wins_over_hd(channels_module, patch_get, fixture_xml):
    def respond(path, params):
        if path == "/web/getallservices":
            return fixture_xml("services.xml")
        return fixture_xml("action_ok.xml")

    patch_get(channels_module, respond)
    # An exact match ('SRF zwei') takes priority over the HD variant.
    result = channels_module.switch_to_channel_by_name("SRF zwei")
    assert result["channel"] == "SRF zwei"


def test_switch_to_channel_by_name_ambiguous(channels_module, patch_get, fixture_xml):
    patch_get(channels_module, {"/web/getallservices": fixture_xml("services.xml")})
    result = channels_module.switch_to_channel_by_name("hd")
    assert result["status"] == "ambiguous"
    assert len(result["matches"]) == 2


def test_switch_to_channel_by_name_not_found(channels_module, patch_get, fixture_xml):
    patch_get(channels_module, {"/web/getallservices": fixture_xml("services.xml")})
    result = channels_module.switch_to_channel_by_name("nonexistent")
    assert result["status"] == "not_found"


def test_switch_to_channel_by_name_empty(channels_module):
    with pytest.raises(ValueError):
        channels_module.switch_to_channel_by_name("")