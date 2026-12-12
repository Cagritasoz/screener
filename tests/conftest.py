"""Fixtures shared by all tests."""

import os

import pytest
from PySide6.QtWidgets import QApplication

# Run Qt without opening real windows. This must be set before QApplication is created.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="session")
def qt_app() -> QApplication:
    """Provide the single QApplication that Qt allows per process."""
    return QApplication([])
