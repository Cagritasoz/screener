"""Tests for the tray icon."""

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from screener.ui.tray_icon import TrayIcon


def test_menu_requests_open_and_quit(qt_app: QApplication) -> None:
    tray_icon = TrayIcon(QIcon())
    requests: list[str] = []
    tray_icon.open_requested.connect(lambda: requests.append("open"))
    tray_icon.quit_requested.connect(lambda: requests.append("quit"))

    tray_icon.open_action.trigger()
    tray_icon.quit_action.trigger()

    assert requests == ["open", "quit"]


def test_only_left_click_requests_open(qt_app: QApplication) -> None:
    tray_icon = TrayIcon(QIcon())
    requests: list[str] = []
    tray_icon.open_requested.connect(lambda: requests.append("open"))

    tray_icon.activated.emit(QSystemTrayIcon.ActivationReason.Context)
    assert requests == []

    tray_icon.activated.emit(QSystemTrayIcon.ActivationReason.Trigger)
    assert requests == ["open"]
