"""Application entry point: creates the objects and connects them."""

import asyncio
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication
from qasync import QEventLoop

from screener.ui.main_window import MainWindow
from screener.ui.tray_icon import TrayIcon

ICON_PATH = Path(__file__).parent / "ui" / "icons" / "screener.svg"


async def run(app: QApplication) -> None:
    """Show the window and tray icon, and wait until the user quits."""
    quit_event = asyncio.Event()

    icon = QIcon(str(ICON_PATH))
    app.setWindowIcon(icon)

    window = MainWindow()
    window.quit_requested.connect(quit_event.set)

    tray_icon = TrayIcon(icon)
    tray_icon.open_requested.connect(window.show_in_front)
    tray_icon.quit_requested.connect(quit_event.set)

    tray_icon.show()
    window.show()

    await quit_event.wait()

    tray_icon.hide()
    window.hide()


def main() -> int:
    """Run Screener until the user quits, and return the exit code."""
    app = QApplication(sys.argv)
    app.setApplicationName("Screener")
    app.setQuitOnLastWindowClosed(False)

    asyncio.run(run(app), loop_factory=lambda: QEventLoop(app))
    return 0


if __name__ == "__main__":
    sys.exit(main())
