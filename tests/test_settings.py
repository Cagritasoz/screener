"""Tests for the rules of the settings model."""

import pytest
from pydantic import ValidationError

from screener.domain.settings import Settings


def test_defaults() -> None:
    settings = Settings()

    assert settings.start_hidden is False
    assert settings.detailed_logging is False
    assert settings.window_geometry is None


def test_missing_fields_get_their_defaults() -> None:
    settings = Settings.model_validate_json('{"start_hidden": true}')

    assert settings.start_hidden is True
    assert settings.detailed_logging is False


@pytest.mark.parametrize("value", ['"yes"', '"true"', "1", "null"])
def test_values_of_the_wrong_type_are_rejected(value: str) -> None:
    with pytest.raises(ValidationError) as caught:
        Settings.model_validate_json(f'{{"start_hidden": {value}}}')

    (problem,) = caught.value.errors()
    assert problem["loc"] == ("start_hidden",)
    assert problem["type"] == "bool_type"


def test_unknown_fields_are_ignored() -> None:
    settings = Settings.model_validate_json('{"start_hidden": true, "from_a_newer_version": 5}')

    assert settings == Settings(start_hidden=True)


def test_settings_cannot_be_changed_in_place() -> None:
    settings = Settings()

    with pytest.raises(ValidationError):
        settings.start_hidden = True  # type: ignore[misc]

    changed = settings.model_copy(update={"start_hidden": True})
    assert changed.start_hidden is True
    assert settings.start_hidden is False
