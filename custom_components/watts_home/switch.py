"""Manual melt on snowmelt controls."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import WattsHomeConfigEntry
from .entity import WattsHomeEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: WattsHomeConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def _add_new() -> None:
        # Checked on every poll, so a device that was offline at startup gets its entity when it returns.
        new = [
            device_id
            for device_id, device in coordinator.data.devices.items()
            if device_id not in known and device.is_snowmelt and device.setting_active("MeltMan")
        ]
        if new:
            known.update(new)
            async_add_entities(WattsManualMeltSwitch(coordinator, device_id) for device_id in new)

    _add_new()
    entry.async_on_unload(coordinator.async_add_listener(_add_new))


class WattsManualMeltSwitch(WattsHomeEntity, SwitchEntity):
    """On starts a manual melt. The control ends it by itself after its own Manual Melt Time.

    This follows the manual setting only. Use the State sensor to see automatic melting.
    """

    _attr_name = "Manual melt"
    _attr_icon = "mdi:snowflake-melt"

    def __init__(self, coordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id)
        self._attr_unique_id = f"{device_id}_manual_melt"

    @property
    def is_on(self) -> bool | None:
        return self.device.manual_melt

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._run(self.coordinator.client.set_manual_melt(self._device_id, True))

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._run(self.coordinator.client.set_manual_melt(self._device_id, False))
