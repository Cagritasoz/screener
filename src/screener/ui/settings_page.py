"""The settings, shown in place of the conversation while they are open."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from screener.domain.settings import Settings
from screener.ui.toggle_switch import ToggleSwitch

NAV_WIDTH = 190
ROWS_MAX_WIDTH = 640


class SettingsPage(QWidget):
    """A list of pages on the left, and the settings of the selected page on the right.

    This class only shows settings and reports changes. It doesn't save anything itself.
    """

    start_hidden_changed = Signal(bool)

    def __init__(self) -> None:
        super().__init__()
        self.start_hidden = ToggleSwitch()
        # A signal can be connected to another signal, which passes the value on.
        self.start_hidden.toggled.connect(self.start_hidden_changed)

        heading = QLabel("Settings")
        heading.setObjectName("settingsHeading")
        self.nav = QListWidget()
        self.nav.setObjectName("settingsNav")
        nav_panel = QFrame()
        nav_panel.setObjectName("settingsNavPanel")
        nav_panel.setFixedWidth(NAV_WIDTH)
        nav_layout = QVBoxLayout(nav_panel)
        nav_layout.setContentsMargins(10, 24, 10, 24)
        nav_layout.addWidget(heading)
        nav_layout.addWidget(self.nav)

        self.pages = QStackedWidget()
        self._add_page(
            "General",
            "How Screener starts and runs.",
            [
                setting_row(
                    "Start hidden in the tray",
                    "Don't open this window when Screener starts.",
                    self.start_hidden,
                )
            ],
        )
        self.nav.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.nav.setCurrentRow(0)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(nav_panel)
        layout.addWidget(self.pages, stretch=1)

    def show_settings(self, settings: Settings) -> None:
        """Set every control to the value in the settings."""
        self.start_hidden.setChecked(settings.start_hidden)

    def _add_page(self, title: str, subtitle: str, rows: list[QFrame]) -> None:
        title_label = QLabel(title)
        title_label.setObjectName("settingsTitle")
        subtitle_label = QLabel(subtitle)
        subtitle_label.setObjectName("settingsSubtitle")

        content = QWidget()
        content.setMaximumWidth(ROWS_MAX_WIDTH)
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        content_layout.addWidget(title_label)
        content_layout.addSpacing(4)
        content_layout.addWidget(subtitle_label)
        content_layout.addSpacing(12)
        for row in rows:
            content_layout.addWidget(row)
        content_layout.addStretch()

        # The rows grow with the window up to their maximum width, and the stretch takes the rest.
        page = QWidget()
        page_layout = QHBoxLayout(page)
        page_layout.setContentsMargins(36, 24, 36, 24)
        page_layout.addWidget(content, stretch=1)
        page_layout.addStretch()

        self.pages.addWidget(page)
        self.nav.addItem(title)


def setting_row(title: str, description: str, control: QWidget) -> QFrame:
    """Return one setting: its name and description on the left, its control on the right."""
    title_label = QLabel(title)
    description_label = QLabel(description)
    description_label.setObjectName("settingDescription")
    # Screen readers announce the control by the setting's name.
    control.setAccessibleName(title)

    text = QVBoxLayout()
    text.setSpacing(2)
    text.addWidget(title_label)
    text.addWidget(description_label)

    row = QFrame()
    row.setObjectName("settingRow")
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 14, 0, 14)
    layout.setSpacing(16)
    layout.addLayout(text, stretch=1)
    layout.addWidget(control)
    return row
