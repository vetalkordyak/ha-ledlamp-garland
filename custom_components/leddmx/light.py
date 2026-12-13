"""Garland light: power, brightness, solid colour and effects."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_EFFECT,
    ATTR_RGB_COLOR,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import LedDmxConfigEntry
from .const import ITEM_CUSTOM
from .entity import LedDmxEntity

PARALLEL_UPDATES = 1

ATTR_PLAYLIST = "playlist"
ATTR_SLOTS_USED = "custom_slots_used"


async def async_setup_entry(
    hass: HomeAssistant, entry: LedDmxConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([GarlandLight(entry.runtime_data)])


class GarlandLight(LedDmxEntity, LightEntity, RestoreEntity):
    _attr_name = None
    _attr_translation_key = "garland"
    _attr_color_mode = ColorMode.RGB
    _attr_supported_color_modes = {ColorMode.RGB}
    _attr_supported_features = LightEntityFeature.EFFECT

    def __init__(self, controller) -> None:
        # unique id kept compatible with the earlier XTimt/LEDDMX integration
        super().__init__(controller, "main_light")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last is None:
            return
        st = self.controller.state
        st.is_on = last.state == STATE_ON
        attrs = last.attributes
        if attrs.get(ATTR_BRIGHTNESS):
            st.brightness = int(attrs[ATTR_BRIGHTNESS])
        if attrs.get(ATTR_RGB_COLOR):
            st.rgb = tuple(attrs[ATTR_RGB_COLOR])
        if (eff := attrs.get(ATTR_EFFECT)) in self.controller.keys:
            st.effect_key = eff
        if attrs.get(ATTR_SLOTS_USED):
            st.slots_used = int(attrs[ATTR_SLOTS_USED])
        playlist = attrs.get(ATTR_PLAYLIST)
        if st.is_on and playlist in self.controller.playlists:
            try:
                self.controller.start_playlist(playlist)
            except Exception:  # noqa: BLE001 - a broken saved playlist must not block setup
                pass

    @property
    def is_on(self) -> bool:
        return self.controller.state.is_on

    @property
    def brightness(self) -> int:
        return self.controller.state.brightness

    @property
    def rgb_color(self) -> tuple[int, int, int]:
        return self.controller.state.rgb

    @property
    def effect_list(self) -> list[str]:
        return self.controller.keys

    @property
    def effect(self) -> str | None:
        return self.controller.state.effect_key

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            ATTR_PLAYLIST: self.controller.runner.name,
            ATTR_SLOTS_USED: self.controller.state.slots_used,
        }

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.controller.turn_on(
            brightness=kwargs.get(ATTR_BRIGHTNESS),
            rgb=kwargs.get(ATTR_RGB_COLOR),
            effect=kwargs.get(ATTR_EFFECT),
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.controller.turn_off()

    # --- entity services (registered in __init__.async_setup) ---------------------
    async def async_set_custom_effect(self, colors: Any, mode: int = 0, forward: bool = True) -> None:
        await self.controller.set_custom_colors(colors, int(mode), forward)

    async def async_start_playlist(
        self, playlist: str | None = None, effects: list | None = None,
        seconds: int | None = None, shuffle: bool | None = None,
    ) -> None:
        self.controller.start_playlist(playlist, effects, seconds, shuffle)

    async def async_stop_playlist(self) -> None:
        self.controller.stop_playlist()
