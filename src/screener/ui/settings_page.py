"""The settings, shown in place of the conversation while they are open."""

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from screener.domain.hotkey import Hotkey
from screener.domain.settings import Settings
from screener.ui.hotkey_button import HotkeyButton
from screener.ui.toggle_switch import ToggleSwitch

NAV_WIDTH = 190
ROWS_MAX_WIDTH = 640

# An invisible character where a line may break. Qt only wraps text at spaces otherwise.
ZERO_WIDTH_SPACE = "\u200b"

HOTKEY_DESCRIPTION = "Starts a capture from any program."
RECORDING_DESCRIPTION = "Hold two of Win, Ctrl, Alt and Shift, then press a key. Esc cancels."


class SettingsPage(QWidget):
    """A list of pages on the left, and the settings of the selected page on the right.

    This class only shows settings and reports changes. It doesn't save anything itself.
    """

    capture_hotkey_changed = Signal(object)
    """A new, valid Hotkey was recorded. Show the saved one afterwards with show_hotkey."""
    start_hidden_changed = Signal(bool)
    detailed_logging_changed = Signal(bool)
    open_data_folder_requested = Signal()
    open_log_folder_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        # A signal can be connected to another signal, which passes the value on.
        self.capture_hotkey = HotkeyButton()
        self.capture_hotkey.setObjectName("hotkeyButton")
        # setting_row leaves buttons their own text, but this one only shows keys.
        self.capture_hotkey.setAccessibleName("Capture hotkey")
        self.capture_hotkey.recorded.connect(self.capture_hotkey_changed)
        self.capture_hotkey.recording_changed.connect(self._on_recording_changed)
        self.capture_hotkey.rejected.connect(self.show_hotkey_problem)
        self.hotkey_description = QLabel(HOTKEY_DESCRIPTION)
        self.start_hidden = ToggleSwitch()
        self.start_hidden.toggled.connect(self.start_hidden_changed)
        self.detailed_logging = ToggleSwitch()
        self.detailed_logging.toggled.connect(self.detailed_logging_changed)

        self.open_data_folder = button("Open folder")
        self.open_data_folder.clicked.connect(self.open_data_folder_requested)
        self.open_log_folder = button("Open log folder")
        self.open_log_folder.clicked.connect(self.open_log_folder_requested)

        self.data_folder = QLabel()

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
                setting_row("Capture hotkey", self.capture_hotkey, self.hotkey_description),
                setting_row(
                    "Start hidden in the tray",
                    self.start_hidden,
                    "Don't open this window when Screener starts.",
                ),
            ],
        )
        self._add_page(
            "Storage",
            "Where your screenshots and logs are kept.",
            [setting_row("Data folder", self.open_data_folder, self.data_folder)],
        )
        self._add_page(
            "Advanced",
            "For finding problems.",
            [
                setting_row(
                    "Detailed logging",
                    self.detailed_logging,
                    "Writes more information to the log file. Never screenshots, answers or keys.",
                ),
                setting_row("Log files", self.open_log_folder),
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
        self.capture_hotkey.show_hotkey(Hotkey.parse(settings.capture_hotkey))
        self.start_hidden.setChecked(settings.start_hidden)
        self.detailed_logging.setChecked(settings.detailed_logging)

    def show_hotkey(self, hotkey: Hotkey) -> None:
        """Show the saved capture hotkey. A problem with it is shown with show_hotkey_problem."""
        self.capture_hotkey.show_hotkey(hotkey)

    def show_hotkey_problem(self, message: str) -> None:
        """Explain below the hotkey why the keys can't be used, until recording starts again."""
        self._set_hotkey_description(message, problem=True)

    def show_data_folder(self, path: Path) -> None:
        """Show where Screener keeps its files."""
        # A path has almost no spaces, so let it wrap after each folder name in a narrow window.
        # This makes copied text contain invisible characters, so the tooltip shows the plain path.
        self.data_folder.setText(str(path).replace("\\", "\\" + ZERO_WIDTH_SPACE))
        self.data_folder.setToolTip(str(path))

    def _on_recording_changed(self, recording: bool) -> None:
        self._set_hotkey_description(
            RECORDING_DESCRIPTION if recording else HOTKEY_DESCRIPTION, problem=False
        )

    def _set_hotkey_description(self, text: str, problem: bool) -> None:
        self.hotkey_description.setText(text)
        # The style sheet colors it with [problem="true"], and reads the property on polish.
        self.hotkey_description.setProperty("problem", problem)
        self.hotkey_description.style().unpolish(self.hotkey_description)
        self.hotkey_description.style().polish(self.hotkey_description)

    def _add_page(self, title: str, subtitle: str, rows: list[QFrame]) -> None:
        title_label = QLabel(title)
        title_label.setObjectName("settingsTitle")
        subtitle_label = QLabel(subtitle)
        subtitle_label.setObjectName("settingsSubtitle")
        subtitle_label.setWordWrap(True)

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


def button(text: str) -> QPushButton:
    """Return a button for an action in the settings, such as opening a folder."""
    result = QPushButton(text)
    result.setCursor(Qt.CursorShape.PointingHandCursor)
    return result


def setting_row(title: str, control: QWidget, description: str | QLabel | None = None) -> QFrame:
    """Return one setting: its name and description on the left, its control on the right.

    The description can be a label, so the page can change its text later.
    """
    # Screen readers announce a switch by the setting's name. Buttons keep their own text.
    if not isinstance(control, QPushButton):
        control.setAccessibleName(title)

    # Long text continues on the next line instead of being cut off, in a narrow window or with
    # a larger text size in Windows.
    title_label = QLabel(title)
    title_label.setWordWrap(True)
    text = QVBoxLayout()
    text.setSpacing(2)
    text.addWidget(title_label)
    if description is not None:
        label = QLabel(description) if isinstance(description, str) else description
        label.setObjectName("settingDescription")
        label.setWordWrap(True)
        text.addWidget(label)

    row = QFrame()
    row.setObjectName("settingRow")
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 14, 0, 14)
    layout.setSpacing(16)
    layout.addLayout(text, stretch=1)
    layout.addWidget(control)
    return row
