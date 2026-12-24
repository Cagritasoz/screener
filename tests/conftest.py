"""Fixtures shared by all tests."""

import ctypes
import os
from collections.abc import Callable
from ctypes import wintypes

import pytest
from PySide6.QtWidgets import QApplication

from screener.infrastructure.global_hotkey import WM_HOTKEY

# Run Qt without opening real windows. This must be set before QApplication is created.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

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


@pytest.fixture(scope="session")
def qt_app() -> QApplication:
    """Provide the single QApplication that Qt allows per process."""
    return QApplication([])


@pytest.fixture
def post_hotkey_press() -> Callable[[int | None], None]:
    """Post WM_HOTKEY the way Windows does when a hotkey is pressed, without pressing keys.

    Takes the hotkey's windows_id. Qt handles the message the next time it processes events.
    """

    def post(windows_id: int | None) -> None:
        assert windows_id is not None
        thread = _kernel32.GetCurrentThreadId()
        assert _user32.PostThreadMessageW(thread, WM_HOTKEY, windows_id, 0)

    return post
