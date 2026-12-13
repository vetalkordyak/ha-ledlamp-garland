"""Effect speed."""
from __future__ import annotations

from homeassistant.components.number import NumberMode, RestoreNumber
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import LedDmxConfigEntry
from .entity import LedDmxEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: LedDmxConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([SpeedNumber(entry.runtime_data)])


class SpeedNumber(LedDmxEntity, RestoreNumber):
    _attr_translation_key = "speed"
    _attr_native_min_value = 1
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER
    _attr_icon = "mdi:speedometer"

    def __init__(self, controller) -> None:
        super().__init__(controller, "speed")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_number_data()) and last.native_value is not None:
            self.controller.state.speed = int(last.native_value)

    @property
    def native_value(self) -> float:
        return self.controller.state.speed

    async def async_set_native_value(self, value: float) -> None:
        await self.controller.set_speed(int(value))
