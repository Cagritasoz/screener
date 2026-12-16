"""What the window shows before the first screenshot."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from screener.ui.icons import app_icon

ICON_SIZE = 72


class EmptyState(QWidget):
    """Explains how to take the first screenshot."""

    def __init__(self) -> None:
        super().__init__()
        icon = QLabel()
        icon.setPixmap(app_icon().pixmap(ICON_SIZE, ICON_SIZE))

        self.title = QLabel("No screenshots yet")
        self.title.setObjectName("emptyTitle")

        self.text = QLabel(
            "Press your hotkey anywhere and drag over a question.\n"
            "The answer appears here and on your phone."
        )
        self.text.setObjectName("emptyText")

        layout = QVBoxLayout(self)
        # Stretches above and below push the content to the vertical center.
        layout.addStretch()
        for widget in (icon, self.title, self.text):
            layout.addWidget(widget, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch()
        layout.setSpacing(10)
        self.text.setAlignment(Qt.AlignmentFlag.AlignHCenter)
