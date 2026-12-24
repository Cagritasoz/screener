"""The user's settings, and the rules a valid settings value must follow."""

from pydantic import BaseModel, ConfigDict, field_validator

from screener.domain.hotkey import Hotkey


class Settings(BaseModel):
    """Everything the user can change in Settings.

    Every field has a default, so a missing or partial settings file still gives complete settings.
    """

    model_config = ConfigDict(
        # Reject values of the wrong type instead of converting them. Without this, Pydantic would
        # accept "yes" or 1 as True.
        strict=True,
        # Settings can't be changed in place. SettingsStore.update creates a new, checked object.
        frozen=True,
        # Ignore fields Screener doesn't know, for example ones written by a newer version.
        extra="ignore",
    )

    start_hidden: bool = False
    """Start in the tray without opening the window."""

    detailed_logging: bool = False
    """Also write debug messages to the log file."""

    window_geometry: str | None = None
    """The window's size, position and maximized state, as text from the user interface.

    None until the window is closed for the first time.
    """

    capture_hotkey: str = "Win+Shift+Q"
    """The keys that start a capture, always in the form that Hotkey writes."""

    @field_validator("capture_hotkey")
    @classmethod
    def _check_hotkey(cls, text: str) -> str:
        # Pydantic has already checked that this is text. The ValueError that parse raises for a bad
        # hotkey becomes part of Pydantic's ValidationError.
        return str(Hotkey.parse(text))
