"""Tests for the on/off switch."""

import pytest
from PySide6.QtCore import QAbstractAnimation, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from screener.ui.theme import ACCENT, BACKGROUND
from screener.ui.toggle_switch import OFF_KNOB, OFF_TRACK, SLIDE_MS, ToggleSwitch, blend


def color_at(switch: ToggleSwitch, x: int) -> QColor:
    """Return the color at a point on the middle line of the switch."""
    return switch.grab().toImage().pixelColor(x, switch.height() // 2)


def test_starts_off_and_a_click_turns_it_on(qt_app: QApplication) -> None:
    switch = ToggleSwitch()
    changes: list[bool] = []
    switch.toggled.connect(changes.append)

    assert not switch.isChecked()
    QTest.mouseClick(switch, Qt.MouseButton.LeftButton)

    assert switch.isChecked()
    assert changes == [True]


def test_space_key_changes_it(qt_app: QApplication) -> None:
    switch = ToggleSwitch()

    QTest.keyClick(switch, Qt.Key.Key_Space)

    assert switch.isChecked()


@pytest.mark.parametrize(
    ("on", "left", "right"),
    [(False, OFF_KNOB, OFF_TRACK), (True, ACCENT, BACKGROUND)],
)
def test_knob_moves_to_the_right_when_on(
    qt_app: QApplication, on: bool, left: QColor, right: QColor
) -> None:
    switch = ToggleSwitch()
    switch.setChecked(on)

    # Points in the left and right part of the track.
    assert color_at(switch, 12) == left
    assert color_at(switch, 32) == right


def finish_slide(switch: ToggleSwitch) -> None:
    """Let Qt run until the knob stops. PySide6 has no QTest.qWaitFor, so wait in small steps."""
    for _ in range(50):
        if switch.slide.state() == QAbstractAnimation.State.Stopped:
            return
        QTest.qWait(20)
    raise AssertionError("The knob never stopped")


def test_knob_slides_when_visible(qt_app: QApplication) -> None:
    switch = ToggleSwitch()
    switch.show()
    positions: list[float] = []
    switch.slide.valueChanged.connect(positions.append)

    QTest.mouseClick(switch, Qt.MouseButton.LeftButton)

    # The setting is on at once, but the knob hasn't moved yet.
    assert switch.isChecked()
    assert color_at(switch, 32) == OFF_TRACK

    finish_slide(switch)
    assert color_at(switch, 32) == BACKGROUND
    # Several steps in between, always moving right.
    steps = [position for position in positions if 0 < position < 1]
    assert len(steps) >= 3
    assert positions == sorted(positions)


def test_second_quick_click_turns_the_knob_around(qt_app: QApplication) -> None:
    switch = ToggleSwitch()
    switch.show()

    switch.click()
    QTest.qWait(SLIDE_MS // 2)
    switch.click()
    finish_slide(switch)

    assert not switch.isChecked()
    assert color_at(switch, 12) == OFF_KNOB


def test_blend() -> None:
    black, white = QColor(0, 0, 0), QColor(255, 255, 255)

    assert blend(black, white, 0.0) == black
    assert blend(black, white, 1.0) == white
    assert blend(black, white, 0.5) == QColor(128, 128, 128)
