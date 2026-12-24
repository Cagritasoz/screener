"""Tests for registering the capture hotkey with Windows.

The hotkeys are real registrations, but the presses are fake WM_HOTKEY messages, so no key is
pressed and the tests also run in CI. The combinations are ones no normal program uses.

Windows lets only one process hold a hotkey, so these tests must not run in several processes at
the same time.
"""

import ctypes
import subprocess
import sys
from collections.abc import Callable, Iterator
from ctypes import wintypes

import pytest
from PySide6.QtWidgets import QApplication

from screener.domain.hotkey import KEYS, Hotkey
from screener.infrastructure.global_hotkey import (
    WM_HOTKEY,
    GlobalHotkey,
    HotkeyTakenError,
    key_code,
    modifier_flags,
)

FIRST = Hotkey.parse("Ctrl+Shift+F23")
SECOND = Hotkey.parse("Alt+Shift+F24")

# Holds a hotkey in a second process, like another program that already uses it.
OTHER_PROGRAM = """
import sys
from PySide6.QtCore import QCoreApplication
from screener.domain.hotkey import Hotkey
from screener.infrastructure.global_hotkey import GlobalHotkey
app = QCoreApplication([])
GlobalHotkey(app).register(Hotkey.parse(sys.argv[1]))
print("REGISTERED", flush=True)
sys.stdin.read()
"""

_kernel32 = ctypes.WinDLL("kernel32")
_kernel32.GetCurrentThreadId.restype = wintypes.DWORD
_user32 = ctypes.WinDLL("user32")
_user32.PostThreadMessageW.argtypes = [
    wintypes.DWORD,
    wintypes.UINT,
    wintypes.WPARAM,
    wintypes.LPARAM,
]
_user32.PostThreadMessageW.restype = wintypes.BOOL


@pytest.fixture
def new_hotkey(qt_app: QApplication) -> Iterator[Callable[[], GlobalHotkey]]:
    """Create GlobalHotkey objects that are released after the test, even if it fails."""
    created: list[GlobalHotkey] = []

    def create() -> GlobalHotkey:
        created.append(GlobalHotkey(qt_app))
        return created[-1]

    yield create
    for hotkey in created:
        hotkey.close()


def count_presses(hotkey: GlobalHotkey) -> list[None]:
    presses: list[None] = []
    hotkey.pressed.connect(lambda: presses.append(None))
    return presses


def press(qt_app: QApplication, windows_id: int | None) -> None:
    """Send WM_HOTKEY the way Windows does when the keys are pressed, and let Qt handle it."""
    assert windows_id is not None
    assert _user32.PostThreadMessageW(_kernel32.GetCurrentThreadId(), WM_HOTKEY, windows_id, 0)
    qt_app.processEvents()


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


def test_modifier_flags_never_repeat() -> None:
    assert modifier_flags(Hotkey.parse("Win+Shift+Q")) == 0x8 | 0x4 | 0x4000
    assert modifier_flags(Hotkey.parse("Win+Alt+Shift+A")) == 0x8 | 0x1 | 0x4 | 0x4000
    assert modifier_flags(Hotkey.parse("Ctrl+Print Screen")) == 0x2 | 0x4000


def test_press_emits_pressed(qt_app: QApplication, new_hotkey: Callable[[], GlobalHotkey]) -> None:
    hotkey = new_hotkey()
    presses = count_presses(hotkey)
    hotkey.register(FIRST)

    press(qt_app, hotkey.windows_id)

    assert presses == [None]
    assert hotkey.hotkey == FIRST


def test_other_hotkey_messages_are_ignored(
    qt_app: QApplication, new_hotkey: Callable[[], GlobalHotkey]
) -> None:
    hotkey = new_hotkey()
    presses = count_presses(hotkey)
    hotkey.register(FIRST)
    assert hotkey.windows_id is not None

    press(qt_app, hotkey.windows_id + 1000)

    assert presses == []


def test_nothing_is_pressed_after_unregister(
    qt_app: QApplication, new_hotkey: Callable[[], GlobalHotkey]
) -> None:
    hotkey = new_hotkey()
    presses = count_presses(hotkey)
    hotkey.register(FIRST)
    old_id = hotkey.windows_id

    hotkey.unregister()
    press(qt_app, old_id)

    assert presses == []
    assert hotkey.hotkey is None
    assert hotkey.windows_id is None


def test_hotkey_registered_twice_is_taken(new_hotkey: Callable[[], GlobalHotkey]) -> None:
    new_hotkey().register(FIRST)

    with pytest.raises(HotkeyTakenError, match=r"^Ctrl\+Shift\+F23 is already used") as caught:
        new_hotkey().register(FIRST)
    assert caught.value.hotkey == FIRST


def test_hotkey_of_another_program_is_taken(new_hotkey: Callable[[], GlobalHotkey]) -> None:
    command = [sys.executable, "-c", OTHER_PROGRAM, str(SECOND)]
    with subprocess.Popen(
        command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
    ) as other:
        try:
            assert other.stdout is not None
            assert other.stdout.readline().strip() == "REGISTERED"
            with pytest.raises(HotkeyTakenError):
                new_hotkey().register(SECOND)
        finally:
            assert other.stdin is not None
            other.stdin.close()
            other.wait(timeout=20)

    # Windows released it when the other program exited.
    new_hotkey().register(SECOND)


def test_unregister_frees_the_hotkey(new_hotkey: Callable[[], GlobalHotkey]) -> None:
    hotkey = new_hotkey()
    hotkey.register(FIRST)

    hotkey.unregister()

    new_hotkey().register(FIRST)


def test_unregister_without_hotkey_does_nothing(new_hotkey: Callable[[], GlobalHotkey]) -> None:
    new_hotkey().unregister()


def test_registering_the_same_hotkey_again_keeps_it(
    qt_app: QApplication, new_hotkey: Callable[[], GlobalHotkey]
) -> None:
    hotkey = new_hotkey()
    presses = count_presses(hotkey)
    hotkey.register(FIRST)

    hotkey.register(FIRST)
    press(qt_app, hotkey.windows_id)

    assert presses == [None]


def test_new_hotkey_replaces_the_old_one(
    qt_app: QApplication, new_hotkey: Callable[[], GlobalHotkey]
) -> None:
    hotkey = new_hotkey()
    presses = count_presses(hotkey)
    hotkey.register(FIRST)
    old_id = hotkey.windows_id

    hotkey.register(SECOND)
    press(qt_app, old_id)
    press(qt_app, hotkey.windows_id)

    assert presses == [None]
    assert hotkey.hotkey == SECOND
    new_hotkey().register(FIRST)  # The old one was released.


def test_refused_hotkey_keeps_the_old_one(
    qt_app: QApplication, new_hotkey: Callable[[], GlobalHotkey]
) -> None:
    new_hotkey().register(SECOND)
    hotkey = new_hotkey()
    presses = count_presses(hotkey)
    hotkey.register(FIRST)

    with pytest.raises(HotkeyTakenError):
        hotkey.register(SECOND)
    press(qt_app, hotkey.windows_id)

    assert presses == [None]
    assert hotkey.hotkey == FIRST


def test_close_releases_the_hotkey(
    qt_app: QApplication, new_hotkey: Callable[[], GlobalHotkey]
) -> None:
    hotkey = new_hotkey()
    presses = count_presses(hotkey)
    hotkey.register(FIRST)
    old_id = hotkey.windows_id

    hotkey.close()
    press(qt_app, old_id)

    assert presses == []
    new_hotkey().register(FIRST)
