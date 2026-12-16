"""Tests for the settings page."""

from pathlib import Path

from PySide6.QtWidgets import QApplication

from screener.domain.settings import Settings
from screener.ui.settings_page import SettingsPage


def test_shows_the_current_settings(qt_app: QApplication) -> None:
    page = SettingsPage()

    page.show_settings(Settings(start_hidden=True, detailed_logging=True))
    page.show_data_folder(Path("C:/Data/Screener"))

    assert page.start_hidden.isChecked()
    assert page.detailed_logging.isChecked()
    assert page.data_folder.text() == "C:\\\u200bData\\\u200bScreener"
    assert page.data_folder.toolTip() == "C:\\Data\\Screener"


def test_reports_a_change(qt_app: QApplication) -> None:
    page = SettingsPage()
    changes: list[bool] = []
    page.start_hidden_changed.connect(changes.append)

    page.start_hidden.click()
    page.start_hidden.click()

    assert changes == [True, False]


def test_reports_detailed_logging_changes(qt_app: QApplication) -> None:
    page = SettingsPage()
    changes: list[bool] = []
    page.detailed_logging_changed.connect(changes.append)

    page.detailed_logging.click()

    assert changes == [True]


def test_buttons_ask_to_open_their_folder(qt_app: QApplication) -> None:
    page = SettingsPage()
    requests: list[str] = []
    page.open_data_folder_requested.connect(lambda: requests.append("data"))
    page.open_log_folder_requested.connect(lambda: requests.append("logs"))

    page.open_data_folder.click()
    page.open_log_folder.click()

    assert requests == ["data", "logs"]


def test_lists_only_pages_with_working_settings(qt_app: QApplication) -> None:
    page = SettingsPage()

    names = [page.nav.item(row).text() for row in range(page.nav.count())]

    assert names == ["General", "Storage", "Advanced"]
    assert page.nav.currentRow() == 0
    assert page.start_hidden.accessibleName() == "Start hidden in the tray"
    assert page.detailed_logging.accessibleName() == "Detailed logging"


def test_choosing_a_page_shows_it(qt_app: QApplication) -> None:
    page = SettingsPage()
    page.show()

    page.nav.setCurrentRow(2)

    assert page.detailed_logging.isVisible()
    assert not page.start_hidden.isVisible()
