import json
import re
from pathlib import Path

from leddmx import catalog
from leddmx.const import default_custom_effects, default_playlists, language
from leddmx.effects import EFFECTS

TR = Path(__file__).resolve().parent.parent / "custom_components" / "leddmx" / "translations"


def test_effect_count_and_ids():
    assert [e["id"] for e in EFFECTS] == list(range(1, 211))
    assert catalog.BUILTIN_KEYS[0] == "e001" and catalog.BUILTIN_KEYS[-1] == "e210"
    assert catalog.effect_id("e041") == 41
    assert catalog.effect_id("e999") is None
    assert catalog.effect_id("★ x") is None


def test_cascade_covers_every_effect_once():
    seen = set()
    for t in catalog.types():
        for d in catalog.directions(t):
            for c in catalog.colours(t, d):
                e = catalog.find(t, d, c)
                assert (e["type"], e["direction"], e["colors"]) == (t, d, c)
                seen.add(e["id"])
    # a few app entries are duplicates (e.g. 76/77 "Hop RD/GN/BU"), the rest are reachable
    assert len(seen) >= 200


def test_find_keeps_choice_when_possible():
    e = catalog.find("run", "backward", "rd")
    assert (e["type"], e["direction"], e["colors"]) == ("run", "backward", "rd")
    e = catalog.find("hop", "backward", "rd")  # hop has no direction: falls back
    assert e["type"] == "hop"


def test_translations_complete_and_valid_keys():
    keys = set(catalog.BUILTIN_KEYS) | {"auto"}
    for lang in ("en", "uk"):
        data = json.loads((TR / f"{lang}.json").read_text(encoding="utf-8"))
        sel = data["entity"]["select"]
        assert set(sel["effect"]["state"]) == keys
        assert set(sel["effect_type"]["state"]) == set(catalog.types())
        for e in EFFECTS:
            assert e["direction"] in sel["effect_direction"]["state"]
            assert e["colors"] in sel["effect_colors"]["state"]
        assert set(data["selector"]["effect"]["options"]) == keys
        for section in sel.values():
            for k in section.get("state", {}):
                assert re.fullmatch(r"[a-z0-9_-]+", k), k


def test_en_and_uk_have_same_structure():
    def shape(d, prefix=""):
        out = set()
        for k, v in d.items():
            out.add(prefix + k)
            if isinstance(v, dict):
                out |= shape(v, prefix + k + ".")
        return out
    en = json.loads((TR / "en.json").read_text(encoding="utf-8"))
    uk = json.loads((TR / "uk.json").read_text(encoding="utf-8"))
    assert shape(en) == shape(uk)
    assert json.loads((TR.parent / "strings.json").read_text(encoding="utf-8")) == en


def test_language_rule():
    assert language("uk") == "uk"
    assert language("uk-UA") == "uk"
    assert language("en") == "en"
    assert language("de") == "en"
    assert language(None) == "en"


def test_default_playlists_reference_existing_items():
    for lang in ("uk", "en"):
        customs = default_custom_effects(lang)
        allowed = set(catalog.all_keys(customs))
        for spec in default_playlists(lang).values():
            assert spec["items"] and set(spec["items"]) <= allowed
