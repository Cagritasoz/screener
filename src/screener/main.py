"""Application entry point: creates the objects and connects them."""

import asyncio
import getpass
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox
from qasync import QEventLoop

from screener.infrastructure.single_instance import (
    SingleInstance,
    SingleInstanceError,
    StartResult,
)
from screener.ui.main_window import MainWindow
from screener.ui.tray_icon import TrayIcon

ICON_PATH = Path(__file__).parent / "ui" / "icons" / "screener.svg"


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

    instance = SingleInstance(f"Screener-{getpass.getuser()}")
    try:
        result = instance.start()
    except SingleInstanceError as error:
        QMessageBox.critical(None, "Screener", f"Screener couldn't start.\n\n{error}")
        return 1
    if result is StartResult.NOTIFIED:
        return 0
    if result is StartResult.NO_ANSWER:
        QMessageBox.warning(
            None,
            "Screener",
            "Screener is already running but isn't responding.\n"
            "End it in Task Manager, then start it again.",
        )
        return 1

    try:
        asyncio.run(run(app, instance), loop_factory=lambda: QEventLoop(app))
    finally:
        instance.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
