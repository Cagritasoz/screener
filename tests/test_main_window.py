"""Tests for the main window."""

from PySide6.QtWidgets import QApplication, QPushButton

from screener.ui.empty_state import EmptyState
from screener.ui.main_window import SIDEBAR_WIDTH, MainWindow


def test_window_starts_with_sidebar_and_empty_state(qt_app: QApplication) -> None:
    window = MainWindow()
    window.show()

    assert window.windowTitle() == "Screener"
    assert window.sidebar.width() == SIDEBAR_WIDTH
    assert isinstance(window.content, EmptyState)
    assert window.content.title.text() == "No screenshots yet"
    assert window.content_area.x() == SIDEBAR_WIDTH


def test_window_has_no_quit_button(qt_app: QApplication) -> None:
    # Quitting happens from the tray, and closing the window only hides it.
    window = MainWindow()

    assert window.findChildren(QPushButton) == []


def test_show_in_front_restores_hidden_and_minimized_window(qt_app: QApplication) -> None:
    window = MainWindow()

    window.show_in_front()
    assert window.isVisible()

    window.showMinimized()
    window.show_in_front()
    assert not window.isMinimized()
