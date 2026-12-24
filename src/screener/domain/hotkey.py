"""A keyboard shortcut, and the rules it must follow to be usable everywhere in Windows."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Modifier(StrEnum):
    """A key that is held down together with another key. Hotkeys are written in this order."""

    WIN = "Win"
    CTRL = "Ctrl"
    ALT = "Alt"
    SHIFT = "Shift"


PRINT_SCREEN = "Print Screen"

KEYS = (
    *"ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    *"0123456789",
    *(f"F{number}" for number in range(1, 25)),
    PRINT_SCREEN,
    "Space",
    "Insert",
    "Home",
    "End",
    "Page Up",
    "Page Down",
)

# Windows names keys by number, its virtual-key code. Letters and digits use their ASCII code, and
# F1 to F24 follow each other from 0x70. Recording the code of the pressed key, not its letter,
# registers exactly that key on the current keyboard layout.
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


def key_code(key: str) -> int:
    """Return the Windows virtual-key code of a key allowed in a Hotkey."""
    if key in NAMED_KEY_CODES:
        return NAMED_KEY_CODES[key]
    if key.startswith("F") and key[1:].isdigit():
        return VK_F1 + int(key[1:]) - 1
    return ord(key)


KEYS_BY_CODE = {key_code(key): key for key in KEYS}


def key_for_code(code: int) -> str | None:
    """Return the key with this virtual-key code, or None if hotkeys can't use that key."""
    return KEYS_BY_CODE.get(code)


# Finds the normal spelling of a name, however it was typed. Looking names up is safer than calling
# upper(), which would turn the Turkish dotless i into a normal I.
MODIFIERS_BY_NAME = {modifier.casefold(): modifier for modifier in Modifier}
KEYS_BY_NAME = {key.casefold(): key for key in KEYS}


@dataclass(frozen=True)
class Hotkey:
    """One key and the modifiers held down with it, such as Win+Shift+Q.

    An invalid hotkey can't exist: creating one raises ValueError, with a message for the user.
    """

    modifiers: frozenset[Modifier]
    key: str

    def __post_init__(self) -> None:
        if self.key not in KEYS:
            raise ValueError(f"{self.key} can't be used in a hotkey.")
        if self.key == "F12":
            raise ValueError("F12 can't be used, because Windows reserves it for debuggers.")
        if {Modifier.CTRL, Modifier.ALT} <= self.modifiers:
            raise ValueError("Ctrl and Alt can't be combined, because AltGr does the same.")
        if self.key == PRINT_SCREEN:
            if not self.modifiers - {Modifier.SHIFT}:
                raise ValueError("Print Screen needs Ctrl, Alt or Win.")
        elif len(self.modifiers) < 2:
            # With one modifier, a hotkey such as Ctrl+C would stop copying in every app.
            raise ValueError("Use at least two of Win, Ctrl, Alt and Shift.")

    @classmethod
    def parse(cls, text: str) -> Hotkey:
        """Read a hotkey from text such as "Win+Shift+Q", in any order and upper or lower case."""
        modifiers: set[Modifier] = set()
        keys: list[str] = []
        for part in text.split("+"):
            name = part.strip().casefold()
            if name in MODIFIERS_BY_NAME:
                modifiers.add(MODIFIERS_BY_NAME[name])
            elif name in KEYS_BY_NAME:
                keys.append(KEYS_BY_NAME[name])
            else:
                raise ValueError(f'"{part.strip()}" is not a key Screener knows.')
        if len(keys) != 1:
            raise ValueError("A hotkey needs exactly one key besides Win, Ctrl, Alt and Shift.")
        return cls(frozenset(modifiers), keys[0])

    def __str__(self) -> str:
        """Write the hotkey the way Windows does, such as "Win+Shift+Q". parse reads it back."""
        return "+".join([*(m for m in Modifier if m in self.modifiers), self.key])
