"""Registers the capture hotkey with Windows, so it works in every program (ADR-005)."""

import ctypes
import itertools
import logging
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, QByteArray, QCoreApplication, QObject, Signal

from screener.domain.hotkey import PRINT_SCREEN, Hotkey, Modifier

logger = logging.getLogger(__name__)

WM_HOTKEY = 0x0312
MOD_NOREPEAT = 0x4000
ERROR_HOTKEY_ALREADY_REGISTERED = 1409

MODIFIER_FLAGS = {
    Modifier.ALT: 0x0001,
    Modifier.CTRL: 0x0002,
    Modifier.SHIFT: 0x0004,
    Modifier.WIN: 0x0008,
}

# Windows names keys by number, its virtual-key code. Letters and digits use their ASCII code, and
# F1 to F24 follow each other from 0x70.
NAMED_KEY_CODES = {
    "Space": 0x20,
    "Page Up": 0x21,
    "Page Down": 0x22,
    "End": 0x23,
    "Home": 0x24,
    PRINT_SCREEN: 0x2C,
    "Insert": 0x2D,
}
VK_F1 = 0x70

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
_user32.RegisterHotKey.restype = wintypes.BOOL
_user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
_user32.UnregisterHotKey.restype = wintypes.BOOL

# Windows tells hotkeys apart by an id chosen by the program. Each registration gets a new one, so
# the old hotkey can stay registered until the new one is accepted.
_ids = itertools.count(1)


class HotkeyTakenError(Exception):
    """Another program, or another part of Screener, already registered this hotkey."""

    def __init__(self, hotkey: Hotkey) -> None:
        super().__init__(f"{hotkey} is already used by another program.")
        self.hotkey = hotkey


def key_code(key: str) -> int:
    """Return the Windows virtual-key code of a key allowed in a Hotkey."""
    if key in NAMED_KEY_CODES:
        return NAMED_KEY_CODES[key]
    if key.startswith("F") and key[1:].isdigit():
        return VK_F1 + int(key[1:]) - 1
    return ord(key)


def modifier_flags(hotkey: Hotkey) -> int:
    """Return the modifiers as RegisterHotKey expects them, never repeating while keys are held."""
    flags = MOD_NOREPEAT
    for modifier in hotkey.modifiers:
        flags |= MODIFIER_FLAGS[modifier]
    return flags


class GlobalHotkey(QObject):
    """Holds at most one hotkey registered with Windows, and emits pressed when it is pressed.

    Windows sends WM_HOTKEY to the thread that registered the hotkey, so create and use this
    object on the Qt main thread. Qt hands every Windows message to the native event filter
    before handling it, and the filter picks out ours.

    Because the message has no window, it is lost if it arrives while Windows runs its own
    message loop, which happens while a Screener window is being moved or resized. The user then
    presses the hotkey again.
    """

    pressed = Signal()

    def __init__(self, app: QCoreApplication) -> None:
        super().__init__()
        self._app = app
        self._hotkey: Hotkey | None = None
        self._id: int | None = None
        self._filter = _HotkeyFilter(self)
        app.installNativeEventFilter(self._filter)

    @property
    def hotkey(self) -> Hotkey | None:
        """The registered hotkey, or None."""
        return self._hotkey

    @property
    def windows_id(self) -> int | None:
        """The id Windows sends with WM_HOTKEY for the registered hotkey, or None."""
        return self._id

    def register(self, hotkey: Hotkey) -> None:
        """Register a hotkey, replacing the previous one only once Windows accepts the new one.

        Raises HotkeyTakenError if it is already registered, and OSError for any other refusal.
        In both cases the previous hotkey stays registered.
        """
        if hotkey == self._hotkey:
            # Windows would refuse it, because it is already registered, by us.
            return
        new_id = next(_ids)
        if not _user32.RegisterHotKey(None, new_id, modifier_flags(hotkey), key_code(hotkey.key)):
            error = ctypes.get_last_error()
            if error == ERROR_HOTKEY_ALREADY_REGISTERED:
                raise HotkeyTakenError(hotkey)
            raise ctypes.WinError(error)
        self.unregister()
        self._hotkey = hotkey
        self._id = new_id
        logger.info("Registered the capture hotkey %s", hotkey)

    def unregister(self) -> None:
        """Release the hotkey, so other programs can use it. Does nothing if none is registered."""
        if self._id is None:
            return
        if not _user32.UnregisterHotKey(None, self._id):
            # Windows releases it anyway when Screener exits, so a warning is enough.
            error = ctypes.WinError(ctypes.get_last_error())
            logger.warning("Could not release the hotkey %s: %s", self._hotkey, error)
        self._hotkey = None
        self._id = None

    def close(self) -> None:
        """Release the hotkey and stop looking at Windows messages."""
        self.unregister()
        self._app.removeNativeEventFilter(self._filter)

    def _on_message(self, message: wintypes.MSG) -> bool:
        """Emit pressed and return True if the message is our hotkey."""
        # The hotkey is registered without a window, so its messages have no window either.
        if message.message != WM_HOTKEY or message.hWnd or message.wParam != self._id:
            return False
        self.pressed.emit()
        return True


class _HotkeyFilter(QAbstractNativeEventFilter):
    """Passes each Windows message to GlobalHotkey. Qt requires a separate filter object."""

    def __init__(self, owner: GlobalHotkey) -> None:
        super().__init__()
        self._owner = owner

    def nativeEventFilter(
        self, eventType: QByteArray | bytes | bytearray | memoryview, message: int
    ) -> tuple[bool, int]:
        # Returning True tells Qt the message was handled. The number is only used for messages
        # sent to windows, so it is 0 here.
        if eventType != b"windows_generic_MSG":
            return False, 0
        return self._owner._on_message(wintypes.MSG.from_address(int(message))), 0
