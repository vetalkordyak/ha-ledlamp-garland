"""Effect catalogue: item keys and the type / direction / colours cascade.

Item keys: `e001`..`e210` (built-in, translated), `auto` (translated) and
`★ <name>` for custom effects (user text). Names live in translations/*.json.
"""
from __future__ import annotations

from collections.abc import Iterable

from .const import ITEM_AUTO, ITEM_CUSTOM, ITEM_EFFECT, effect_key
from .effects import EFFECTS

BUILTIN_KEYS = [effect_key(e["id"]) for e in EFFECTS]


def custom_key(name: str) -> str:
    return f"{ITEM_CUSTOM}{name}"


def all_keys(custom_names: Iterable[str]) -> list[str]:
    return [custom_key(n) for n in custom_names] + [ITEM_AUTO] + BUILTIN_KEYS


def effect_id(key: str) -> int | None:
    if key.startswith(ITEM_EFFECT) and key[len(ITEM_EFFECT):].isdigit():
        n = int(key[len(ITEM_EFFECT):])
        if 1 <= n <= len(EFFECTS):
            return n
    return None


def by_id(eid: int) -> dict:
    return EFFECTS[eid - 1]


def _unique(values: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(values))


def types() -> list[str]:
    return _unique(e["type"] for e in EFFECTS)


def directions(etype: str) -> list[str]:
    return _unique(e["direction"] for e in EFFECTS if e["type"] == etype)


def colours(etype: str, direction: str) -> list[str]:
    return _unique(
        e["colors"] for e in EFFECTS if e["type"] == etype and e["direction"] == direction
    )


def find(etype: str, direction: str | None = None, colors: str | None = None) -> dict:
    """Best match for a (partial) choice; keeps as much of the choice as possible."""
    candidates = [e for e in EFFECTS if e["type"] == etype] or list(EFFECTS)
    for want_dir, want_col in ((direction, colors), (direction, None), (None, colors), (None, None)):
        for e in candidates:
            if (want_dir is None or e["direction"] == want_dir) and (
                want_col is None or e["colors"] == want_col
            ):
                return e
    return candidates[0]
