"""Diagnostics download: settings and the garland state as Home Assistant assumes it."""
from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.core import HomeAssistant

from . import LedDmxConfigEntry


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: LedDmxConfigEntry) -> dict[str, Any]:
    c = entry.runtime_data
    return {
        "name": c.name,
        "options": dict(entry.options),
        "state": asdict(c.state),
        "playlist": {"name": c.runner.name, "step": c.runner.current and c.runner.current.key},
        "present": c.device.present,
    }
