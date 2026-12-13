"""Frame builders for LEDDMX-00 BLE controllers (LED LAMP app).

Every frame is 9 bytes, written without response to characteristic FFE1.
Verified on a LEDDMX-00 garland; see README for what was confirmed how.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence

SERVICE_UUID = "0000ffe0-0000-1000-8000-00805f9b34fb"
CHAR_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"

MAX_SLOTS = 25          # colour slots of a custom effect
EFFECT_AUTO = 0xFF      # built-in "cycle through all effects"
MIN_EFFECT, MAX_EFFECT = 1, 210

CUSTOM_MODES = 8  # `7B FF 13 M`, M = 0..7; names in translations (mode_0..mode_7)


def _clamp(v: int, lo: int, hi: int) -> int:
    return max(lo, min(hi, int(v)))


def _frame(*body: int) -> bytes:
    if len(body) != 7:
        raise ValueError("frame body must be 7 bytes")
    return bytes([0x7B, *(b & 0xFF for b in body), 0xBF])


def power(on: bool) -> bytes:
    return _frame(0xFF, 0x04, 0x03 if on else 0x02, 0xFF, 0xFF, 0xFF, 0xFF)


def color(r: int, g: int, b: int) -> bytes:
    return _frame(0xFF, 0x07, r, g, b, 0x00, 0xFF)


def brightness(percent: int) -> bytes:
    pct = _clamp(percent, 0, 100)
    return _frame(0xFF, 0x01, pct * 32 // 100, pct, 0x00, 0xFF, 0xFF)


def effect(effect_id: int) -> bytes:
    if effect_id != EFFECT_AUTO:
        effect_id = _clamp(effect_id, MIN_EFFECT, MAX_EFFECT)
    return _frame(0xFF, 0x03, effect_id, 0xFF, 0xFF, 0xFF, 0xFF)


def speed(value: int) -> bytes:
    return _frame(0xFF, 0x02, _clamp(value, 1, 100), 0xFF, 0x00, 0xFF, 0xFF)


def direction(forward: bool) -> bytes:
    return _frame(0xFF, 0x0D, 0x00 if forward else 0x01, 0xFF, 0xFF, 0xFF, 0xFF)


def slot_color(slot: int, r: int, g: int, b: int) -> bytes:
    return _frame(0xFF, 0x07, r, g, b, 0x01, _clamp(slot, 1, MAX_SLOTS))


def slot_clear(slot: int) -> bytes:
    return _frame(0xFF, 0x07, 0, 0, 0, 0x02, _clamp(slot, 1, MAX_SLOTS))


def custom_mode(mode: int) -> bytes:
    return _frame(0xFF, 0x13, _clamp(mode, 0, 7), 0xFF, 0xFF, 0xFF, 0xFF)


def mic_mode(mode: int) -> bytes:
    """Sound reaction from the controller's own microphone; 0 = off."""
    return _frame(0xFF, 0x0B, _clamp(mode, 0, 255), 0x00, 0xFF, 0xFF, 0xFF)


def custom_effect(
    colors: Sequence[Sequence[int]],
    mode: int,
    forward: bool = True,
    clear_up_to: int = MAX_SLOTS,
) -> list[bytes]:
    """Frames that load `colors` into slots 1..n, clear the rest, set the mode."""
    if not 1 <= len(colors) <= MAX_SLOTS:
        raise ValueError(f"1..{MAX_SLOTS} colours required")
    frames = [slot_color(i, *c) for i, c in enumerate(colors, start=1)]
    frames += [slot_clear(i) for i in range(len(colors) + 1, max(clear_up_to, len(colors)) + 1)]
    frames.append(custom_mode(mode))
    frames.append(direction(forward))
    return frames


# --- colour parsing for user input ------------------------------------------------

NAMED_COLORS = {
    "червоний": (255, 0, 0), "red": (255, 0, 0),
    "зелений": (0, 255, 0), "green": (0, 255, 0),
    "синій": (0, 0, 255), "blue": (0, 0, 255),
    "жовтий": (255, 200, 0), "yellow": (255, 200, 0),
    "блакитний": (0, 255, 255), "cyan": (0, 255, 255),
    "фіолетовий": (160, 0, 255), "violet": (160, 0, 255), "purple": (160, 0, 255),
    "рожевий": (255, 40, 120), "pink": (255, 40, 120),
    "помаранчевий": (255, 80, 0), "оранжевий": (255, 80, 0), "orange": (255, 80, 0),
    "білий": (255, 255, 255), "white": (255, 255, 255),
    "теплий білий": (255, 160, 60), "warm white": (255, 160, 60),
    "малиновий": (255, 0, 255), "magenta": (255, 0, 255),
    "золотий": (255, 140, 0), "gold": (255, 140, 0),
}


def parse_colors(text: str | Iterable) -> list[tuple[int, int, int]]:
    """Parse "червоний, білий, #ff8800, 10 20 30" or a list of names/[r,g,b]."""
    items: list = (
        [p for p in (s.strip() for s in text.replace(";", ",").split(",")) if p]
        if isinstance(text, str) else list(text)
    )
    out: list[tuple[int, int, int]] = []
    for item in items:
        if isinstance(item, (list, tuple)) and len(item) == 3:
            out.append(tuple(_clamp(v, 0, 255) for v in item))  # type: ignore[arg-type]
            continue
        s = str(item).strip().lower()
        if s in NAMED_COLORS:
            out.append(NAMED_COLORS[s])
        elif s.startswith("#") and len(s) == 7:
            out.append((int(s[1:3], 16), int(s[3:5], 16), int(s[5:7], 16)))
        else:
            parts = s.replace("(", " ").replace(")", " ").split()
            if len(parts) == 3 and all(p.isdigit() for p in parts):
                out.append(tuple(_clamp(int(p), 0, 255) for p in parts))  # type: ignore[arg-type]
            else:
                raise ValueError(f"unknown colour: {item}")
    if not 1 <= len(out) <= MAX_SLOTS:
        raise ValueError(f"1..{MAX_SLOTS} colours required")
    return out
