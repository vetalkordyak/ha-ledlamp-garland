"""Base entity for LEDDMX."""
from __future__ import annotations

from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN
from .controller import Controller


class LedDmxEntity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_assumed_state = True

    def __init__(self, controller: Controller, key: str) -> None:
        self.controller = controller
        self._attr_unique_id = f"{controller.address}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, controller.address)},
            connections={(CONNECTION_BLUETOOTH, controller.address)},
            name=controller.name,
            manufacturer="LEDDMX",
            model=controller.name.rsplit("-", 1)[0] if "-" in controller.name else "LEDDMX",
        )

    @property
    def available(self) -> bool:
        return self.controller.device.present

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.controller.add_listener(self.async_write_ha_state))
