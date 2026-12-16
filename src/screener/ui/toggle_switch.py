"""An on/off switch, like the ones in Windows Settings."""

from PySide6.QtCore import QEasingCurve, QRectF, QSize, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QAbstractButton, QWidget

from screener.ui.theme import ACCENT, BACKGROUND, TEXT

OFF_TRACK = QColor("#3a3a3d")
OFF_KNOB = QColor("#c8c8cc")

# The track is 40 x 22 px. The 2 px around it leave room for the keyboard focus ring.
SIZE = QSize(44, 26)
TRACK = QRectF(2, 2, 40, 22)
KNOB_SIZE = 16
KNOB_GAP = 3

# About as fast as the switches in Windows 11.
SLIDE_MS = 150


class ToggleSwitch(QAbstractButton):
    """A checkable button drawn as a switch. Click it or press Space to change it.

    QAbstractButton already handles clicks, the keyboard, checked state and the toggled signal, so
    this class only draws it, and slides the knob when it changes.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(SIZE)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        # Reachable with Tab, but a mouse click doesn't leave a focus ring behind.
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

        # Where the knob is drawn: 0.0 is fully off, 1.0 is fully on. The checked state changes at
        # once, and this value follows it over SLIDE_MS.
        self._position = 0.0
        # Produces values between a start and an end over time, slow at both ends. Like a Swing
        # Timer that computes each step for us.
        self.slide = QVariantAnimation(self)
        self.slide.setDuration(SLIDE_MS)
        self.slide.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self.slide.valueChanged.connect(self._move_knob)
        self.toggled.connect(self._start_slide)

    def sizeHint(self) -> QSize:
        return SIZE

    def _start_slide(self, on: bool) -> None:
        end = 1.0 if on else 0.0
        self.slide.stop()
        if not self.isVisible():
            # Nobody would see it, for example when the settings are loaded at startup.
            self._move_knob(end)
            return
        # Starting from the current position lets a second quick click turn the knob around.
        self.slide.setStartValue(self._position)
        self.slide.setEndValue(end)
        self.slide.start()

    def _move_knob(self, position: float) -> None:
        self._position = position
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        if self.hasFocus():
            painter.setPen(QPen(TEXT, 1))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            ring = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
            painter.drawRoundedRect(ring, ring.height() / 2, ring.height() / 2)

        # The colors change along with the knob, so the switch fades from gray to blue.
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(blend(OFF_TRACK, ACCENT, self._position))
        painter.drawRoundedRect(TRACK, TRACK.height() / 2, TRACK.height() / 2)

        off_left = TRACK.left() + KNOB_GAP
        on_left = TRACK.right() - KNOB_GAP - KNOB_SIZE
        left = off_left + (on_left - off_left) * self._position
        painter.setBrush(blend(OFF_KNOB, BACKGROUND, self._position))
        painter.drawEllipse(QRectF(left, TRACK.top() + KNOB_GAP, KNOB_SIZE, KNOB_SIZE))


def blend(start: QColor, end: QColor, amount: float) -> QColor:
    """Return the color amount of the way from start to end, where amount is 0.0 to 1.0."""
    return QColor(
        round(start.red() + (end.red() - start.red()) * amount),
        round(start.green() + (end.green() - start.green()) * amount),
        round(start.blue() + (end.blue() - start.blue()) * amount),
    )
