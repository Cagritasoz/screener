"""The soft colored glow behind the content area."""

from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QRadialGradient
from PySide6.QtWidgets import QWidget

from screener.ui.theme import BACKGROUND

# Where the glow fades out completely, as a share of the ellipse's size.
FADE_END = 0.72


@dataclass(frozen=True)
class Glow:
    """One ellipse of color. Positions and sizes are shares of the widget's width and height."""

    center_x: float
    center_y: float
    radius_x: float
    radius_y: float
    color: QColor


# The "Normal" gradient from docs/design/mockup.html.
GLOWS = (
    Glow(0.15, 0.00, 0.65, 0.50, QColor(66, 133, 244, 77)),  # blue, top left
    Glow(0.88, 0.04, 0.60, 0.50, QColor(155, 114, 203, 71)),  # violet, top right
    Glow(0.55, 1.00, 0.55, 0.40, QColor(217, 101, 112, 31)),  # rose, bottom
)


class GradientBackground(QWidget):
    """Paints the dark background with colored glows, then shows its child widgets on top."""

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), BACKGROUND)
        for glow in GLOWS:
            self._paint_glow(painter, glow)
        painter.end()

    def _paint_glow(self, painter: QPainter, glow: Glow) -> None:
        # Qt's radial gradients are circles. Drawing a circle of radius 1 in a stretched
        # coordinate system turns it into an ellipse.
        painter.save()
        painter.translate(glow.center_x * self.width(), glow.center_y * self.height())
        painter.scale(glow.radius_x * self.width(), glow.radius_y * self.height())

        gradient = QRadialGradient(QPointF(0, 0), 1)
        gradient.setColorAt(0, glow.color)
        transparent = QColor(glow.color)
        transparent.setAlpha(0)
        gradient.setColorAt(FADE_END, transparent)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawRect(QRectF(-1, -1, 2, 2))
        painter.restore()
