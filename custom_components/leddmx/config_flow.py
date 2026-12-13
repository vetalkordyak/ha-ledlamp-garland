"""Config and options flows for LEDDMX garlands."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_discovered_service_info,
)
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_ADDRESS, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from . import catalog, default_options
from .const import (
    CONF_CUSTOM_EFFECTS,
    CONF_FAVORITES,
    CONF_IDLE_TIMEOUT,
    CONF_PLAYLISTS,
    DEFAULT_IDLE_TIMEOUT,
    DOMAIN,
    ITEM_CUSTOM,
)
from .protocol import CUSTOM_MODES, MAX_SLOTS, parse_colors

NAME_PREFIX = "LEDDMX-00"
NEW = "add_new"
MODE_OPTIONS = [f"mode_{i}" for i in range(CUSTOM_MODES)]


def _is_leddmx(info: BluetoothServiceInfoBleak) -> bool:
    return (info.name or "").upper().startswith(NAME_PREFIX)


class LedDmxConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 3
    MINOR_VERSION = 1

    def __init__(self) -> None:
        self._discovery: BluetoothServiceInfoBleak | None = None
        self._found: dict[str, str] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return LedDmxOptionsFlow()

    async def async_step_bluetooth(self, info: BluetoothServiceInfoBleak) -> ConfigFlowResult:
        await self.async_set_unique_id(info.address)
        self._abort_if_unique_id_configured()
        if not _is_leddmx(info):
            return self.async_abort(reason="no_devices_found")
        self._discovery = info
        self.context["title_placeholders"] = {"name": info.name}
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        assert self._discovery is not None
        if user_input is not None:
            return self._create(self._discovery.address, self._discovery.name)
        self._set_confirm_only()
        return self.async_show_form(
            step_id="confirm", description_placeholders={"name": self._discovery.name}
        )

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            address = user_input[CONF_ADDRESS]
            await self.async_set_unique_id(address, raise_on_progress=False)
            self._abort_if_unique_id_configured()
            return self._create(address, self._found[address])

        configured = self._async_current_ids(include_ignore=False)
        self._found = {
            info.address: info.name
            for info in async_discovered_service_info(self.hass, connectable=True)
            if _is_leddmx(info) and info.address not in configured
        }
        if not self._found:
            return self.async_abort(reason="no_devices_found")
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({
                vol.Required(CONF_ADDRESS): vol.In(
                    {addr: f"{name} ({addr})" for addr, name in self._found.items()}
                )
            }),
        )

    def _create(self, address: str, name: str) -> ConfigFlowResult:
        return self.async_create_entry(
            title=name,
            data={CONF_ADDRESS: address, CONF_NAME: name},
            options=default_options(self.hass),
        )


class LedDmxOptionsFlow(OptionsFlow):
    """Menu: connection, favourites, custom effects, playlists, delete."""

    def __init__(self) -> None:
        self._opts: dict[str, Any] | None = None
        self._editing: str | None = None

    @property
    def opts(self) -> dict[str, Any]:
        if self._opts is None:
            base = default_options(self.hass)
            base.update(self.config_entry.options)
            self._opts = {
                **base,
                CONF_FAVORITES: list(base[CONF_FAVORITES]),
                CONF_CUSTOM_EFFECTS: dict(base[CONF_CUSTOM_EFFECTS]),
                CONF_PLAYLISTS: dict(base[CONF_PLAYLISTS]),
            }
        return self._opts

    def _save(self) -> ConfigFlowResult:
        return self.async_create_entry(data=self.opts)

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="init",
            menu_options=["settings", "favorites", "custom_pick", "playlist_pick", "delete"],
        )

    # --- connection -----------------------------------------------------------
    async def async_step_settings(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self.opts[CONF_IDLE_TIMEOUT] = int(user_input[CONF_IDLE_TIMEOUT])
            return self._save()
        return self.async_show_form(
            step_id="settings",
            data_schema=vol.Schema({
                vol.Required(
                    CONF_IDLE_TIMEOUT, default=self.opts.get(CONF_IDLE_TIMEOUT, DEFAULT_IDLE_TIMEOUT)
                ): NumberSelector(NumberSelectorConfig(min=0, max=3600, step=5, mode=NumberSelectorMode.BOX, unit_of_measurement="s")),
            }),
        )

    # --- favourites -----------------------------------------------------------
    async def async_step_favorites(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self.opts[CONF_FAVORITES] = list(user_input.get(CONF_FAVORITES, []))
            return self._save()
        return self.async_show_form(
            step_id="favorites",
            data_schema=vol.Schema({
                vol.Optional(CONF_FAVORITES, default=self.opts[CONF_FAVORITES]): SelectSelector(
                    SelectSelectorConfig(
                        options=catalog.BUILTIN_KEYS, multiple=True, translation_key="effect",
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
            }),
        )

    # --- custom effects -------------------------------------------------------
    def _pick_schema(self, names: list[str]) -> vol.Schema:
        return vol.Schema({
            vol.Required("name", default=NEW): SelectSelector(
                SelectSelectorConfig(
                    options=[NEW, *names], translation_key="new_item", mode=SelectSelectorMode.LIST
                )
            )
        })

    async def async_step_custom_pick(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._editing = None if user_input["name"] == NEW else user_input["name"]
            return await self.async_step_custom_edit()
        return self.async_show_form(
            step_id="custom_pick", data_schema=self._pick_schema(list(self.opts[CONF_CUSTOM_EFFECTS]))
        )

    async def async_step_custom_edit(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        placeholders = {"error": ""}
        current = self.opts[CONF_CUSTOM_EFFECTS].get(self._editing or "", {})
        if user_input is not None:
            name = user_input.get("name", "").strip()
            try:
                colors = parse_colors(user_input.get("colors", ""))
            except ValueError as err:
                errors["colors"] = "invalid_colors"
                placeholders["error"] = str(err)
            if not name:
                errors["name"] = "name_required"
            if not errors:
                effects = self.opts[CONF_CUSTOM_EFFECTS]
                if self._editing and self._editing != name:
                    effects.pop(self._editing, None)
                    self._rename_in_playlists(self._editing, name)
                effects[name] = {
                    "colors": [list(c) for c in colors],
                    "mode": int(user_input["mode"].removeprefix("mode_")),
                    "forward": bool(user_input.get("forward", True)),
                }
                return self._save()
        colors_text = ", ".join("#%02x%02x%02x" % tuple(c) for c in current.get("colors", []))
        return self.async_show_form(
            step_id="custom_edit",
            data_schema=vol.Schema({
                vol.Required("name", default=self._editing or ""): TextSelector(),
                vol.Required("colors", default=colors_text): TextSelector(),
                vol.Required("mode", default=f"mode_{current.get('mode', 0)}"): SelectSelector(
                    SelectSelectorConfig(options=MODE_OPTIONS, translation_key="custom_mode",
                                         mode=SelectSelectorMode.DROPDOWN)
                ),
                vol.Required("forward", default=current.get("forward", True)): BooleanSelector(),
            }),
            errors=errors,
            description_placeholders={**placeholders, "max": str(MAX_SLOTS)},
        )

    def _rename_in_playlists(self, old: str, new: str) -> None:
        old_key, new_key = f"{ITEM_CUSTOM}{old}", f"{ITEM_CUSTOM}{new}"
        for spec in self.opts[CONF_PLAYLISTS].values():
            spec["items"] = [new_key if i == old_key else i for i in spec.get("items", [])]

    # --- playlists ------------------------------------------------------------
    async def async_step_playlist_pick(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._editing = None if user_input["name"] == NEW else user_input["name"]
            return await self.async_step_playlist_edit()
        return self.async_show_form(
            step_id="playlist_pick", data_schema=self._pick_schema(list(self.opts[CONF_PLAYLISTS]))
        )

    async def async_step_playlist_edit(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        current = self.opts[CONF_PLAYLISTS].get(self._editing or "", {})
        if user_input is not None:
            name = user_input.get("name", "").strip()
            items = list(user_input.get("items", []))
            if not name:
                errors["name"] = "name_required"
            if not items:
                errors["items"] = "items_required"
            if not errors:
                playlists = self.opts[CONF_PLAYLISTS]
                if self._editing and self._editing != name:
                    playlists.pop(self._editing, None)
                playlists[name] = {
                    "items": items,
                    "seconds": int(user_input["seconds"]),
                    "shuffle": bool(user_input.get("shuffle", False)),
                }
                return self._save()
        options = [
            SelectOptionDict(value=k, label=k)
            for k in catalog.all_keys(self.opts[CONF_CUSTOM_EFFECTS])
        ]
        return self.async_show_form(
            step_id="playlist_edit",
            data_schema=vol.Schema({
                vol.Required("name", default=self._editing or ""): TextSelector(),
                vol.Required("items", default=current.get("items", [])): SelectSelector(
                    SelectSelectorConfig(options=options, multiple=True, translation_key="effect",
                                         mode=SelectSelectorMode.DROPDOWN)
                ),
                vol.Required("seconds", default=current.get("seconds", 60)): NumberSelector(
                    NumberSelectorConfig(min=5, max=3600, step=5, mode=NumberSelectorMode.BOX,
                                         unit_of_measurement="s")
                ),
                vol.Required("shuffle", default=current.get("shuffle", False)): BooleanSelector(),
            }),
            errors=errors,
        )

    # --- delete ---------------------------------------------------------------
    async def async_step_delete(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            for value in user_input.get("items", []):
                kind, _, name = value.partition(":")
                if kind == "c":
                    self.opts[CONF_CUSTOM_EFFECTS].pop(name, None)
                    key = f"{ITEM_CUSTOM}{name}"
                    for spec in self.opts[CONF_PLAYLISTS].values():
                        spec["items"] = [i for i in spec.get("items", []) if i != key]
                elif kind == "p":
                    self.opts[CONF_PLAYLISTS].pop(name, None)
            return self._save()
        options = [SelectOptionDict(value=f"c:{n}", label=f"{ITEM_CUSTOM}{n}") for n in self.opts[CONF_CUSTOM_EFFECTS]]
        options += [SelectOptionDict(value=f"p:{n}", label=f"▶ {n}") for n in self.opts[CONF_PLAYLISTS]]
        return self.async_show_form(
            step_id="delete",
            data_schema=vol.Schema({
                vol.Optional("items", default=[]): SelectSelector(
                    SelectSelectorConfig(options=options, multiple=True, mode=SelectSelectorMode.LIST)
                ),
            }),
        )
