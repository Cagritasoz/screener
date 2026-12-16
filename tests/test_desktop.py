"""Tests for opening folders in File Explorer.

The tests replace QDesktopServices, so no Explorer windows open.
"""

from pathlib import Path

import pytest
from PySide6.QtCore import QUrl

from screener.ui import desktop
from screener.ui.desktop import open_folder


class FakeDesktopServices:
    """Records what would have been opened, and answers like Windows would."""

    def __init__(self, succeeds: bool) -> None:
        self.succeeds = succeeds
        self.opened: list[QUrl] = []

    def openUrl(self, url: QUrl) -> bool:
        self.opened.append(url)
        return self.succeeds


@pytest.fixture
def services(monkeypatch: pytest.MonkeyPatch) -> FakeDesktopServices:
    fake = FakeDesktopServices(succeeds=True)
    monkeypatch.setattr(desktop, "QDesktopServices", fake)
    return fake


def test_opens_the_folder(tmp_path: Path, services: FakeDesktopServices) -> None:
    open_folder(tmp_path)

    assert [Path(url.toLocalFile()) for url in services.opened] == [tmp_path]


def test_creates_a_missing_folder_first(tmp_path: Path, services: FakeDesktopServices) -> None:
    folder = tmp_path / "Screener" / "logs"

    open_folder(folder)

    assert folder.is_dir()
    assert len(services.opened) == 1


def test_logs_a_warning_when_windows_refuses(
    tmp_path: Path, services: FakeDesktopServices, caplog: pytest.LogCaptureFixture
) -> None:
    services.succeeds = False

    open_folder(tmp_path)

    assert "could not open the folder" in caplog.text


def test_logs_a_warning_when_the_folder_cannot_be_created(
    tmp_path: Path, services: FakeDesktopServices, caplog: pytest.LogCaptureFixture
) -> None:
    # A file where the folder should be.
    (tmp_path / "Screener").write_text("", encoding="utf-8")

    open_folder(tmp_path / "Screener" / "logs")

    assert services.opened == []
    assert "Could not create the folder" in caplog.text
