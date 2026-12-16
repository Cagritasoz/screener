"""Tests for the main window."""

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from screener.ui.main_window import SIDEBAR_WIDTH, MainWindow


def test_window_starts_with_sidebar_and_empty_state(qt_app: QApplication) -> None:
    window = MainWindow()
    window.show()

    assert window.windowTitle() == "Screener"
    assert window.sidebar.width() == SIDEBAR_WIDTH
    assert window.pages.currentWidget() is window.empty_state
    assert window.empty_state.title.text() == "No screenshots yet"
    assert window.content_area.x() == SIDEBAR_WIDTH


def test_window_has_no_quit_button(qt_app: QApplication) -> None:
    # Quitting happens from the tray, and closing the window only hides it.
    window = MainWindow()

    assert all("Quit" not in button.text() for button in window.findChildren(QPushButton))


def test_settings_button_opens_and_closes_the_settings(qt_app: QApplication) -> None:
    window = MainWindow()
    window.show()

    QTest.mouseClick(window.settings_button, Qt.MouseButton.LeftButton)
    assert window.settings_button.isChecked()
    assert window.pages.currentWidget() is window.settings_page

    QTest.mouseClick(window.settings_button, Qt.MouseButton.LeftButton)
    assert not window.settings_button.isChecked()
    assert window.pages.currentWidget() is window.empty_state


def test_settings_button_is_at_the_bottom_of_the_sidebar(qt_app: QApplication) -> None:
    window = MainWindow()
    window.show()

    button = window.settings_button
    bottom = button.mapTo(window.sidebar, button.rect().bottomLeft()).y()
    assert window.sidebar.height() - bottom < 20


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


def test_settings_fit_in_the_smallest_window(qt_app: QApplication) -> None:
    window = MainWindow()
    window.settings_page.show_data_folder(Path("C:/Users/A Long User Name/AppData/Local/Screener"))
    window.show()
    window.resize(window.minimumSize())
    window.settings_button.click()

    for row in range(window.settings_page.nav.count()):
        window.settings_page.nav.setCurrentRow(row)
        page = window.settings_page.pages.currentWidget()
        assert page is not None
        for label in page.findChildren(QLabel):
            if label.wordWrap():
                # Every line of the wrapped text fits in the label's height.
                assert label.heightForWidth(label.width()) <= label.height(), label.text()
            else:
                assert label.sizeHint().width() <= label.width(), label.text()
        for control in page.findChildren(QPushButton):
            right = control.mapTo(window, control.rect().topRight()).x()
            assert right < window.width(), control.text()
