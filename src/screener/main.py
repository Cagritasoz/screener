"""Application entry point: creates the objects and connects them."""

import sys

from PySide6.QtWidgets import QApplication

from screener.ui.main_window import MainWindow


def main() -> int:
    """Run Screener until the user quits, and return the exit code."""
    app = QApplication(sys.argv)
    app.setApplicationName("Screener")

    window = MainWindow()
    window.quit_requested.connect(app.quit)
    window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
