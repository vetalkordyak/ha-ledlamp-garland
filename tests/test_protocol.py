import pytest

from leddmx import protocol as p


def test_frames_are_nine_bytes_with_markers():
    for f in (p.power(True), p.color(1, 2, 3), p.brightness(50), p.effect(41), p.speed(10),
              p.direction(True), p.slot_color(1, 9, 8, 7), p.slot_clear(3), p.custom_mode(5), p.mic_mode(2)):
        assert len(f) == 9 and f[0] == 0x7B and f[-1] == 0xBF


def test_known_frames():
    # verified on a LEDDMX-00 garland
    assert p.power(True).hex() == "7bff0403ffffffffbf"
    assert p.power(False).hex() == "7bff0402ffffffffbf"
    assert p.color(255, 0, 0).hex() == "7bff07ff000000ffbf"
    assert p.brightness(100).hex() == "7bff01206400ffffbf"
    assert p.slot_color(1, 255, 0, 0).hex() == "7bff07ff00000101bf"
    assert p.slot_clear(4).hex() == "7bff070000000204bf"
    assert p.custom_mode(3).hex() == "7bff1303ffffffffbf"
    assert p.effect(p.EFFECT_AUTO).hex() == "7bff03ffffffffffbf"


def test_clamping():
    assert p.effect(999)[3] == 210
    assert p.effect(0)[3] == 1
    assert p.speed(0)[3] == 1
    assert p.brightness(150)[4] == 100


def test_custom_effect_sequence():
    frames = p.custom_effect([(255, 0, 0), (255, 255, 255)], 1, True, clear_up_to=5)
    hexes = [f.hex() for f in frames]
    assert hexes[:2] == ["7bff07ff00000101bf", "7bff07ffffff0102bf"]
    assert hexes[2:5] == ["7bff070000000203bf", "7bff070000000204bf", "7bff070000000205bf"]
    assert hexes[5] == "7bff1301ffffffffbf"
    assert hexes[6] == "7bff0d00ffffffffbf"


def test_custom_effect_limits():
    with pytest.raises(ValueError):
        p.custom_effect([], 0)
    with pytest.raises(ValueError):
        p.custom_effect([(1, 1, 1)] * 26, 0)


def test_parse_colors():
    assert p.parse_colors("червоний, white; #00ff80, 1 2 3") == [
        (255, 0, 0), (255, 255, 255), (0, 255, 128), (1, 2, 3)
    ]
    assert p.parse_colors(["Blue", [300, -1, 5]]) == [(0, 0, 255), (255, 0, 5)]
    with pytest.raises(ValueError):
        p.parse_colors("rainbowish")
