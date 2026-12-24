"""Tests for recording a hotkey with the button in the settings.

The key events are built here with the Windows key codes, the way Windows sends them, so no real
key is pressed.
"""

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QColor, QFocusEvent, QKeyEvent
from PySide6.QtWidgets import QApplication, QWidget

from screener.domain.hotkey import Hotkey
from screener.ui.hotkey_button import PROMPT, HotkeyButton
from screener.ui.theme import ACCENT, apply_theme

Mod = Qt.KeyboardModifier
WIN, CTRL, ALT, SHIFT = Mod.MetaModifier, Mod.ControlModifier, Mod.AltModifier, Mod.ShiftModifier
NONE = Mod.NoModifier

# Windows key codes
VK = {"Q": 0x51, "F11": 0x7A, "Tab": 0x09, "Esc": 0x1B, "Numpad 1": 0x61, "Print Screen": 0x2C}
VK_TURKISH_I = 0xDE
VK_MODIFIERS = {Qt.Key.Key_Meta: 0x5B, Qt.Key.Key_Control: 0x11, Qt.Key.Key_Alt: 0x12}
VK_SHIFT = 0x10


def send_key(
    widget: QWidget,
    key: Qt.Key,
    modifiers: Mod,
    code: int,
    release: bool = False,
) -> None:
    kind = QEvent.Type.KeyRelease if release else QEvent.Type.KeyPress
    QApplication.sendEvent(widget, QKeyEvent(kind, key, modifiers, 0, code, 0))


def press(button: HotkeyButton, modifiers: Mod, key: Qt.Key, code: int) -> None:
    send_key(button, key, modifiers, code)
    send_key(button, key, modifiers, code, release=True)


@pytest.fixture
def button(qt_app: QApplication) -> HotkeyButton:
    button = HotkeyButton()
    button.show_hotkey(Hotkey.parse("Win+Shift+Q"))
    return button


@pytest.fixture
def recorded(button: HotkeyButton) -> list[Hotkey]:
    hotkeys: list[Hotkey] = []
    button.recorded.connect(hotkeys.append)
    return hotkeys


@pytest.fixture
def rejected(button: HotkeyButton) -> list[str]:
    reasons: list[str] = []
    button.rejected.connect(reasons.append)
    return reasons


def test_shows_the_hotkey(button: HotkeyButton) -> None:
    assert button.text() == "Win+Shift+Q"
    assert not button.is_recording


def test_click_starts_recording(button: HotkeyButton) -> None:
    changes: list[bool] = []
    button.recording_changed.connect(changes.append)

    button.click()

    assert button.is_recording
    assert button.text() == PROMPT
    assert changes == [True]


def test_records_the_pressed_keys(button: HotkeyButton, recorded: list[Hotkey]) -> None:
    button.click()

    press(button, WIN | SHIFT, Qt.Key.Key_F11, VK["F11"])

    assert recorded == [Hotkey.parse("Win+Shift+F11")]
    assert button.text() == "Win+Shift+F11"
    assert not button.is_recording


def test_shows_the_modifiers_held_so_far(button: HotkeyButton) -> None:
    button.click()

    send_key(button, Qt.Key.Key_Meta, WIN, VK_MODIFIERS[Qt.Key.Key_Meta])
    assert button.text() == "Win+…"
    send_key(button, Qt.Key.Key_Shift, WIN | SHIFT, VK_SHIFT)
    assert button.text() == "Win+Shift+…"
    # Qt no longer counts a modifier as held when its own key is released.
    send_key(button, Qt.Key.Key_Shift, WIN, VK_SHIFT, release=True)
    assert button.text() == "Win+…"
    send_key(button, Qt.Key.Key_Meta, NONE, VK_MODIFIERS[Qt.Key.Key_Meta], release=True)
    assert button.text() == PROMPT


def test_escape_cancels(button: HotkeyButton, recorded: list[Hotkey]) -> None:
    button.click()
    send_key(button, Qt.Key.Key_Meta, WIN, VK_MODIFIERS[Qt.Key.Key_Meta])

    press(button, WIN, Qt.Key.Key_Escape, VK["Esc"])

    assert not button.is_recording
    assert button.text() == "Win+Shift+Q"
    assert recorded == []


def test_second_click_cancels(button: HotkeyButton, recorded: list[Hotkey]) -> None:
    button.click()
    button.click()

    assert not button.is_recording
    assert button.text() == "Win+Shift+Q"
    assert recorded == []


def test_leaving_the_button_cancels(button: HotkeyButton) -> None:
    button.click()

    QApplication.sendEvent(button, QFocusEvent(QEvent.Type.FocusOut))

    assert not button.is_recording
    assert button.text() == "Win+Shift+Q"


@pytest.mark.parametrize(
    ("modifiers", "key", "code", "reason"),
    [
        (SHIFT, Qt.Key.Key_Q, VK["Q"], "Use at least two of Win, Ctrl, Alt and Shift."),
        # AltGr reaches apps as Ctrl+Alt.
        (CTRL | ALT, Qt.Key.Key_Q, VK["Q"], "Ctrl and Alt can't be combined"),
        (WIN | SHIFT, Qt.Key.Key_Tab, VK["Tab"], "Tab can't be used in a hotkey."),
        (WIN | SHIFT | Mod.KeypadModifier, Qt.Key.Key_1, VK["Numpad 1"], "number pad"),
        (WIN | SHIFT, Qt.Key(0x15E), 0xBA, "\u015e can't be used in a hotkey."),
        # Qt calls this key I, like the key that really is I for Windows.
        (WIN | SHIFT, Qt.Key.Key_I, VK_TURKISH_I, "This key can't be used in a hotkey."),
    ],
)
def test_rejects_keys_that_cant_be_a_hotkey(
    button: HotkeyButton,
    recorded: list[Hotkey],
    rejected: list[str],
    modifiers: Mod,
    key: Qt.Key,
    code: int,
    reason: str,
) -> None:
    button.click()

    send_key(button, key, modifiers, code)

    assert len(rejected) == 1
    assert reason in rejected[0]
    assert recorded == []
    assert button.is_recording, "the user can try again"


def test_tab_is_recorded_instead_of_moving_on(qt_app: QApplication) -> None:
    window = QWidget()
    button = HotkeyButton(window)
    HotkeyButton(window)  # Somewhere Tab could move to.
    rejected: list[str] = []
    button.rejected.connect(rejected.append)
    button.click()

    send_key(button, Qt.Key.Key_Tab, NONE, VK["Tab"])

    assert rejected == ["Tab can't be used in a hotkey."]
    assert button.is_recording


def test_print_screen_is_recorded_from_its_release(
    button: HotkeyButton, recorded: list[Hotkey]
) -> None:
    button.click()

    # Windows doesn't send apps the press of Print Screen, only the release.
    send_key(button, Qt.Key.Key_Print, CTRL | SHIFT, VK["Print Screen"], release=True)

    assert recorded == [Hotkey.parse("Ctrl+Shift+Print Screen")]


def test_keys_do_nothing_while_not_recording(
    button: HotkeyButton, recorded: list[Hotkey], rejected: list[str]
) -> None:
    press(button, WIN | SHIFT, Qt.Key.Key_F11, VK["F11"])

    assert recorded == []
    assert rejected == []
    assert button.text() == "Win+Shift+Q"


def test_space_starts_recording_like_a_click(button: HotkeyButton) -> None:
    press(button, NONE, Qt.Key.Key_Space, 0x20)

    assert button.is_recording


def test_row_hardly_moves_when_recording_starts(qt_app: QApplication) -> None:
    apply_theme(qt_app)
    button = HotkeyButton()
    button.show_hotkey(Hotkey.parse("Win+Shift+Q"))
    width_of_hotkey = button.sizeHint().width()

    button.click()

    assert abs(button.sizeHint().width() - width_of_hotkey) <= width_of_hotkey * 0.1


def test_border_shows_that_it_is_recording(qt_app: QApplication) -> None:
    apply_theme(qt_app)
    button = HotkeyButton()
    button.setObjectName("hotkeyButton")
    button.show_hotkey(Hotkey.parse("Win+Shift+Q"))
    button.resize(button.sizeHint())

    def top_border() -> QColor:
        return button.grab().toImage().pixelColor(button.width() // 2, 0)

    assert top_border() != ACCENT
    button.click()
    assert top_border() == ACCENT
    button.click()
    assert top_border() != ACCENT
