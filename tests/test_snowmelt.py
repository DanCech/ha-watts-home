"""Snowmelt controls, from a redacted 671 capture (it has no Schedule)."""

from __future__ import annotations

import copy

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from custom_components.watts_home.api import WattsDevice, WattsHomeConnectionError

from .conftest import load_fixture

SWITCH = "switch.balcony_manual_melt"
NUMBER = "number.balcony_added_melt_time"
WET = "binary_sensor.balcony_snow_sensor"


@pytest.fixture
def mock_api(mock_api):
    mock_api.devices = [load_fixture("snowmelt_671.json"), load_fixture("sunstat_core_plus.json")]
    return mock_api


async def _poll(hass, entry):
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


async def test_reads(hass: HomeAssistant, init_integration):
    for entity_id, value in {
        "sensor.balcony_slab_temperature": "44.0",
        "sensor.balcony_outdoor_temperature": "34.0",
        "sensor.balcony_state": "Off",
        WET: "off",
        SWITCH: "off",
        NUMBER: "120.0",
    }.items():
        assert hass.states.get(entity_id).state == value, entity_id
    assert hass.states.get(NUMBER).attributes["max"] == 360


async def test_thermostats_get_no_snowmelt_entities(hass: HomeAssistant, init_integration):
    for domain in ("switch", "number", "binary_sensor"):
        assert len(hass.states.async_entity_ids(domain)) == 1


async def test_wet_faulted_and_unknown_text(hass: HomeAssistant, init_integration, mock_api):
    water = mock_api.device("dev-snow-671")["data"]["Sensors"]["Water"]
    for val, status, expected in (("Wet", "Okay", "on"), ("Dry", "Open", "unknown"), ("Damp", "Okay", "unknown")):
        water.update(Val=val, Status=status)
        await _poll(hass, init_integration)
        assert hass.states.get(WET).state == expected


@pytest.mark.parametrize("change", [{"isConnected": False}, {"data": None}])
async def test_offline(hass: HomeAssistant, init_integration, mock_api, change):
    mock_api.device("dev-snow-671").update(change)
    await _poll(hass, init_integration)
    for entity_id in (SWITCH, NUMBER, WET, "sensor.balcony_state"):
        assert hass.states.get(entity_id).state == "unavailable"


async def test_commands(hass: HomeAssistant, init_integration, mock_api):
    async def reply(self, device_id, settings):
        raw = mock_api.device(device_id)
        for key, value in settings.items():
            raw["data"][key]["Val"] = value
        return WattsDevice(copy.deepcopy(raw))

    mock_api.patch_device_settings.side_effect = reply
    for domain, service, data, settings, state in (
        ("switch", "turn_on", {"entity_id": SWITCH}, {"MeltMan": "Melt"}, "on"),
        ("switch", "turn_off", {"entity_id": SWITCH}, {"MeltMan": "Stop"}, "off"),
        ("number", "set_value", {"entity_id": NUMBER, "value": 180}, {"MeltAddTime": 180}, "180.0"),
    ):
        await hass.services.async_call(domain, service, data, blocking=True)
        assert mock_api.patch_device_settings.call_args.args[1:] == ("dev-snow-671", settings)
        assert hass.states.get(data["entity_id"]).state == state


async def test_command_errors(hass: HomeAssistant, init_integration, mock_api):
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call("number", "set_value", {"entity_id": NUMBER, "value": 400}, blocking=True)
    mock_api.patch_device_settings.assert_not_called()
    mock_api.patch_device_settings.side_effect = WattsHomeConnectionError("down")
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call("switch", "turn_on", {"entity_id": SWITCH}, blocking=True)
    assert hass.states.get(SWITCH).state == "off"
