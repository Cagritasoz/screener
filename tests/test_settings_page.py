"""Tests for the settings page."""

from PySide6.QtWidgets import QApplication

from screener.domain.settings import Settings
from screener.ui.settings_page import SettingsPage


def test_shows_the_current_settings(qt_app: QApplication) -> None:
    page = SettingsPage()

    page.show_settings(Settings(start_hidden=True))

    assert page.start_hidden.isChecked()


def test_reports_a_change(qt_app: QApplication) -> None:
    page = SettingsPage()
    changes: list[bool] = []
    page.start_hidden_changed.connect(changes.append)

    page.start_hidden.click()
    page.start_hidden.click()

    assert changes == [True, False]


def test_lists_only_pages_with_working_settings(qt_app: QApplication) -> None:
    page = SettingsPage()

    names = [page.nav.item(row).text() for row in range(page.nav.count())]

    assert names == ["General"]
    assert page.nav.currentRow() == 0
    assert page.start_hidden.accessibleName() == "Start hidden in the tray"
