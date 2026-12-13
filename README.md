# LED LAMP Garland for Home Assistant

<img src="custom_components/leddmx/brand/icon.png" alt="icon" width="96" align="right">

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/)
[![Validate](https://github.com/vetalkordyak/ha-ledlamp-garland/actions/workflows/validate.yml/badge.svg)](https://github.com/vetalkordyak/ha-ledlamp-garland/actions/workflows/validate.yml)

Local control of Bluetooth pixel garlands and strips with a **LEDDMX-00** controller
(Bluetooth name `LEDDMX-00-xxxx`, phone app **LED LAMP**, `com.ledlamp`).
Works through the host Bluetooth adapter or any **ESPHome Bluetooth proxy** (`active: true`).
No cloud, no extra hardware.

🇺🇦 [Українською нижче](#українською)

## Features

- **Power, brightness, solid colour** (a normal `light` entity).
- **All 210 built-in effects** with readable names, in Ukrainian or English
  depending on the Home Assistant language.
- **Three linked pickers** instead of one endless list: *Effect type → Direction → Colours*.
- **Favourites**: a short list of the effects you actually use.
- **Custom effects from your own colours**: up to 25 colours shown in one of 8 ways
  (smooth blend, running blocks, wipe, twinkle, random flashes, …).
- **Playlists**: named sets of effects (built-in and custom) that change every N seconds,
  in order or shuffled. Any manual change stops the playlist. A running playlist survives a restart.
- **AUTO** button (the controller's own "all effects in turn"), **speed**, **sound reaction**
  (the controller's microphone).
- Connects only while sending and drops the link after an idle timeout, because the controller
  accepts a single connection: the phone app keeps working between commands.
- Takes over entries of the earlier [XTimt/LEDDMX](https://github.com/XTimt/LEDDMX) integration
  (same `leddmx` domain): the light keeps its entity id, name and area.

## Installation

**HACS** (recommended): HACS → ⋮ → *Custom repositories* → add
`https://github.com/vetalkordyak/ha-ledlamp-garland`, category *Integration* →
install **LED LAMP Garland** → restart Home Assistant.

**Manual**: copy `custom_components/leddmx` into `<config>/custom_components/` and restart.

The garland is discovered automatically when a Bluetooth adapter or proxy sees it
(*Settings → Devices & services*). It can also be added by hand: *Add integration → LED LAMP Garland*.

## Entities

| Entity | What it does |
|---|---|
| Light | on/off, brightness, colour, effect (all effects) |
| Select *Effect* | all effects, custom effects and AUTO |
| Select *Favourites* | your favourites, custom effects and AUTO |
| Select *Effect type*, *Direction*, *Effect colours* | pick a built-in effect step by step |
| Select *Effect playlist* | start/stop a playlist |
| Select *Custom colours display* | how the custom colours are shown (8 ways) |
| Select *Sound reaction* | off, all modes in turn, mode 1–20 |
| Number *Speed* | effect speed 1–100 |
| Button *AUTO* | built-in "all effects in turn" |
| Button *Next playlist effect* | skip to the next effect of the running playlist |

Favourites, custom effects and playlists are edited in the integration's **Configure** dialog.

## Actions (services)

```yaml
# Your own colours, shown as running blocks
action: leddmx.set_custom_effect
target: { entity_id: light.garland }
data:
  colors: "red, white, #ff8800"
  mode: mode_1

# A saved playlist, or an ad-hoc list (numbers, names, custom effects)
action: leddmx.start_playlist
target: { entity_id: light.garland }
data:
  effects: [41, 63, "★ Winter", { effect: 199, seconds: 20 }]
  seconds: 60
  shuffle: true

action: leddmx.stop_playlist
target: { entity_id: light.garland }
```

`light.turn_on` accepts `effect:` as the effect key (`e041`, `auto`, `★ Name`).
The `start_playlist` action also takes an effect's number or its name as Home Assistant shows it.

## Protocol

Frames are 9 bytes, `7B … BF`, written without response to characteristic `FFE1`
(service `FFE0`); each frame is followed by a read of `FFE1`, which paces delivery through proxies.

| Command | Frame |
|---|---|
| power on / off | `7B FF 04 03/02 FF FF FF FF BF` |
| solid colour | `7B FF 07 R G B 00 FF BF` |
| brightness | `7B FF 01 p*32/100 p 00 FF FF BF` |
| built-in effect 1–210, AUTO = FF | `7B FF 03 N FF FF FF FF BF` |
| speed 1–100 | `7B FF 02 S FF 00 FF FF BF` |
| custom colour slot 1–25 | `7B FF 07 R G B 01 N BF` |
| clear custom slot | `7B FF 07 00 00 00 02 N BF` |
| show custom colours, mode 0–7 | `7B FF 13 M FF FF FF FF BF` |
| direction | `7B FF 0D 00/01 FF FF FF FF BF` |
| microphone mode (0 = off, FF = cycle) | `7B FF 0B M 00 FF FF FF BF` |

Tested on a `LEDDMX-00` controller (string of addressable RGB pixels) through an ESPHome proxy.
Power, colour, brightness, effects, custom colour slots and the 8 display modes were checked on
the real garland; the display mode names describe what they look like there.
Only `LEDDMX-00` controllers are supported (and discovered). The LED LAMP app also knows
`LEDDMX-01`…`-06`; their commands and effect lists partly differ, and without a device to test
on they are not offered. If you have one, open an issue.

## Credits

- Protocol knowledge from [XTimt/LEDDMX](https://github.com/XTimt/LEDDMX) (MIT) and from
  studying the LED LAMP app; the code here is written from scratch.
- Not affiliated with the makers of the LED LAMP app or the LEDDMX controller.
  The names are used only to say what this works with.

---

## Українською

Локальне керування Bluetooth-гірляндами та стрічками з контролером **LEDDMX-00**
(Bluetooth-назва `LEDDMX-00-xxxx`, застосунок **LED LAMP**). Працює через Bluetooth сервера
або **ESPHome Bluetooth-проксі** (`active: true`). Без хмари і без додаткового заліза.

### Що вміє

- **Увімкнення, яскравість, колір** — звичайна сутність `light`.
- **Усі 210 вбудованих ефектів** із зрозумілими назвами. Мова назв залежить від мови Home Assistant:
  українська, якщо HA українською, інакше англійська.
- **Три пов'язані списки** замість одного довжелезного: *Тип ефекту → Напрямок → Кольори*.
- **Улюблені**: короткий список ефектів, якими ви справді користуєтесь.
- **Свої ефекти зі своїх кольорів**: до 25 кольорів, 8 способів показу (плавний перелив,
  біг ділянок, заливка, мерехтіння, випадкові спалахи…).
- **Набори ефектів**: ефекти (вбудовані й свої) змінюються кожні N секунд, по черзі або
  випадково. Будь-яка ручна зміна зупиняє набір. Після перезапуску HA набір продовжується.
- Кнопка **AUTO** (вбудоване «усі ефекти по черзі»), **швидкість**, **реакція на звук**.
- Підключається лише на час команди і відключається після простою: контролер приймає одне
  з'єднання, тож застосунок на телефоні між командами теж працює.
- Підхоплює записи попередньої інтеграції XTimt/LEDDMX (той самий домен `leddmx`):
  світло зберігає свій entity id, назву і кімнату.

### Встановлення

**HACS**: HACS → ⋮ → *Користувацькі репозиторії* → `https://github.com/vetalkordyak/ha-ledlamp-garland`,
категорія *Integration* → встановити **LED LAMP Garland** → перезапустити Home Assistant.

**Вручну**: скопіювати `custom_components/leddmx` у `<config>/custom_components/` і перезапустити.

Гірлянда знаходиться сама, коли її бачить Bluetooth-адаптер або проксі
(*Налаштування → Пристрої та служби*). Улюблені, свої ефекти й набори редагуються в
**Налаштувати** на сторінці інтеграції.

Сервіси (`leddmx.set_custom_effect`, `leddmx.start_playlist`, `leddmx.stop_playlist`)
і протокол описані вище англійською.

Підтримується лише модель `LEDDMX-00`. Інші моделі (`-01`…`-06`) мають частково інші команди
й списки ефектів; без пристрою для перевірки вони не пропонуються.

Не пов'язано з розробниками застосунку LED LAMP чи контролера LEDDMX.
