"""AUTO mode and next-in-playlist buttons."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import LedDmxConfigEntry
from .const import ITEM_AUTO
from .entity import LedDmxEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: LedDmxConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    c = entry.runtime_data
    async_add_entities([AutoButton(c), NextButton(c)])


class AutoButton(LedDmxEntity, ButtonEntity):
    _attr_translation_key = "auto"
    _attr_icon = "mdi:autorenew"

    def __init__(self, controller) -> None:
        super().__init__(controller, "auto")

    async def async_press(self) -> None:
        await self.controller.select_effect(ITEM_AUTO)


class NextButton(LedDmxEntity, ButtonEntity):
    _attr_translation_key = "next_effect"
    _attr_icon = "mdi:skip-next"

    def __init__(self, controller) -> None:
        super().__init__(controller, "next_effect")

    async def async_press(self) -> None:
        self.controller.next_in_playlist()
