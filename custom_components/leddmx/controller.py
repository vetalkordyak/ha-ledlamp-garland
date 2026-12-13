"""Garland state, effect application and playlists shared by all entities."""
from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.translation import async_get_translations

from . import catalog, protocol
from .const import (
    CONF_CUSTOM_EFFECTS,
    CONF_FAVORITES,
    CONF_IDLE_TIMEOUT,
    CONF_PLAYLISTS,
    DEFAULT_IDLE_TIMEOUT,
    DOMAIN,
    ITEM_AUTO,
    ITEM_CUSTOM,
    MIC_OFF,
    effect_key,
)
from .device import LedDmxDevice
from .playlist import PlaylistRunner, build_steps

_LOGGER = logging.getLogger(__name__)

DEFAULT_SLOTS_TO_CLEAR = 7


def validation_error(key: str, **placeholders: Any) -> ServiceValidationError:
    return ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key=key,
        translation_placeholders={k: str(v) for k, v in placeholders.items()},
    )


@dataclass
class GarlandState:
    is_on: bool = True
    brightness: int = 255                 # HA scale 1..255
    rgb: tuple[int, int, int] = (255, 255, 255)
    effect_key: str | None = None         # e041 / ★ Name / auto; None = solid colour
    speed: int = 50
    custom_mode: int | None = None        # 0..7 while colour slots are shown
    mic: int = MIC_OFF
    slots_used: int = DEFAULT_SLOTS_TO_CLEAR
    cascade: dict[str, str] = field(default_factory=dict)  # type / direction / colors


class Controller:
    def __init__(self, hass: HomeAssistant, address: str, name: str, options: dict[str, Any]) -> None:
        self.hass = hass
        self.address = address
        self.name = name
        self.custom_effects: dict[str, dict] = dict(options.get(CONF_CUSTOM_EFFECTS, {}))
        self.playlists: dict[str, dict] = dict(options.get(CONF_PLAYLISTS, {}))
        self.keys = catalog.all_keys(self.custom_effects)
        known = set(self.keys)
        self.favorites: list[str] = [k for k in options.get(CONF_FAVORITES, []) if k in known]
        self.device = LedDmxDevice(
            hass, address, name, int(options.get(CONF_IDLE_TIMEOUT, DEFAULT_IDLE_TIMEOUT))
        )
        self.state = GarlandState()
        self.runner = PlaylistRunner(self._apply_item, self._notify)
        self._listeners: list[Callable[[], None]] = []
        self._label_to_key: dict[str, str] = {}

    async def async_load_labels(self) -> None:
        """Map translated effect names (any loaded language) back to keys for services."""
        prefix = f"component.{DOMAIN}.entity.select.effect.state."
        for lang in {self.hass.config.language, "en", "uk"}:
            strings = await async_get_translations(self.hass, lang, "entity", {DOMAIN})
            for k, v in strings.items():
                if k.startswith(prefix):
                    self._label_to_key[v.casefold()] = k[len(prefix):]

    # --- listeners ------------------------------------------------------------
    @callback
    def add_listener(self, cb: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb)

    @callback
    def _notify(self) -> None:
        for cb in list(self._listeners):
            cb()

    # --- keys -----------------------------------------------------------------
    def favorite_keys(self) -> list[str]:
        keys = [catalog.custom_key(n) for n in self.custom_effects] + [ITEM_AUTO]
        return keys + [k for k in self.favorites if k not in keys]

    def resolve(self, value: Any) -> str:
        """Accept a key, an effect number, a translated name or a custom effect name."""
        text = str(value).strip()
        if text in self.keys:
            return text
        if text.isdigit() and catalog.effect_id(effect_key(int(text))):
            return effect_key(int(text))
        if text in self.custom_effects:
            return catalog.custom_key(text)
        if text.upper() == "AUTO":
            return ITEM_AUTO
        if (key := self._label_to_key.get(text.casefold())) is not None:
            return key
        raise validation_error("unknown_effect", effect=text)

    # --- low level --------------------------------------------------------------
    def _power_frames(self) -> list[bytes]:
        return [] if self.state.is_on else [protocol.power(True)]

    def _mic_off_frames(self) -> list[bytes]:
        return [protocol.mic_mode(MIC_OFF)] if self.state.mic != MIC_OFF else []

    async def _apply_item(self, key: str) -> None:
        """Show one catalogue item (used by playlists and manual selection)."""
        frames = self._power_frames() + self._mic_off_frames()
        custom_mode: int | None = None
        if key == ITEM_AUTO:
            frames.append(protocol.effect(protocol.EFFECT_AUTO))
        elif (eid := catalog.effect_id(key)) is not None:
            frames.append(protocol.effect(eid))
            e = catalog.by_id(eid)
            self.state.cascade = {"type": e["type"], "direction": e["direction"], "colors": e["colors"]}
        elif key.startswith(ITEM_CUSTOM) and key[len(ITEM_CUSTOM):] in self.custom_effects:
            spec = self.custom_effects[key[len(ITEM_CUSTOM):]]
            colors = [tuple(c) for c in spec["colors"]]
            custom_mode = int(spec.get("mode", 0))
            frames += protocol.custom_effect(
                colors, custom_mode, bool(spec.get("forward", True)), self.state.slots_used
            )
            self.state.slots_used = len(colors)
        else:
            raise validation_error("unknown_effect", effect=key)
        await self.device.send(frames)
        self.state.is_on = True
        self.state.mic = MIC_OFF
        self.state.effect_key = key
        self.state.custom_mode = custom_mode
        self._notify()

    # --- public actions (each stops a running playlist) ---------------------------
    async def select_effect(self, value: Any) -> None:
        key = self.resolve(value)
        self.runner.stop()
        await self._apply_item(key)

    async def select_cascade(self, part: str, value: str) -> None:
        cur = dict(self.state.cascade) or {"type": catalog.types()[0]}
        cur[part] = value
        e = catalog.find(cur["type"], cur.get("direction"), cur.get("colors"))
        if part == "type":  # a new type: keep direction/colours only if they exist there
            e = catalog.find(value, cur.get("direction"), cur.get("colors"))
        await self.select_effect(effect_key(e["id"]))

    async def turn_on(
        self,
        brightness: int | None = None,
        rgb: tuple[int, int, int] | None = None,
        effect: str | None = None,
    ) -> None:
        if effect is not None:
            await self.select_effect(effect)
        frames = self._power_frames()
        if rgb is not None:
            self.runner.stop()
            frames += self._mic_off_frames()
            frames.append(protocol.color(*rgb))
        if brightness is not None:
            frames.append(protocol.brightness(max(1, round(brightness * 100 / 255))))
        if frames:
            await self.device.send(frames)
        self.state.is_on = True
        if rgb is not None:
            self.state.rgb = rgb
            self.state.effect_key = None
            self.state.custom_mode = None
            self.state.mic = MIC_OFF
        if brightness is not None:
            self.state.brightness = brightness
        self._notify()

    async def turn_off(self) -> None:
        self.runner.stop()
        await self.device.send(self._mic_off_frames() + [protocol.power(False)])
        self.state.is_on = False
        self.state.mic = MIC_OFF
        self._notify()

    async def set_speed(self, value: int) -> None:
        await self.device.send([protocol.speed(value)])
        self.state.speed = int(value)
        self._notify()

    async def set_custom_mode(self, mode: int) -> None:
        """Change how the colours currently in the slots are shown."""
        self.runner.stop()
        await self.device.send(
            self._power_frames() + self._mic_off_frames() + [protocol.custom_mode(mode)]
        )
        self.state.is_on = True
        self.state.mic = MIC_OFF
        self.state.custom_mode = mode
        if not (self.state.effect_key or "").startswith(ITEM_CUSTOM):
            self.state.effect_key = None
        self._notify()

    async def set_custom_colors(self, colors: Any, mode: int, forward: bool) -> None:
        try:
            parsed = protocol.parse_colors(colors)
        except ValueError as err:
            raise validation_error("invalid_colors", error=err) from err
        self.runner.stop()
        frames = self._power_frames() + self._mic_off_frames()
        frames += protocol.custom_effect(parsed, mode, forward, self.state.slots_used)
        await self.device.send(frames)
        self.state.slots_used = len(parsed)
        self.state.is_on = True
        self.state.effect_key = None
        self.state.custom_mode = mode
        self.state.mic = MIC_OFF
        self._notify()

    async def set_mic(self, mode: int) -> None:
        self.runner.stop()
        await self.device.send(self._power_frames() + [protocol.mic_mode(mode)])
        self.state.mic = mode
        self.state.is_on = True
        self._notify()

    # --- playlists ------------------------------------------------------------------
    def start_playlist(
        self,
        name: str | None = None,
        items: list | None = None,
        seconds: int | None = None,
        shuffle: bool | None = None,
    ) -> None:
        spec = self.playlists.get(name or "", {})
        if items is None and not spec:
            raise validation_error("unknown_playlist", name=name or "")
        raw = items if items is not None else spec.get("items", [])
        secs = int(seconds or spec.get("seconds", 60))
        resolved: list = []
        for item in raw:
            try:
                if isinstance(item, dict):
                    resolved.append({**item, "effect": self.resolve(item.get("effect") or item.get("key"))})
                else:
                    resolved.append(self.resolve(item))
            except ServiceValidationError:
                if items is not None:  # explicit list from a service call: report it
                    raise
                _LOGGER.warning("Playlist %s: skipping unknown effect %s", name, item)
        steps = build_steps(resolved, secs)
        if not steps:
            raise validation_error("empty_playlist", name=name or "")
        use_shuffle = bool(spec.get("shuffle", False)) if shuffle is None else bool(shuffle)
        self.runner.start(name or "—", steps, use_shuffle)

    def stop_playlist(self) -> None:
        self.runner.stop()

    def next_in_playlist(self) -> None:
        if not self.runner.running:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="playlist_not_running")
        self.runner.next()

    async def close(self) -> None:
        self.runner.stop(notify=False)
        await self.device.close()
