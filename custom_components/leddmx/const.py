"""Constants for the LEDDMX integration."""
from __future__ import annotations

DOMAIN = "leddmx"

CONF_IDLE_TIMEOUT = "idle_timeout"
CONF_FAVORITES = "favorites"
CONF_CUSTOM_EFFECTS = "custom_effects"
CONF_PLAYLISTS = "playlists"

DEFAULT_IDLE_TIMEOUT = 60  # seconds; 0 = keep connected

# Item keys used in favourites / playlists
ITEM_EFFECT = "e"    # e041 (translated in translations/*.json)
ITEM_CUSTOM = "★ "   # "★ <custom effect name>" (user text, shown as is)
ITEM_AUTO = "auto"


def effect_key(effect_id: int) -> str:
    return f"{ITEM_EFFECT}{effect_id:03d}"


MIC_OFF = 0
MIC_CYCLE = 255
MIC_MODES = 20  # app offers 1..255; the first 20 are exposed

DEFAULT_FAVORITES = [
    effect_key(i) for i in (1, 3, 23, 39, 57, 63, 69, 75, 81, 122, 147, 161, 199, 205)
]
_CUSTOM = {
    # key: (uk name, en name, colours, mode)
    "rw": ("Червоно-білий", "Red and white", [[255, 0, 0], [255, 255, 255]], 1),
    "gold": ("Золотий перелив", "Golden blend", [[255, 140, 0], [255, 160, 60]], 0),
    "by": ("Синьо-жовтий", "Blue and yellow", [[0, 0, 255], [255, 200, 0]], 0),
    "winter": ("Зимовий", "Winter", [[255, 255, 255], [0, 255, 255], [0, 0, 255]], 6),
}
_PLAYLISTS = {
    # (uk name, en name, items, seconds)
    "ny": ("Новорічний", "New Year", [3, "rw", 39, 63, "winter", 122, 161, 205], 60),
    "calm": ("Спокійний", "Calm", [1, "gold", 81, "by"], 120),
}


def language(hass_language: str | None) -> str:
    """Ukrainian when Home Assistant is set to Ukrainian, English otherwise."""
    return "uk" if (hass_language or "").lower().startswith("uk") else "en"


def default_custom_effects(lang: str) -> dict:
    i = 0 if lang == "uk" else 1
    return {v[i]: {"colors": v[2], "mode": v[3], "forward": True} for v in _CUSTOM.values()}


def default_playlists(lang: str) -> dict:
    i = 0 if lang == "uk" else 1
    out = {}
    for v in _PLAYLISTS.values():
        items = [effect_key(it) if isinstance(it, int) else f"{ITEM_CUSTOM}{_CUSTOM[it][i]}" for it in v[2]]
        out[v[i]] = {"items": items, "seconds": v[3], "shuffle": False}
    return out


SERVICE_SET_CUSTOM = "set_custom_effect"
SERVICE_START_PLAYLIST = "start_playlist"
SERVICE_STOP_PLAYLIST = "stop_playlist"

