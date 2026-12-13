"""BLE link to one LEDDMX controller through HA's bluetooth stack (proxies included)."""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Sequence

from bleak.backends.device import BLEDevice
from bleak.exc import BleakError
from bleak_retry_connector import (
    BleakClientWithServiceCache,
    establish_connection,
)

from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later

from .const import DOMAIN
from .protocol import CHAR_UUID

_LOGGER = logging.getLogger(__name__)

FRAME_GAP = 0.03  # extra pause after each frame's read-back


class LedDmxDevice:
    """Serialises writes; connects on demand and drops the link when idle.

    The controller accepts a single BLE connection, so staying connected would
    lock the phone app out. Each frame is written without response and then
    the characteristic is read back: the read paces delivery, which multi-frame
    sequences (custom colour slots) need through ESPHome proxies.
    """

    def __init__(self, hass: HomeAssistant, address: str, name: str, idle_timeout: int) -> None:
        self.hass = hass
        self.address = address
        self.name = name
        self.idle_timeout = idle_timeout
        self._client: BleakClientWithServiceCache | None = None
        self._lock = asyncio.Lock()
        self._cancel_idle: Callable[[], None] | None = None

    def _ble_device(self) -> BLEDevice:
        dev = bluetooth.async_ble_device_from_address(self.hass, self.address, connectable=True)
        if dev is None:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="not_reachable",
                translation_placeholders={"name": self.name},
            )
        return dev

    @property
    def present(self) -> bool:
        return bluetooth.async_address_present(self.hass, self.address, connectable=True)

    async def _connect(self) -> BleakClientWithServiceCache:
        if self._client is not None and self._client.is_connected:
            return self._client
        self._client = await establish_connection(
            BleakClientWithServiceCache,
            self._ble_device(),
            self.name,
            disconnected_callback=self._on_disconnect,
            max_attempts=3,
            ble_device_callback=self._ble_device,
        )
        _LOGGER.debug("%s: connected", self.name)
        return self._client

    @callback
    def _on_disconnect(self, _client) -> None:
        _LOGGER.debug("%s: disconnected", self.name)
        self._client = None

    async def send(self, frames: Sequence[bytes]) -> None:
        if not frames:
            return
        async with self._lock:
            for attempt in (1, 2):
                try:
                    client = await self._connect()
                    for frame in frames:
                        await client.write_gatt_char(CHAR_UUID, frame, response=False)
                        try:
                            await client.read_gatt_char(CHAR_UUID)
                        except BleakError:
                            await asyncio.sleep(0.15)
                        await asyncio.sleep(FRAME_GAP)
                    break
                except (BleakError, TimeoutError, asyncio.TimeoutError) as err:
                    await self._drop()
                    if attempt == 2:
                        raise HomeAssistantError(
                            translation_domain=DOMAIN,
                            translation_key="send_failed",
                            translation_placeholders={"name": self.name, "error": str(err)},
                        ) from err
                    _LOGGER.debug("%s: retry after %s", self.name, err)
            self._schedule_idle()

    def _schedule_idle(self) -> None:
        if self._cancel_idle:
            self._cancel_idle()
            self._cancel_idle = None
        if self.idle_timeout > 0:
            self._cancel_idle = async_call_later(self.hass, self.idle_timeout, self._idle)

    async def _idle(self, _now) -> None:
        self._cancel_idle = None
        async with self._lock:
            await self._drop()

    async def _drop(self) -> None:
        client, self._client = self._client, None
        if client is not None:
            try:
                await client.disconnect()
            except BleakError:
                pass

    async def close(self) -> None:
        if self._cancel_idle:
            self._cancel_idle()
            self._cancel_idle = None
        await self._drop()
