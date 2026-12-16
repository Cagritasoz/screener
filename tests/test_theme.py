"""Tests for the dark theme."""

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QFrame

from screener.ui.main_window import MainWindow
from screener.ui.settings_page import SettingsPage
from screener.ui.theme import BACKGROUND, STYLE_SHEET_PATH, apply_theme, dark_palette


def test_theme_is_dark(qt_app: QApplication) -> None:
    apply_theme(qt_app)

    # Tests run without a screen, where Qt ignores the color scheme, so the dark title bar is
    # checked by hand on a real desktop.
    style_sheet = qt_app.styleSheet()
    assert style_sheet == STYLE_SHEET_PATH.read_text(encoding="utf-8")

    # While a style sheet is active, Qt hides the real style behind an unnamed wrapper.
    qt_app.setStyleSheet("")
    try:
        assert qt_app.style().name() == "fusion"
    finally:
        qt_app.setStyleSheet(style_sheet)


def test_window_background_is_dark(qt_app: QApplication) -> None:
    apply_theme(qt_app)
    window = MainWindow()
    image = window.grab().toImage()

    # The middle of the content area has no glow, and the sidebar is dark too.
    content_middle = window.content_area.geometry().center()
    assert image.pixelColor(content_middle.x(), content_middle.y() + 120) == BACKGROUND
    assert image.pixelColor(2, 2).lightness() < 40


def test_text_is_lighter_than_the_background() -> None:
    palette = dark_palette()

    text = palette.color(QPalette.ColorRole.WindowText)
    background = palette.color(QPalette.ColorRole.Window)
    assert text.lightness() - background.lightness() > 150
    assert palette.color(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text) != QColor(text)


def test_settings_have_dividing_lines(qt_app: QApplication) -> None:
    apply_theme(qt_app)
    page = SettingsPage()

    # A style sheet border becomes part of the frame's margins. Qt ignores some border shorthands,
    # which would leave these at 0.
    nav_panel = page.findChild(QFrame, "settingsNavPanel")
    row = page.findChild(QFrame, "settingRow")
    assert nav_panel is not None
    assert row is not None
    nav_panel.ensurePolished()
    row.ensurePolished()
    assert nav_panel.contentsMargins().right() == 1
    assert row.contentsMargins().bottom() == 1
