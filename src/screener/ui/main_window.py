"""The main application window."""

from PySide6.QtWidgets import QFrame, QHBoxLayout, QMainWindow, QVBoxLayout, QWidget

from screener.ui.empty_state import EmptyState
from screener.ui.gradient_background import GradientBackground

SIDEBAR_WIDTH = 260


class MainWindow(QMainWindow):
    """A sidebar for screenshots on the left, and the selected content on the right."""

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

    def show_in_front(self) -> None:
        """Show the window above other windows, even if it was hidden or minimized."""
        if self.isMinimized():
            self.showNormal()
        else:
            self.show()
        self.raise_()
        self.activateWindow()
