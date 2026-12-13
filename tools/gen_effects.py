"""Generate effects.py and the translation files.

Inputs:
  effects_en.json             effect list (id, English name) from the LED LAMP app
  tools/i18n/base.<lang>.json hand-written translations (entities, flows, services)
Outputs:
  custom_components/leddmx/effects.py
  custom_components/leddmx/translations/{en,uk}.json and strings.json (= en)

Effects are referred to by neutral keys (e041, types, directions, colour sets);
every human-readable name lives in the translation files, so Home Assistant
shows them in its own language (Ukrainian for uk, English otherwise).

Run:  python3 tools/gen_effects.py
"""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "effects_en.json"
PKG = ROOT / "custom_components" / "leddmx"
LANGS = ("en", "uk")

# token -> (uk nominative, uk locative "по ...", en)
COLOR = {
    "rd": ("червоний", "червоному", "red"),
    "gn": ("зелений", "зеленому", "green"),
    "bu": ("синій", "синьому", "blue"),
    "ye": ("жовтий", "жовтому", "yellow"),
    "cn": ("блакитний", "блакитному", "cyan"),
    "vt": ("фіолетовий", "фіолетовому", "violet"),
    "wh": ("білий", "білому", "white"),
    "bk": ("чорний", "чорному", "black"),
    "e": ("E", "E", "E"),  # effect 82 is literally "Gradual RD/E" in the app
    "7c": ("7 кольорів", "7 кольорах", "7 colours"),
}
SINGLE = {"r": "rd", "g": "gn", "b": "bu", "y": "ye", "c": "cn", "p": "vt"}

# English keyword in the app name -> (key, uk, en). Longest keywords first.
TYPES = [
    ("Curtain Swab", "curtain_swab", "Завіса мазками", "Curtain swab"),
    ("Follow Spot", "follow_spot", "Прожектор", "Follow spot"),
    ("Horse Race", "horse_race", "Перегони", "Horse race"),
    ("6 Colors", "six_colors", "6 кольорів", "6 colours"),
    ("Trailing", "trailing", "Шлейф", "Trailing"),
    ("Streaming", "streaming", "Потік", "Streaming"),
    ("Curtain", "curtain", "Завіса", "Curtain"),
    ("Flutter", "flutter", "Тріпотіння", "Flutter"),
    ("Dreaming", "dreaming", "Мрія", "Dreaming"),
    ("Gradual", "gradual", "Плавна зміна", "Gradual"),
    ("Strobe", "strobe", "Стробоскоп", "Strobe"),
    ("Swab", "swab", "Мазки", "Swab"),
    ("Flow", "flow", "Хвиля", "Flow"),
    ("Run", "run", "Біг", "Run"),
    ("Hop", "hop", "Стрибки", "Hop"),
]
BASE_TYPE = ("chase", "Перелив", "Chase")
RUN_ON = ("run_on", "Біг по фону", "Run on background")
DIRS = {
    "Forward": ("forward", "вперед", "forward"),
    "Backward": ("backward", "назад", "backward"),
    "Open": ("open", "розкриття", "opening"),
    "Close": ("close", "закриття", "closing"),
}
NO_DIR = ("none", "без напрямку", "no direction")


def tokens(text: str) -> list[str]:
    text = text.strip()
    if re.fullmatch(r"7 colou?rs?", text, re.I):
        return ["7c"]
    out = []
    for t in re.split(r"[/ ]+", text):
        t = t.lower()
        if not t or t == "on":
            continue
        out.append(SINGLE.get(t, t))
    for t in out:
        if t not in COLOR:
            raise ValueError(f"unknown colour token {t!r} in {text!r}")
    return out


def names(toks: list[str], case: int, sep: str = "/") -> str:
    return sep.join(COLOR[t][case] for t in toks)


def parse(eid: int, en: str) -> dict:
    words = en.split(" ", 1)
    d = NO_DIR
    rest = en
    if words[0] in DIRS:
        d = DIRS[words[0]]
        rest = words[1] if len(words) > 1 else ""
    t = BASE_TYPE
    for kw, key, uk, en_name in TYPES:
        if rest.startswith(kw):
            t = (key, uk, en_name)
            rest = rest[len(kw):].strip()
            break

    m = re.fullmatch(r"(.+?)[ /]ON[ /](.+)", rest, re.I) if t[0] == "run" else None
    if m:
        t = RUN_ON
        fg, bg = tokens(m.group(1)), tokens(m.group(2))
        ckey = "_".join(fg) + "_on_" + "_".join(bg)
        cuk = f"{names(fg, 0)} по {names(bg, 1)}"
        cen = f"{names(fg, 2)} on {names(bg, 2)}"
    elif rest:
        toks = tokens(rest)
        sep = "-" if len(toks) == 3 and toks[0] == toks[2] else "/"
        ckey = "_".join(toks)
        cuk, cen = names(toks, 0, sep), names(toks, 2, sep)
        if t[0] == "six_colors":
            ckey, cuk, cen = f"accent_{ckey}", f"акцент {cuk}", f"{cen} accent"
    else:
        ckey, cuk, cen = "default", "стандартні", "default"

    def label(lang: int) -> str:  # 0 = uk, 1 = en
        head = t[1 + lang] if d is NO_DIR else f"{t[1 + lang]}, {d[1 + lang]}"
        return f"{eid:03d} · {head}" + ("" if ckey == "default" else f": {(cuk, cen)[lang]}")

    return {
        "id": eid, "key": f"e{eid:03d}", "type": t, "dir": d,
        "ckey": ckey, "cnames": (cuk, cen), "labels": (label(0), label(1)),
    }


def deep_merge(base: dict, extra: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def main() -> None:
    raw = json.loads(SRC.read_text(encoding="utf-8"))
    effects = [parse(int(i), n) for i, n in raw]
    assert [e["id"] for e in effects] == list(range(1, 211))
    for lang in (0, 1):
        assert len({e["labels"][lang] for e in effects}) == 210

    rows = [
        {"id": e["id"], "type": e["type"][0], "direction": e["dir"][0], "colors": e["ckey"]}
        for e in effects
    ]
    (PKG / "effects.py").write_text(
        '"""Built-in effects of LEDDMX controllers (generated by tools/gen_effects.py).\n\n'
        'Only neutral keys here; the names are in translations/*.json.\n"""\n# fmt: off\n'
        "EFFECTS = [\n"
        + "".join(f"    {json.dumps(r)},\n" for r in rows)
        + "]\n",
        encoding="utf-8",
    )

    for lang in LANGS:
        idx = 1 if lang == "en" else 0  # position in (uk, en) pairs
        base = json.loads((ROOT / "tools" / "i18n" / f"base.{lang}.json").read_text(encoding="utf-8"))
        eff_states = {"auto": base.pop("_auto")}
        eff_states.update({e["key"]: e["labels"][idx] for e in effects})
        types, dirs, cols = {}, {}, {}
        for e in effects:
            types[e["type"][0]] = e["type"][1 + idx]
            dirs[e["dir"][0]] = e["dir"][1 + idx]
            cols[e["ckey"]] = "—" if e["ckey"] == "default" else e["cnames"][idx]
        gen = {
            "entity": {
                "light": {"garland": {"state_attributes": {"effect": {"state": eff_states}}}},
                "select": {
                    "effect": {"state": eff_states},
                    "favorite": {"state": eff_states},
                    "effect_type": {"state": types},
                    "effect_direction": {"state": dirs},
                    "effect_colors": {"state": cols},
                },
            },
            "selector": {"effect": {"options": eff_states}},
        }
        text = json.dumps(deep_merge(base, gen), ensure_ascii=False, indent=2) + "\n"
        (PKG / "translations").mkdir(exist_ok=True)
        (PKG / "translations" / f"{lang}.json").write_text(text, encoding="utf-8")
        if lang == "en":
            (PKG / "strings.json").write_text(text, encoding="utf-8")
    print(f"wrote effects.py and translations ({len(effects)} effects)")


if __name__ == "__main__":
    main()
