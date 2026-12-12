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


def test_show_in_front_restores_hidden_and_minimized_window(qt_app: QApplication) -> None:
    window = MainWindow()

    window.show_in_front()
    assert window.isVisible()

    window.showMinimized()
    window.show_in_front()
    assert not window.isMinimized()
