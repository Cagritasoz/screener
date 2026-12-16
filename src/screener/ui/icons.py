"""Screener's icon: four selection corners around a camera."""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

ICON_DIR = Path(__file__).parent / "icons"
LARGE_ICON_PATH = ICON_DIR / "screener.svg"
SMALL_ICON_PATH = ICON_DIR / "screener-small.svg"
SETTINGS_ICON_PATH = ICON_DIR / "settings.svg"

# Sizes in pixels that use the simpler drawing. Thin lines disappear at these sizes, which the tray
# and title bar use at 100%, 125% and 150% display scaling.
SMALL_SIZES = (16, 20, 24)


def app_icon() -> QIcon:
    """Return the icon, using the simpler drawing at small sizes."""
    # Qt draws the large SVG at any size it has no exact image for.
    icon = QIcon(str(LARGE_ICON_PATH))
    renderer = QSvgRenderer(str(SMALL_ICON_PATH))
    for size in SMALL_SIZES:
        icon.addPixmap(render(renderer, size))
    return icon


def render(renderer: QSvgRenderer, size: int) -> QPixmap:
    """Draw an SVG into a square image with a transparent background."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return pixmap
