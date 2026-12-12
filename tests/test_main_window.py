"""Tests for the main window."""

from PySide6.QtWidgets import QApplication

from screener.ui.main_window import MainWindow


def test_window_shows_ready_status(qt_app: QApplication) -> None:
    window = MainWindow()

    assert window.windowTitle() == "Screener"
    assert window.status_label.text() == "Ready"


def test_quit_button_requests_quit(qt_app: QApplication) -> None:
    window = MainWindow()
    requests: list[bool] = []
    window.quit_requested.connect(lambda: requests.append(True))

    window.quit_button.click()

    assert requests == [True]
