"""Hands things over to Windows, such as opening a folder in File Explorer."""

import logging
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices

logger = logging.getLogger(__name__)


def open_folder(path: Path) -> None:
    """Open the folder in File Explorer, creating it first if it doesn't exist yet."""
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        logger.warning("Could not create the folder to open it: %s", error)
        return
    # Windows opens a folder URL with the program the user has chosen for folders, normally File
    # Explorer. Like Desktop.getDesktop().open(file) in Java.
    if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
        logger.warning("Windows could not open the folder %s", path)
