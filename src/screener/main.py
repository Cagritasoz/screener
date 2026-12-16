"""Application entry point: creates the objects and connects them."""

import asyncio
import getpass
import logging
import platform
import sys
from importlib.metadata import version
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox
from qasync import QEventLoop

from screener.infrastructure.log_setup import allow_rotation, configure_logging
from screener.infrastructure.paths import data_dir
from screener.infrastructure.single_instance import (
    SingleInstance,
    SingleInstanceError,
    StartResult,
)
from screener.ui.main_window import MainWindow
from screener.ui.theme import apply_theme
from screener.ui.tray_icon import TrayIcon

ICON_PATH = Path(__file__).parent / "ui" / "icons" / "screener.svg"

logger = logging.getLogger(__name__)


async def run(app: QApplication, instance: SingleInstance) -> None:
    """Show the window and tray icon, and wait until the user quits."""
    quit_event = asyncio.Event()

    icon = QIcon(str(ICON_PATH))
    app.setWindowIcon(icon)

    window = MainWindow()
    window.quit_requested.connect(quit_event.set)

    tray_icon = TrayIcon(icon)
    tray_icon.open_requested.connect(window.show_in_front)
    tray_icon.quit_requested.connect(quit_event.set)

    instance.show_requested.connect(window.show_in_front)

    tray_icon.show()
    window.show()

    await quit_event.wait()

    tray_icon.hide()
    window.hide()


def main() -> int:
    """Run Screener until the user quits, or show the copy that is already running."""
    app = QApplication(sys.argv)
    app.setApplicationName("Screener")
    app.setQuitOnLastWindowClosed(False)
    apply_theme(app)

    log_file = configure_logging(data_dir() / "logs")

    instance = SingleInstance(f"Screener-{getpass.getuser()}")
    try:
        result = instance.start()
    except SingleInstanceError as error:
        logger.error("Could not start: %s", error)
        QMessageBox.critical(None, "Screener", f"Screener couldn't start.\n\n{error}")
        return 1
    if result is StartResult.NOTIFIED:
        return 0
    if result is StartResult.NO_ANSWER:
        logger.error("Could not start: the running copy did not answer")
        QMessageBox.warning(
            None,
            "Screener",
            "Screener is already running but isn't responding.\n"
            "End it in Task Manager, then start it again.",
        )
        return 1

    # Allow rotation for first running instance.
    allow_rotation(log_file)
    logger.info("Screener %s started on %s", version("screener"), platform.platform())
    try:
        asyncio.run(run(app, instance), loop_factory=lambda: QEventLoop(app))
    finally:
        instance.close()
    logger.info("Screener stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
