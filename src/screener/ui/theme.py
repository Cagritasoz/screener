"""Screener's dark look: the style, colors and font used by every window."""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

STYLE_SHEET_PATH = Path(__file__).parent / "theme.qss"

BACKGROUND = QColor("#131314")
TEXT = QColor("#ececec")
MUTED_TEXT = QColor("#6b6b70")
FIELD = QColor("#1e1f20")
BUTTON = QColor("#232325")
ACCENT = QColor("#8ab4f8")


def apply_theme(app: QApplication) -> None:
    """Give the whole application the dark look. Call it before creating any window."""
    # Fusion draws every widget itself and follows style sheets reliably. The default Windows 11
    # style leaves some parts to Windows, which ignores our colors.
    app.setStyle("Fusion")

    # Dark mode also makes Windows draw the title bar dark.
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark)

    # The palette colors everything the style sheet doesn't mention, such as dialog text.
    app.setPalette(dark_palette())
    app.setFont(QFont("Segoe UI", 10))

    # The style sheet comes last, because it overrides the palette where both set a color.
    app.setStyleSheet(STYLE_SHEET_PATH.read_text(encoding="utf-8"))


def dark_palette() -> QPalette:
    """Return the colors Qt uses when a style sheet doesn't say otherwise."""
    palette = QPalette()
    roles = {
        QPalette.ColorRole.Window: BACKGROUND,
        QPalette.ColorRole.WindowText: TEXT,
        QPalette.ColorRole.Base: FIELD,
        QPalette.ColorRole.AlternateBase: BUTTON,
        QPalette.ColorRole.Text: TEXT,
        QPalette.ColorRole.PlaceholderText: MUTED_TEXT,
        QPalette.ColorRole.Button: BUTTON,
        QPalette.ColorRole.ButtonText: TEXT,
        QPalette.ColorRole.ToolTipBase: BUTTON,
        QPalette.ColorRole.ToolTipText: TEXT,
        QPalette.ColorRole.Highlight: ACCENT,
        QPalette.ColorRole.HighlightedText: BACKGROUND,
        QPalette.ColorRole.Link: ACCENT,
    }
    for role, color in roles.items():
        palette.setColor(role, color)

    # Disabled controls use dimmer text.
    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
    ):
        palette.setColor(QPalette.ColorGroup.Disabled, role, MUTED_TEXT)
    return palette
