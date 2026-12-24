"""Tests for the settings page."""

from pathlib import Path

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication, QLabel

from screener.domain.hotkey import Hotkey
from screener.domain.settings import Settings
from screener.ui.settings_page import (
    HOTKEY_DESCRIPTION,
    RECORDING_DESCRIPTION,
    SettingsPage,
)
from screener.ui.theme import apply_theme


def test_shows_the_current_settings(qt_app: QApplication) -> None:
    page = SettingsPage()

    page.show_settings(
        Settings(capture_hotkey="Ctrl+Shift+F5", start_hidden=True, detailed_logging=True)
    )
    page.show_data_folder(Path("C:/Data/Screener"))

    assert page.capture_hotkey.text() == "Ctrl+Shift+F5"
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


def press_win_shift(page: SettingsPage, key: Qt.Key, code: int) -> None:
    modifiers = Qt.KeyboardModifier.MetaModifier | Qt.KeyboardModifier.ShiftModifier
    event = QKeyEvent(QEvent.Type.KeyPress, key, modifiers, 0, code, 0)
    QApplication.sendEvent(page.capture_hotkey, event)


def test_capture_hotkey_is_the_first_general_setting(qt_app: QApplication) -> None:
    page = SettingsPage()

    general = page.pages.widget(0)
    assert general is not None
    titles = [label.text() for label in general.findChildren(QLabel)]
    assert titles.index("Capture hotkey") < titles.index("Start hidden in the tray")
    assert page.capture_hotkey.accessibleName() == "Capture hotkey"


def test_reports_a_recorded_hotkey(qt_app: QApplication) -> None:
    page = SettingsPage()
    page.show_settings(Settings())
    changes: list[Hotkey] = []
    page.capture_hotkey_changed.connect(changes.append)

    page.capture_hotkey.click()
    press_win_shift(page, Qt.Key.Key_F11, 0x7A)

    assert changes == [Hotkey.parse("Win+Shift+F11")]


def test_description_explains_recording_and_problems(qt_app: QApplication) -> None:
    apply_theme(qt_app)
    page = SettingsPage()
    page.show_settings(Settings())
    normal_color = page.hotkey_description.palette().color(page.hotkey_description.foregroundRole())
    assert page.hotkey_description.text() == HOTKEY_DESCRIPTION

    page.capture_hotkey.click()
    assert page.hotkey_description.text() == RECORDING_DESCRIPTION

    press_win_shift(page, Qt.Key.Key_Tab, 0x09)
    assert page.hotkey_description.text() == "Tab can't be used in a hotkey."
    problem_color = page.hotkey_description.palette().color(
        page.hotkey_description.foregroundRole()
    )
    assert problem_color != normal_color

    # Recording again starts with the normal explanation.
    page.capture_hotkey.click()
    page.capture_hotkey.click()
    assert page.hotkey_description.text() == RECORDING_DESCRIPTION
    assert (
        page.hotkey_description.palette().color(page.hotkey_description.foregroundRole())
        == normal_color
    )


def test_shows_the_saved_hotkey_and_a_problem(qt_app: QApplication) -> None:
    page = SettingsPage()
    page.show_settings(Settings())

    page.show_hotkey(Hotkey.parse("Ctrl+Shift+F5"))
    page.show_hotkey_problem("Ctrl+Shift+F5 is already used by another program.")

    assert page.capture_hotkey.text() == "Ctrl+Shift+F5"
    assert page.hotkey_description.text() == "Ctrl+Shift+F5 is already used by another program."
