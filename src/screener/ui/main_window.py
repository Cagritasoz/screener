"""The main application window."""

from PySide6.QtCore import QByteArray, QSize, Qt, Signal
from PySide6.QtGui import QCloseEvent, QIcon
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from screener.ui.empty_state import EmptyState
from screener.ui.gradient_background import GradientBackground
from screener.ui.icons import SETTINGS_ICON_PATH
from screener.ui.settings_page import SettingsPage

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

        # A checkable button stays pressed while the settings are open.
        # Qt has no setting for the gap between icon and text, so a space widens it.
        self.settings_button = QPushButton(QIcon(str(SETTINGS_ICON_PATH)), " Settings")
        self.settings_button.setObjectName("settingsButton")
        self.settings_button.setAccessibleName("Settings")
        self.settings_button.setCheckable(True)
        self.settings_button.setIconSize(QSize(16, 16))
        self.settings_button.setCursor(Qt.CursorShape.PointingHandCursor)
        footer = QFrame()
        footer.setObjectName("sidebarFooter")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(12, 10, 12, 10)
        footer_layout.addWidget(self.settings_button)
        footer_layout.addStretch()
        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        # The screenshot list will fill this space. For now it pushes the footer to the bottom.
        sidebar_layout.addStretch()
        sidebar_layout.addWidget(footer)

        # Shows one page at a time, like CardLayout in Swing.
        self.empty_state = EmptyState()
        self.settings_page = SettingsPage()
        self.pages = QStackedWidget()
        self.pages.addWidget(self.empty_state)
        self.pages.addWidget(self.settings_page)
        self.settings_button.toggled.connect(self._show_settings)

        # The pages sit on top of the gradient, which fills the rest of the window.
        self.content_area = GradientBackground()
        content_layout = QVBoxLayout(self.content_area)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.addWidget(self.pages)

        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.sidebar)
        # Stretch 1 gives all remaining width to the content.
        layout.addWidget(self.content_area, stretch=1)

        central = QWidget()
        central.setLayout(layout)
        self.setCentralWidget(central)

    def _show_settings(self, show: bool) -> None:
        self.pages.setCurrentWidget(self.settings_page if show else self.empty_state)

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
