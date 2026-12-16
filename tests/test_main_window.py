"""Tests for the main window."""

import pytest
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


def test_closing_the_window_hides_it_and_says_so(qt_app: QApplication) -> None:
    window = MainWindow()
    window.show()
    closed: list[bool] = []
    window.closed.connect(lambda: closed.append(True))

    window.close()

    assert not window.isVisible()
    assert closed == [True]


def test_saved_geometry_can_be_restored(qt_app: QApplication) -> None:
    window = MainWindow()
    window.setGeometry(40, 50, 760, 500)

    other = MainWindow()
    assert other.restore_saved_geometry(window.saved_geometry())

    assert other.geometry().getRect() == (40, 50, 760, 500)


@pytest.mark.parametrize("text", ["", "not a geometry", "AAAA", "çğış"])
def test_invalid_geometry_is_ignored(qt_app: QApplication, text: str) -> None:
    window = MainWindow()
    before = window.geometry()

    assert not window.restore_saved_geometry(text)
    assert window.geometry() == before


def test_window_from_a_missing_screen_comes_back_onto_a_screen(qt_app: QApplication) -> None:
    window = MainWindow()
    window.setGeometry(9000, 9000, 760, 500)

    other = MainWindow()
    other.restore_saved_geometry(window.saved_geometry())

    screen = qt_app.primaryScreen().availableGeometry()
    assert screen.contains(other.geometry().topLeft())
