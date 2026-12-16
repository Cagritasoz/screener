"""Gives Screener its own identity in Windows."""

import ctypes
import logging

logger = logging.getLogger(__name__)

APP_ID = "Screener.App"

_shell32 = ctypes.WinDLL("shell32")
_shell32.SetCurrentProcessExplicitAppUserModelID.argtypes = [ctypes.c_wchar_p]
_shell32.SetCurrentProcessExplicitAppUserModelID.restype = ctypes.c_long


def set_app_id(app_id: str = APP_ID) -> None:
    """Make Windows treat this process as Screener, not as Python.

    Windows groups taskbar buttons by this ID. Without it, the taskbar can show Python's icon while
    Screener runs from the source code. Call it before showing any window.
    """
    result = _shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    if result != 0:
        # The app works without it, only the taskbar icon may be wrong.
        logger.warning("Could not set the app ID, error 0x%08X", result & 0xFFFFFFFF)
