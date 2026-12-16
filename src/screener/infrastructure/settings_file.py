"""Reads and writes the settings as JSON in the data folder."""

import logging
import os
from pathlib import Path

from pydantic import ValidationError

from screener.domain.settings import Settings

logger = logging.getLogger(__name__)


def load_settings(path: Path) -> Settings:
    """Read the settings, falling back to the defaults if the file is missing or damaged.

    A damaged file is renamed rather than deleted, so the user can still look at it.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return Settings()
    except OSError as error:
        logger.warning("Could not read the settings, using the defaults: %s", error)
        return Settings()

    try:
        return Settings.model_validate_json(text)
    except ValidationError as error:
        # Only where and why each value failed, never the values themselves.
        problems = [(".".join(map(str, item["loc"])), item["type"]) for item in error.errors()]
        logger.warning("The settings file is not valid, using the defaults: %s", problems)

    broken = path.with_name(path.name + ".broken")
    try:
        os.replace(path, broken)
        logger.warning("Kept the damaged settings file as %s", broken.name)
    except OSError as error:
        logger.warning("Could not keep the damaged settings file: %s", error)
    return Settings()


class SettingsStore:
    """Holds the current settings and saves every change to the settings file."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._settings = load_settings(path)

    @property
    def settings(self) -> Settings:
        """The current settings. Read-only: use update to change them."""
        return self._settings

    def update(self, **changes: object) -> None:
        """Change some settings and save them.

        Raises ValidationError if a change has the wrong type or an unknown name. Then nothing
        changes.
        """
        # model_copy(update=...) would skip validation, so build and check a new object instead.
        # The file may contain unknown fields, but a misspelled name here is a bug.
        settings = Settings.model_validate(self._settings.model_dump() | changes, extra="forbid")
        if settings == self._settings:
            return
        self._settings = settings
        try:
            save_settings(settings, self._path)
        except OSError as error:
            # The change still applies until Screener stops. Failing to save shouldn't stop the app.
            logger.warning("Could not save the settings: %s", error)


def save_settings(settings: Settings, path: Path) -> None:
    """Write the settings so that a crash never leaves a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write a temporary file first, then replace the old file in one step. If Screener stops in
    # between, the old settings are still complete.
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(settings.model_dump_json(indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)
