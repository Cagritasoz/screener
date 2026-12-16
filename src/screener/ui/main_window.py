"""The main application window."""

from PySide6.QtWidgets import QFrame, QHBoxLayout, QMainWindow, QWidget

from screener.ui.empty_state import EmptyState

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

        self.content = EmptyState()

        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.sidebar)
        # Stretch 1 gives all remaining width to the content.
        layout.addWidget(self.content, stretch=1)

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
