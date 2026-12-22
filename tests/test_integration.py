"""End-to-end tests against responses taken from the HAR capture."""

import json

from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.const import CONF_HOST
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.grandview_screen.const import DOMAIN, SCAN_INTERVAL

HOST = "192.0.2.10"
INFO = f"http://{HOST}/GetDevInfoList.js"
OPEN = f"http://{HOST}/Open.js?a=100"
CLOSE = f"http://{HOST}/Close.js?a=100"
STOP = f"http://{HOST}/Stop.js?a=100"
COVER = "cover.test"
HTML = {"Content-Type": "text/html"}


def info(status, screen_id="123", host=HOST):
    other = {"id": "999", "ip": "10.0.0.1", "name": "OTHER", "status": "Opened"}
    this = {"ver": "1.0", "id": screen_id, "ip": host, "name": "TEST",
            "pass": "x", "pass2": "y", "status": status}
    return json.dumps({"currentIp": host, "devInfo": [other, this]})


async def setup(hass, mock, status="Closed"):
    mock.get(INFO, text=info(status), headers=HTML)
    entry = MockConfigEntry(domain=DOMAIN, unique_id="123", data={CONF_HOST: HOST})
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def poll(hass):
    async_fire_time_changed(hass, dt_util.utcnow() + SCAN_INTERVAL * 2)
    await hass.async_block_till_done(wait_background_tasks=True)


async def submit(hass, host):
    flow = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert flow["type"] == "form"
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {CONF_HOST: host}
    )
    await hass.async_block_till_done()
    return result


async def test_onboarding(hass, aioclient_mock):
    aioclient_mock.get(INFO, text=info("Closed"), headers=HTML)
    result = await submit(hass, f" {HOST} ")
    assert result["type"] == "create_entry"
    assert result["title"] == "TEST"
    assert result["data"] == {CONF_HOST: HOST}
    assert hass.states.get(COVER).state == "open"
    assert len(hass.states.async_all()) == 1
    assert (await submit(hass, HOST))["reason"] == "already_configured"


@pytest.mark.parametrize("host", [HOST, "http://bad/"])
async def test_onboarding_wrong_address(hass, aioclient_mock, host):
    aioclient_mock.get(INFO, text="<html>a router</html>")
    result = await submit(hass, host)
    assert result["errors"] == {"base": "cannot_connect"}


@pytest.mark.parametrize(
    ("status", "state"),
    [("Opened", "closed"), ("Opening", "closing"), ("Closed", "open"),
     ("Closing", "opening"), ("Something", "unknown")],
)
async def test_status(hass, aioclient_mock, status, state):
    await setup(hass, aioclient_mock, status)
    assert hass.states.get(COVER).state == state
    assert hass.states.get(COVER).attributes["status"] == status


@pytest.mark.parametrize(
    ("service", "url", "start", "answer", "state"),
    [("close_cover", OPEN, "Closed", "Opening", "closing"),
     ("open_cover", CLOSE, "Opened", "Closing", "opening"),
     # The real stop status is not in the capture; "Stopped" is a stand-in.
     ("stop_cover", STOP, "Opening", "Stopped", "open"),
     ("stop_cover", STOP, "Closing", "Stopped", "open"),
     ("stop_cover", STOP, "Closed", "Stopped", "open"),
     ("stop_cover", STOP, "Opened", "Stopped", "closed")],
)
async def test_command(hass, aioclient_mock, service, url, start, answer, state):
    await setup(hass, aioclient_mock, start)
    aioclient_mock.get(url, text=json.dumps({"status": answer}), headers=HTML)
    await hass.services.async_call("cover", service, {"entity_id": COVER}, blocking=True)
    assert str(aioclient_mock.mock_calls[-1][1]) == url
    cover = hass.states.get(COVER)
    assert cover.state == state
    assert cover.attributes["status"] == answer
    assert cover.attributes.get("assumed_state", False) == (answer == "Stopped")


async def test_command_failure(hass, aioclient_mock):
    await setup(hass, aioclient_mock)
    aioclient_mock.get(OPEN, exc=TimeoutError)
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            "cover", "close_cover", {"entity_id": COVER}, blocking=True
        )
    assert hass.states.get(COVER).state == "open"


async def test_polling_sees_outside_changes_and_outages(hass, aioclient_mock):
    entry = await setup(hass, aioclient_mock)
    aioclient_mock.clear_requests()
    aioclient_mock.get(INFO, text=info("Opened"), headers=HTML)
    await poll(hass)
    assert hass.states.get(COVER).state == "closed"
    aioclient_mock.clear_requests()
    aioclient_mock.get(INFO, exc=TimeoutError)
    await poll(hass)
    assert hass.states.get(COVER).state == "unavailable"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_offline_at_startup_retries(hass, aioclient_mock):
    aioclient_mock.get(INFO, exc=TimeoutError)
    entry = MockConfigEntry(domain=DOMAIN, unique_id="123", data={CONF_HOST: HOST})
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


@pytest.mark.parametrize(
    ("screen_id", "reason", "saved"),
    [("123", "reconfigure_successful", "10.0.0.9"), ("456", "wrong_device", HOST)],
)
async def test_reconfigure(hass, aioclient_mock, screen_id, reason, saved):
    entry = await setup(hass, aioclient_mock)
    aioclient_mock.get(
        "http://10.0.0.9/GetDevInfoList.js", text=info("Closed", screen_id, "10.0.0.9")
    )
    flow = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {CONF_HOST: "10.0.0.9"}
    )
    await hass.async_block_till_done()
    assert result["reason"] == reason
    assert entry.data[CONF_HOST] == saved


@pytest.mark.parametrize("language", ["en", "en-GB", "de"])
@pytest.mark.parametrize("status", ["Opened", "Opening", "Closed", "Closing"])
async def test_displayed_state_matches_screen(hass, aioclient_mock, status, language):
    """The label shown to the user uses the screen's own sense of open."""
    await setup(hass, aioclient_mock, status)
    labels = await async_get_translations(hass, language, "entity", {DOMAIN})
    state = hass.states.get(COVER).state
    label = labels[f"component.{DOMAIN}.entity.cover.screen.state.{state}"]
    assert label == {"Opened": "Open"}.get(status, status)
