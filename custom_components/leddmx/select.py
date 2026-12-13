"""Effect pickers: full list, favourites, type/direction/colours cascade, playlists, modes."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import LedDmxConfigEntry, catalog
from .const import MIC_CYCLE, MIC_MODES, MIC_OFF
from .controller import Controller
from .entity import LedDmxEntity
from .protocol import CUSTOM_MODES

PARALLEL_UPDATES = 1

PLAYLIST_OFF = "off"
MIC_OPTIONS = ["off", "cycle"] + [f"mode_{i}" for i in range(1, MIC_MODES + 1)]


async def async_setup_entry(
    hass: HomeAssistant, entry: LedDmxConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    c = entry.runtime_data
    async_add_entities([
        EffectSelect(c),
        FavoriteSelect(c),
        CascadeSelect(c, "type"),
        CascadeSelect(c, "direction"),
        CascadeSelect(c, "colors"),
        PlaylistSelect(c),
        CustomModeSelect(c),
        MicrophoneSelect(c),
    ])


class EffectSelect(LedDmxEntity, SelectEntity):
    _attr_translation_key = "effect"
    _attr_icon = "mdi:creation"

    def __init__(self, controller: Controller) -> None:
        super().__init__(controller, "effect")
        self._attr_options = controller.keys

    @property
    def current_option(self) -> str | None:
        return self.controller.state.effect_key

    async def async_select_option(self, option: str) -> None:
        await self.controller.select_effect(option)


class FavoriteSelect(LedDmxEntity, SelectEntity):
    _attr_translation_key = "favorite"
    _attr_icon = "mdi:star"

    def __init__(self, controller: Controller) -> None:
        super().__init__(controller, "favorite")
        self._attr_options = controller.favorite_keys()

    @property
    def current_option(self) -> str | None:
        key = self.controller.state.effect_key
        return key if key in self._attr_options else None

    async def async_select_option(self, option: str) -> None:
        await self.controller.select_effect(option)


class CascadeSelect(LedDmxEntity, SelectEntity):
    """Three linked pickers: type -> direction -> colours of a built-in effect."""

    _ICONS = {"type": "mdi:shape", "direction": "mdi:arrow-left-right", "colors": "mdi:palette"}
    _TKEYS = {"type": "effect_type", "direction": "effect_direction", "colors": "effect_colors"}

    def __init__(self, controller: Controller, part: str) -> None:
        super().__init__(controller, f"effect_{part}")
        self.part = part
        self._attr_translation_key = self._TKEYS[part]
        self._attr_icon = self._ICONS[part]

    def _cascade(self) -> dict[str, str]:
        cur = self.controller.state.cascade
        if cur:
            return cur
        first = catalog.find(catalog.types()[0])
        return {"type": first["type"], "direction": first["direction"], "colors": first["colors"]}

    @property
    def options(self) -> list[str]:
        cur = self._cascade()
        if self.part == "type":
            return catalog.types()
        if self.part == "direction":
            return catalog.directions(cur["type"])
        return catalog.colours(cur["type"], cur["direction"])

    @property
    def current_option(self) -> str | None:
        if catalog.effect_id(self.controller.state.effect_key or "") is None:
            return None
        return self.controller.state.cascade.get(self.part)

    async def async_select_option(self, option: str) -> None:
        await self.controller.select_cascade(self.part, option)


class PlaylistSelect(LedDmxEntity, SelectEntity):
    _attr_translation_key = "playlist"
    _attr_icon = "mdi:playlist-play"

    def __init__(self, controller: Controller) -> None:
        super().__init__(controller, "playlist")
        self._attr_options = [PLAYLIST_OFF] + list(controller.playlists)

    @property
    def current_option(self) -> str:
        return self.controller.runner.name or PLAYLIST_OFF

    async def async_select_option(self, option: str) -> None:
        if option == PLAYLIST_OFF:
            self.controller.stop_playlist()
        else:
            self.controller.start_playlist(option)


class CustomModeSelect(LedDmxEntity, SelectEntity):
    _attr_translation_key = "custom_mode"
    _attr_icon = "mdi:palette-swatch-variant"
    _attr_options = [f"mode_{i}" for i in range(CUSTOM_MODES)]

    def __init__(self, controller: Controller) -> None:
        super().__init__(controller, "custom_mode")

    @property
    def current_option(self) -> str | None:
        mode = self.controller.state.custom_mode
        return None if mode is None else f"mode_{mode}"

    async def async_select_option(self, option: str) -> None:
        await self.controller.set_custom_mode(int(option.removeprefix("mode_")))


class MicrophoneSelect(LedDmxEntity, SelectEntity):
    _attr_translation_key = "microphone"
    _attr_icon = "mdi:microphone"
    _attr_options = MIC_OPTIONS

    def __init__(self, controller: Controller) -> None:
        super().__init__(controller, "microphone")

    @property
    def current_option(self) -> str:
        mic = self.controller.state.mic
        if mic == MIC_OFF:
            return "off"
        return "cycle" if mic == MIC_CYCLE else f"mode_{mic}"

    async def async_select_option(self, option: str) -> None:
        if option == "off":
            await self.controller.set_mic(MIC_OFF)
        elif option == "cycle":
            await self.controller.set_mic(MIC_CYCLE)
        else:
            await self.controller.set_mic(int(option.removeprefix("mode_")))
