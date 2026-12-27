"""Added melt time on snowmelt controls."""

from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import EntityCategory, UnitOfTime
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
            if device_id not in known and device.is_snowmelt and device.setting_active("MeltAddTime")
        ]
        if new:
            known.update(new)
            async_add_entities(WattsAddedMeltTime(coordinator, device_id) for device_id in new)

    _add_new()
    entry.async_on_unload(coordinator.async_add_listener(_add_new))


class WattsAddedMeltTime(WattsHomeEntity, NumberEntity):
    """How long to keep melting after the snow/ice sensor reads dry."""

    _attr_name = "Added melt time"
    _attr_device_class = NumberDeviceClass.DURATION
    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_native_step = 30

    def __init__(self, coordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id)
        self._attr_unique_id = f"{device_id}_added_melt_time"

    @property
    def native_min_value(self) -> float:
        low = self.device.added_melt_time_range[0]
        return low if low is not None else 0

    @property
    def native_max_value(self) -> float:
        high = self.device.added_melt_time_range[1]
        return high if high is not None else 360

    @property
    def native_value(self) -> float | None:
        return self.device.added_melt_time

    async def async_set_native_value(self, value: float) -> None:
        await self._run(self.coordinator.client.set_added_melt_time(self._device_id, int(value)))
