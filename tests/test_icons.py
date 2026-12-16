"""Tests for the app icon."""

import pytest
from PySide6.QtGui import QIcon, QImage
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

from screener.ui.icons import LARGE_ICON_PATH, SMALL_ICON_PATH, SMALL_SIZES, app_icon, render


def drawn(path: str, size: int) -> QImage:
    return render(QSvgRenderer(path), size).toImage()


@pytest.mark.parametrize("path", [LARGE_ICON_PATH, SMALL_ICON_PATH])
def test_icon_files_are_valid(qt_app: QApplication, path: object) -> None:
    assert QSvgRenderer(str(path)).isValid()


@pytest.mark.parametrize("size", SMALL_SIZES)
def test_small_sizes_use_the_simple_drawing(qt_app: QApplication, size: int) -> None:
    image = app_icon().pixmap(size, size).toImage()

    assert image == drawn(str(SMALL_ICON_PATH), size)


@pytest.mark.parametrize("size", [32, 64, 256])
def test_larger_sizes_use_the_detailed_drawing(qt_app: QApplication, size: int) -> None:
    image = app_icon().pixmap(size, size).toImage()

    assert image == QIcon(str(LARGE_ICON_PATH)).pixmap(size, size).toImage()
    assert image != drawn(str(SMALL_ICON_PATH), size)
