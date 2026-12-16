"""The main application window."""

from PySide6.QtCore import QByteArray, Signal
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QMainWindow, QVBoxLayout, QWidget

from screener.ui.empty_state import EmptyState
from screener.ui.gradient_background import GradientBackground

SIDEBAR_WIDTH = 260


class MainWindow(QMainWindow):
    """A sidebar for screenshots on the left, and the selected content on the right."""

    closed = Signal()
    """The user closed the window. It is only hidden, Screener keeps running."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Screener")
        self.resize(1100, 700)
        self.setMinimumSize(720, 480)

        # The style sheet finds widgets by these object names, like an id in CSS.
        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(SIDEBAR_WIDTH)

        # The content sits on top of the gradient, which fills the rest of the window.
        self.content = EmptyState()
        self.content_area = GradientBackground()
        content_layout = QVBoxLayout(self.content_area)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.addWidget(self.content)

        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.sidebar)
        # Stretch 1 gives all remaining width to the content.
        layout.addWidget(self.content_area, stretch=1)

        central = QWidget()
        central.setLayout(layout)
        self.setCentralWidget(central)

    def closeEvent(self, event: QCloseEvent) -> None:
        """Called by Qt when the user closes the window."""
        super().closeEvent(event)
        self.closed.emit()

    def saved_geometry(self) -> str:
        """The size, position and maximized state, as text that can be stored in the settings."""
        return bytes(self.saveGeometry().toBase64().data()).decode("ascii")

    def restore_saved_geometry(self, text: str) -> bool:
        """Go back to the size and position from saved_geometry.

        Returns False, and changes nothing, if the text isn't a saved geometry. If the screen it
        was saved on is gone, Qt moves the window onto a screen that exists.
        """
        return self.restoreGeometry(QByteArray.fromBase64(text.encode()))

    def show_in_front(self) -> None:
        """Show the window above other windows, even if it was hidden or minimized."""
        if self.isMinimized():
            self.showNormal()
        else:
            self.show()
        self.raise_()
        self.activateWindow()
