"""The integration inside a real Home Assistant, with a made-up API."""

from datetime import timedelta
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.tvguideapi.const import DOMAIN

URL = "https://api.tvguideapi.com/v1"
ONE = {"id": "ch_one", "name": "Harbour One", "logo": "https://example.com/one.png"}
TWO = {"id": "ch_two", "name": "Harbour Two", "logo": None}


@pytest.fixture(autouse=True)
def custom(enable_custom_integrations: None) -> None:
    """Lets Home Assistant load the integration from this folder."""


def guide(*channels: str) -> dict[str, Any]:
    """An hour each from the last full hour: A1, A2 and so on, twenty of them."""
    begin = dt_util.utcnow().replace(minute=0, second=0, microsecond=0)
    at = lambda n: (begin + timedelta(hours=n)).strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    return {"data": [{"channel": c, "start": at(n), "stop": at(n + 1), "title": f"Show {n}", "description": "Words.", "episode": {"season": 1, "number": n + 1}} for c in channels for n in range(20)], "meta": {}}


def entry(*channels: dict[str, Any]) -> MockConfigEntry:
    return MockConfigEntry(domain=DOMAIN, title="TV Guide", data={CONF_API_KEY: "key_test"}, options={"channels": list(channels)})


async def start(hass: HomeAssistant, web: Any, *channels: dict[str, Any]) -> MockConfigEntry:
    web.get(f"{URL}/guide", json=guide(*(c["id"] for c in channels)))
    e = entry(*channels)
    e.add_to_hass(hass)
    await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    return e


async def test_setting_it_up(hass: HomeAssistant, aioclient_mock: Any) -> None:
    aioclient_mock.get(f"{URL}/usage", json={"data": {"plan": "live"}})
    aioclient_mock.get(f"{URL}/channels/search", json={"data": [{**ONE, "country": "GB"}, {**TWO, "country": "GB"}]})
    aioclient_mock.get(f"{URL}/guide", json=guide("ch_one", "ch_two"))
    flow = hass.config_entries.flow
    r = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    r = await flow.async_configure(r["flow_id"], {CONF_API_KEY: " key_test "})
    assert r["step_id"] == "find"
    r = await flow.async_configure(r["flow_id"], {"name": "harbour", "country": "GB"})
    assert r["step_id"] == "pick"
    r = await flow.async_configure(r["flow_id"], {"channels": ["ch_one"], "more": True})
    assert r["step_id"] == "find" and r["description_placeholders"] == {"chosen": "Harbour One"}
    r = await flow.async_configure(r["flow_id"], {"name": "harbour"})
    r = await flow.async_configure(r["flow_id"], {"channels": ["ch_one", "ch_two"]})
    assert r["type"] is FlowResultType.CREATE_ENTRY and r["data"] == {CONF_API_KEY: "key_test"}
    assert [c["id"] for c in r["options"]["channels"]] == ["ch_one", "ch_two"]
    await hass.async_block_till_done()
    assert hass.states.get("sensor.tv_guide_harbour_one").state == "Show 0"
    # The same key a second time.
    r = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    r = await flow.async_configure(r["flow_id"], {CONF_API_KEY: "key_test"})
    assert r["type"] is FlowResultType.ABORT and r["reason"] == "already_configured"


@pytest.mark.parametrize(("answer", "said"), [
    ({"json": {"data": {"plan": "free"}}}, "free_key"),
    ({"status": 401, "json": {"error": {"code": "unauthorized", "message": "No."}}}, "invalid_auth"),
    ({"status": 429, "json": {}}, "too_many"),
    ({"status": 503, "text": "<html>"}, "cannot_connect"),
    ({"exc": TimeoutError()}, "cannot_connect"),
])
async def test_keys_that_will_not_do(hass: HomeAssistant, aioclient_mock: Any, answer: dict[str, Any], said: str) -> None:
    aioclient_mock.get(f"{URL}/usage", **answer)
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {CONF_API_KEY: "bad"})
    assert r["type"] is FlowResultType.FORM and r["errors"] == {"base": said}


async def test_nothing_found_and_nothing_chosen(hass: HomeAssistant, aioclient_mock: Any) -> None:
    aioclient_mock.get(f"{URL}/usage", json={"data": {"plan": "live"}})
    aioclient_mock.get(f"{URL}/channels/search", json={"data": []})
    flow = hass.config_entries.flow
    r = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    r = await flow.async_configure(r["flow_id"], {CONF_API_KEY: "key_test"})
    r = await flow.async_configure(r["flow_id"], {"name": "zzz"})
    assert r["errors"] == {"name": "none_found"}
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{URL}/channels/search", json={"data": [ONE]})
    r = await flow.async_configure(r["flow_id"], {"name": "one"})
    r = await flow.async_configure(r["flow_id"], {})
    assert r["step_id"] == "pick" and r["errors"] == {"base": "none_chosen"}


async def test_the_sensor_follows_the_guide_without_asking_again(hass: HomeAssistant, aioclient_mock: Any, freezer: Any) -> None:
    freezer.move_to("2026-12-24T19:20:00+00:00")
    await start(hass, aioclient_mock, ONE)
    s = hass.states.get("sensor.tv_guide_harbour_one")
    assert s.state == "Show 0" and s.attributes["next_title"] == "Show 1" and s.attributes["episode"] == "S1E1"
    assert s.attributes["entity_picture"] == ONE["logo"] and s.attributes["end"] == dt_util.parse_datetime("2026-12-24T20:00:00+00:00")
    calls = aioclient_mock.call_count
    freezer.move_to("2026-12-24T20:00:00+00:00")
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    assert hass.states.get("sensor.tv_guide_harbour_one").state == "Show 1" and aioclient_mock.call_count == calls


async def test_the_calendar(hass: HomeAssistant, aioclient_mock: Any, freezer: Any) -> None:
    freezer.move_to("2026-12-24T19:20:00+00:00")
    await start(hass, aioclient_mock, ONE)
    s = hass.states.get("calendar.tv_guide_harbour_one")
    assert s.state == "on" and s.attributes["message"] == "Show 0" and s.attributes["location"] == "Harbour One"
    got = await hass.services.async_call("calendar", "get_events", {"entity_id": s.entity_id, "start_date_time": "2026-12-24 21:00:00+00:00", "end_date_time": "2026-12-24 23:00:00+00:00"}, blocking=True, return_response=True)
    assert [e["summary"] for e in got[s.entity_id]["events"]] == ["Show 2", "Show 3"]


async def test_the_blueprint_comes_before_the_programme(hass: HomeAssistant, aioclient_mock: Any, freezer: Any, tmp_path: Any) -> None:
    freezer.move_to("2026-12-24T19:20:00+00:00")
    await start(hass, aioclient_mock, ONE)
    path = Path(__file__).parent.parent / "blueprints/automation/tvguideapi/before_a_programme.yaml"
    from homeassistant.components.blueprint import models
    from homeassistant.util.yaml import load_yaml
    from homeassistant.components.automation.config import AUTOMATION_BLUEPRINT_SCHEMA
    bp = models.Blueprint(load_yaml(path), expected_domain="automation", schema=AUTOMATION_BLUEPRINT_SCHEMA)
    seen = []
    hass.bus.async_listen("told", lambda e: seen.append(e.data))
    with patch("homeassistant.components.blueprint.models.DomainBlueprints.async_get_blueprint", return_value=bp):
        assert await async_setup_component(hass, "automation", {"automation": {"use_blueprint": {"path": "x.yaml", "input": {
            "channel": "calendar.tv_guide_harbour_one", "programme": "show 1", "actions": [{"event": "told", "event_data": {"title": "{{ title }}", "channel": "{{ channel }}", "starts": "{{ starts }}"}}]}}}})
        await hass.async_block_till_done()
    for minute in (54, 55, 56):
        freezer.move_to(f"2026-12-24T19:{minute}:01+00:00")
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done()
        assert len(seen) == (minute >= 55)
    await hass.services.async_call("automation", "turn_off", {"entity_id": "all"}, blocking=True)
    assert seen[0]["title"] == "Show 1" and seen[0]["channel"] == "Harbour One" and len(seen[0]["starts"]) == 5


async def test_a_failed_read_keeps_what_is_here(hass: HomeAssistant, aioclient_mock: Any, freezer: Any) -> None:
    freezer.move_to("2026-12-24T19:20:00+00:00")
    e = await start(hass, aioclient_mock, ONE)
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{URL}/guide", status=500)
    await e.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert not e.runtime_data.last_update_success and e.runtime_data.update_interval == timedelta(minutes=10)
    assert hass.states.get("sensor.tv_guide_harbour_one").state == "Show 0"
    freezer.move_to("2026-12-25T18:00:00+00:00")
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    # A day later nothing is left to go on.
    assert hass.states.get("sensor.tv_guide_harbour_one").state == "unavailable"


async def test_a_key_that_stops_working_is_asked_for_again(hass: HomeAssistant, aioclient_mock: Any) -> None:
    aioclient_mock.get(f"{URL}/guide", status=401, json={"error": {"code": "unauthorized", "message": "No."}})
    e = entry(ONE)
    e.add_to_hass(hass)
    await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    assert e.state is ConfigEntryState.SETUP_ERROR
    [f] = hass.config_entries.flow.async_progress()
    assert f["step_id"] == "reauth_confirm"
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{URL}/usage", json={"data": {"plan": "live"}})
    aioclient_mock.get(f"{URL}/guide", json=guide("ch_one"))
    r = await hass.config_entries.flow.async_configure(f["flow_id"], {CONF_API_KEY: "key_new"})
    await hass.async_block_till_done()
    assert r["reason"] == "reauth_successful" and e.data[CONF_API_KEY] == "key_new" and e.state is ConfigEntryState.LOADED


async def test_adding_and_removing_channels(hass: HomeAssistant, aioclient_mock: Any) -> None:
    e = await start(hass, aioclient_mock, ONE)
    aioclient_mock.get(f"{URL}/channels/search", json={"data": [TWO]})
    flow = hass.config_entries.options
    r = await flow.async_init(e.entry_id)
    r = await flow.async_configure(r["flow_id"], {"next_step_id": "find"})
    r = await flow.async_configure(r["flow_id"], {"name": "two"})
    r = await flow.async_configure(r["flow_id"], {"channels": ["ch_two"]})
    await hass.async_block_till_done()
    assert r["type"] is FlowResultType.CREATE_ENTRY and hass.states.get("sensor.tv_guide_harbour_two")
    r = await flow.async_init(e.entry_id)
    r = await flow.async_configure(r["flow_id"], {"next_step_id": "remove"})
    r = await flow.async_configure(r["flow_id"], {"channels": ["ch_one"]})
    await hass.async_block_till_done()
    assert [x.unique_id for x in er.async_entries_for_config_entry(er.async_get(hass), e.entry_id)] == [f"{e.entry_id}_ch_two"] * 2
    assert hass.states.get("sensor.tv_guide_harbour_one") is None
    assert await hass.config_entries.async_unload(e.entry_id)
