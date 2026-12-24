"""Tests for hotkeys as text, and the rules from section 8 of the blueprint."""

import dataclasses

import pytest

from screener.domain.hotkey import KEYS, Hotkey, Modifier, key_code, key_for_code


def test_parse_reads_modifiers_and_key() -> None:
    hotkey = Hotkey.parse("Win+Shift+Q")

    assert hotkey.modifiers == {Modifier.WIN, Modifier.SHIFT}
    assert hotkey.key == "Q"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Win+Shift+Q", "Win+Shift+Q"),
        ("shift+win+q", "Win+Shift+Q"),
        (" SHIFT + ctrl + f5 ", "Ctrl+Shift+F5"),
        ("Q+Shift+Win", "Win+Shift+Q"),
        ("alt+shift+page up", "Alt+Shift+Page Up"),
        ("Ctrl+Print Screen", "Ctrl+Print Screen"),
        ("Win+Ctrl+Shift+7", "Win+Ctrl+Shift+7"),
    ],
)
def test_hotkey_is_written_in_one_form(text: str, expected: str) -> None:
    assert str(Hotkey.parse(text)) == expected


def test_same_keys_make_equal_hotkeys() -> None:
    assert Hotkey.parse("Win+Shift+Q") == Hotkey.parse("shift+win+q")


@pytest.mark.parametrize("key", [key for key in KEYS if key != "F12"])
def test_every_allowed_key_can_be_written_and_read_back(key: str) -> None:
    hotkey = Hotkey(frozenset({Modifier.CTRL, Modifier.SHIFT}), key)

    assert Hotkey.parse(str(hotkey)) == hotkey


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        # One modifier would take a shortcut away from every app.
        ("Ctrl+C", "at least two"),
        ("Alt+F4", "at least two"),
        ("Ctrl+Ctrl+C", "at least two"),
        ("Q", "at least two"),
        # AltGr is the same as Ctrl+Alt.
        ("Ctrl+Alt+Q", "AltGr"),
        ("Ctrl+Alt+Shift+Q", "AltGr"),
        ("Ctrl+Alt+Print Screen", "AltGr"),
        ("Ctrl+Shift+F12", "debuggers"),
        ("Print Screen", "needs Ctrl, Alt or Win"),
        ("Shift+Print Screen", "needs Ctrl, Alt or Win"),
        ("Win+Shift", "exactly one key"),
        ("Win+Shift+Q+W", "exactly one key"),
        ("", "not a key"),
        ("Win+Shift+", "not a key"),
        ("Win+Shift+Escape", "not a key"),
        ("Win+Shift+F25", "not a key"),
        # Turkish letters are not on every keyboard, and must not turn into I or S. The first one is
        # the dotless i, written as a code because it looks like a normal i.
        ("Win+Shift+\u0131", "not a key"),
        ("Win+Shift+İ", "not a key"),
        ("Win+Shift+ş", "not a key"),
    ],
)
def test_invalid_hotkeys_are_rejected_with_a_reason(text: str, reason: str) -> None:
    with pytest.raises(ValueError, match=reason):
        Hotkey.parse(text)


def test_rules_also_apply_without_parse() -> None:
    with pytest.raises(ValueError, match="at least two"):
        Hotkey(frozenset({Modifier.CTRL}), "C")
    with pytest.raises(ValueError, match="can't be used"):
        Hotkey(frozenset({Modifier.WIN, Modifier.SHIFT}), "q")


def test_hotkey_cannot_be_changed() -> None:
    hotkey = Hotkey.parse("Win+Shift+Q")

    with pytest.raises(dataclasses.FrozenInstanceError):
        hotkey.key = "W"  # type: ignore[misc]


def test_key_codes_match_windows() -> None:
    expected = {
        "A": 0x41,
        "Z": 0x5A,
        "0": 0x30,
        "9": 0x39,
        "F1": 0x70,
        "F12": 0x7B,
        "F24": 0x87,
        "Print Screen": 0x2C,
        "Space": 0x20,
        "Insert": 0x2D,
        "Home": 0x24,
        "End": 0x23,
        "Page Up": 0x21,
        "Page Down": 0x22,
    }
    assert {key: key_code(key) for key in expected} == expected


def test_every_allowed_key_has_its_own_code() -> None:
    assert len({key_code(key) for key in KEYS}) == len(KEYS)


def test_codes_lead_back_to_their_key() -> None:
    assert all(key_for_code(key_code(key)) == key for key in KEYS)


def test_unusable_codes_have_no_key() -> None:
    tab, numpad_1, turkish_i = 0x09, 0x61, 0xDE
    assert key_for_code(tab) is None
    assert key_for_code(numpad_1) is None
    assert key_for_code(turkish_i) is None
