"""Tests for reading and writing the settings file."""

from pathlib import Path

import pytest

from screener.domain.settings import Settings
from screener.infrastructure.settings_file import load_settings, save_settings


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "Screener" / "settings.json"


def test_settings_survive_a_restart(path: Path) -> None:
    save_settings(Settings(start_hidden=True, detailed_logging=True), path)

    assert load_settings(path) == Settings(start_hidden=True, detailed_logging=True)


def test_missing_file_gives_defaults_without_creating_it(path: Path) -> None:
    assert load_settings(path) == Settings()
    assert not path.exists()


def test_saving_leaves_no_temporary_file(path: Path) -> None:
    save_settings(Settings(), path)

    assert [file.name for file in path.parent.iterdir()] == ["settings.json"]


@pytest.mark.parametrize(
    "content",
    [
        "{ this is not JSON",
        '{"start_hidden": "my secret value"}',
        "[]",
    ],
)
def test_damaged_file_is_kept_and_defaults_are_used(
    path: Path, content: str, caplog: pytest.LogCaptureFixture
) -> None:
    path.parent.mkdir(parents=True)
    path.write_text(content, encoding="utf-8")

    assert load_settings(path) == Settings()

    broken = path.with_name("settings.json.broken")
    assert broken.read_text(encoding="utf-8") == content
    assert not path.exists()
    assert "not valid" in caplog.text
    # The log says which value was wrong, but never shows it.
    assert "my secret value" not in caplog.text


def test_damaged_file_is_replaced_by_the_next_save(path: Path) -> None:
    path.parent.mkdir(parents=True)
    path.write_text("{ this is not JSON", encoding="utf-8")
    load_settings(path)

    save_settings(Settings(start_hidden=True), path)

    assert load_settings(path) == Settings(start_hidden=True)
