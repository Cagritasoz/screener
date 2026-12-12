"""Application entry point: creates the objects and connects them."""

import asyncio
import sys

from PySide6.QtWidgets import QApplication
from qasync import QEventLoop

from screener.ui.main_window import MainWindow


async def run(app: QApplication) -> None:
    """Show the window and wait until the user quits."""
    quit_event = asyncio.Event()

    window = MainWindow()
    window.quit_requested.connect(quit_event.set)
    app.lastWindowClosed.connect(quit_event.set)
    window.show()

    await quit_event.wait()


def main() -> int:
    """Run Screener until the user quits, and return the exit code."""
    app = QApplication(sys.argv)
    app.setApplicationName("Screener")
    app.setQuitOnLastWindowClosed(False)

    asyncio.run(run(app), loop_factory=lambda: QEventLoop(app))
    return 0


if __name__ == "__main__":
    sys.exit(main())
