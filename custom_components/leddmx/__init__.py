"""LEDDMX Bluetooth pixel garlands (LED LAMP app) for Home Assistant."""
from __future__ import annotations

import logging

import voluptuous as vol

from homeassistant.components.light import DOMAIN as LIGHT_DOMAIN
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, CONF_NAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv, entity_registry as er, service
from homeassistant.helpers.typing import ConfigType

from .const import (
    CONF_CUSTOM_EFFECTS,
    CONF_FAVORITES,
    CONF_IDLE_TIMEOUT,
    CONF_PLAYLISTS,
    DEFAULT_FAVORITES,
    DEFAULT_IDLE_TIMEOUT,
    DOMAIN,
    SERVICE_SET_CUSTOM,
    SERVICE_START_PLAYLIST,
    SERVICE_STOP_PLAYLIST,
    default_custom_effects,
    default_playlists,
    language,
)
from .controller import Controller
from .protocol import CUSTOM_MODES

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.BUTTON, Platform.LIGHT, Platform.NUMBER, Platform.SELECT]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type LedDmxConfigEntry = ConfigEntry[Controller]


def default_options(hass: HomeAssistant) -> dict:
    lang = language(hass.config.language)
    return {
        CONF_IDLE_TIMEOUT: DEFAULT_IDLE_TIMEOUT,
        CONF_FAVORITES: list(DEFAULT_FAVORITES),
        CONF_CUSTOM_EFFECTS: default_custom_effects(lang),
        CONF_PLAYLISTS: default_playlists(lang),
    }


def _custom_mode(value) -> int:
    """Accept 3, "3" or "mode_3"."""
    mode = int(str(value).removeprefix("mode_"))
    if not 0 <= mode < CUSTOM_MODES:
        raise vol.Invalid(f"mode must be 0..{CUSTOM_MODES - 1}")
    return mode


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    service.async_register_platform_entity_service(
        hass, DOMAIN, SERVICE_SET_CUSTOM,
        entity_domain=LIGHT_DOMAIN,
        schema={
            vol.Required("colors"): vol.Any(cv.string, [vol.Any(cv.string, [vol.Coerce(int)])]),
            vol.Optional("mode", default=0): _custom_mode,
            vol.Optional("forward", default=True): cv.boolean,
        },
        func="async_set_custom_effect",
    )
    service.async_register_platform_entity_service(
        hass, DOMAIN, SERVICE_START_PLAYLIST,
        entity_domain=LIGHT_DOMAIN,
        schema={
            vol.Optional("playlist"): cv.string,
            vol.Optional("effects"): vol.All(cv.ensure_list, [vol.Any(cv.string, vol.Coerce(int), dict)]),
            vol.Optional("seconds"): vol.All(vol.Coerce(int), vol.Range(5, 86400)),
            vol.Optional("shuffle"): cv.boolean,
        },
        func="async_start_playlist",
    )
    service.async_register_platform_entity_service(
        hass, DOMAIN, SERVICE_STOP_PLAYLIST,
        entity_domain=LIGHT_DOMAIN,
        schema=None,
        func="async_stop_playlist",
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: LedDmxConfigEntry) -> bool:
    controller = Controller(hass, entry.data[CONF_ADDRESS], entry.data[CONF_NAME], dict(entry.options))
    await controller.async_load_labels()
    entry.runtime_data = controller
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def _async_options_updated(hass: HomeAssistant, entry: LedDmxConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: LedDmxConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        await entry.runtime_data.close()
    return ok


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Take over entries of the earlier XTimt/LEDDMX integration (versions 1-2)."""
    if entry.version > 3:
        return False
    if entry.version < 3:
        address = entry.data[CONF_ADDRESS]
        name = entry.data.get(CONF_NAME) or entry.title
        registry = er.async_get(hass)
        if old := registry.async_get_entity_id(LIGHT_DOMAIN, DOMAIN, f"{address}_mic_light"):
            registry.async_remove(old)
        hass.config_entries.async_update_entry(
            entry,
            data={CONF_ADDRESS: address, CONF_NAME: name},
            options=default_options(hass),
            version=3,
            minor_version=1,
        )
        _LOGGER.info("Migrated %s from the earlier LEDDMX integration", name)
    return True
