"""The main application window."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLabel, QMainWindow, QPushButton, QVBoxLayout, QWidget


class MainWindow(QMainWindow):
    """Shows the application status and lets the user quit."""

    quit_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Screener")
        self.resize(480, 240)

        self.status_label = QLabel("Ready")
        self.quit_button = QPushButton("Quit Screener")
        self.quit_button.clicked.connect(self.quit_requested)

        layout = QVBoxLayout()
        layout.addWidget(self.status_label)
        layout.addWidget(self.quit_button)

        content = QWidget()
        content.setLayout(layout)
        self.setCentralWidget(content)

    def show_in_front(self) -> None:
        """Show the window above other windows, even if it was hidden or minimized."""
        if self.isMinimized():
            self.showNormal()
        else:
            self.show()
        self.raise_()
        self.activateWindow()
