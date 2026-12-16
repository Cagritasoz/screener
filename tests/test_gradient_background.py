"""Tests for the gradient behind the content."""

import pytest
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from screener.ui.gradient_background import GradientBackground
from screener.ui.theme import BACKGROUND

WIDTH, HEIGHT = 800, 500


@pytest.fixture
def image(qt_app: QApplication) -> QImage:
    background = GradientBackground()
    background.resize(WIDTH, HEIGHT)
    return background.grab().toImage()


def tint(color: QColor) -> tuple[int, int, int]:
    """Return how much each channel differs from the plain background."""
    return (
        color.red() - BACKGROUND.red(),
        color.green() - BACKGROUND.green(),
        color.blue() - BACKGROUND.blue(),
    )


def test_top_left_glows_blue(image: QImage) -> None:
    red, _, blue = tint(image.pixelColor(int(WIDTH * 0.15), 0))

    assert blue > 30
    assert blue > red


def test_top_right_glows_violet(image: QImage) -> None:
    red, green, blue = tint(image.pixelColor(int(WIDTH * 0.88), int(HEIGHT * 0.04)))

    assert red > 20
    assert blue > 20
    assert red > green


def test_bottom_glows_slightly_rose(image: QImage) -> None:
    red, _, blue = tint(image.pixelColor(int(WIDTH * 0.55), HEIGHT - 1))

    assert 5 < red < 40
    assert red > blue


def test_middle_stays_plain(image: QImage) -> None:
    assert image.pixelColor(WIDTH // 2, HEIGHT // 2) == BACKGROUND
