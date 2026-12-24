"""Application entry point: creates the objects and connects them."""

import asyncio
import getpass
import logging
import platform
import sys
from importlib.metadata import version

from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon
from qasync import QEventLoop

from screener.domain.hotkey import Hotkey
from screener.infrastructure.app_id import set_app_id
from screener.infrastructure.global_hotkey import GlobalHotkey, HotkeyTakenError
from screener.infrastructure.log_setup import (
    allow_rotation,
    configure_logging,
    set_detailed_logging,
)
from screener.infrastructure.paths import data_dir, log_dir
from screener.infrastructure.settings_file import SettingsStore
from screener.infrastructure.single_instance import (
    SingleInstance,
    SingleInstanceError,
    StartResult,
)
from screener.ui.desktop import open_folder
from screener.ui.icons import app_icon
from screener.ui.main_window import MainWindow
from screener.ui.theme import apply_theme
from screener.ui.tray_icon import TrayIcon

logger = logging.getLogger(__name__)


async def run(
    app: QApplication, instance: SingleInstance, store: SettingsStore, hotkey: GlobalHotkey
) -> None:
    """Show the window and tray icon, register the hotkey, and wait until the user quits."""
    quit_event = asyncio.Event()

    icon = app_icon()
    app.setWindowIcon(icon)

    window = MainWindow()
    geometry = store.settings.window_geometry
    if geometry is not None and not window.restore_saved_geometry(geometry):
        logger.warning("Could not restore the window's size and position, using the default")

    def save_geometry() -> None:
        store.update(window_geometry=window.saved_geometry())

    window.closed.connect(save_geometry)

    def change_detailed_logging(enabled: bool) -> None:
        store.update(detailed_logging=enabled)
        set_detailed_logging(enabled)
        # Tells anyone reading the log where the extra detail starts or stops.
        logger.info("Detailed logging turned %s", "on" if enabled else "off")

    settings_page = window.settings_page
    settings_page.show_settings(store.settings)
    settings_page.show_data_folder(data_dir())
    settings_page.start_hidden_changed.connect(lambda hidden: store.update(start_hidden=hidden))
    settings_page.detailed_logging_changed.connect(change_detailed_logging)
    settings_page.open_data_folder_requested.connect(lambda: open_folder(data_dir()))
    settings_page.open_log_folder_requested.connect(lambda: open_folder(log_dir()))

    # With the app as its parent, tests can find the tray icon with app.findChild.
    tray_icon = TrayIcon(icon, app)
    tray_icon.open_requested.connect(window.show_in_front)
    tray_icon.quit_requested.connect(quit_event.set)

    instance.show_requested.connect(window.show_in_front)

    tray_icon.show()
    if not store.settings.start_hidden:
        window.show()

    def on_hotkey_pressed() -> None:
        if settings_page.capture_hotkey.is_recording:
            # Windows kept these keys from the button, because they already are the hotkey.
            settings_page.capture_hotkey.stop_recording()
            return
        # Until capturing exists, a press is only logged.
        logger.info("Capture hotkey pressed")

    def change_capture_hotkey(new: Hotkey) -> None:
        problem = register_or_explain(hotkey, new)
        if problem is None:
            store.update(capture_hotkey=str(new))
        else:
            # Windows still has the previous hotkey, if it had one.
            logger.warning("Kept the capture hotkey: %s", problem)
            settings_page.show_hotkey_problem(problem)
        settings_page.show_hotkey(Hotkey.parse(store.settings.capture_hotkey))

    hotkey.pressed.connect(on_hotkey_pressed)
    settings_page.capture_hotkey_changed.connect(change_capture_hotkey)

    try:
        problem = register_or_explain(hotkey, Hotkey.parse(store.settings.capture_hotkey))
        if problem is not None:
            message = f"{problem} Choose another hotkey in Settings."
            logger.warning("No capture hotkey: %s", message)
            tray_icon.showMessage(
                "Capture hotkey unavailable", message, QSystemTrayIcon.MessageIcon.Warning
            )
            settings_page.show_hotkey_problem(problem)
        await quit_event.wait()
    finally:
        # Runs even if the task is cancelled, for example by Ctrl+C or a failing test, so the tray
        # icon and window never stay behind.
        # If the window is hidden, its geometry was already saved when it was closed.
        if window.isVisible():
            save_geometry()
        hotkey.unregister()
        tray_icon.hide()
        tray_icon.deleteLater()
        window.hide()
        window.deleteLater()


def register_or_explain(hotkey: GlobalHotkey, new: Hotkey) -> str | None:
    """Register a new capture hotkey, or return why Windows refused it."""
    try:
        hotkey.register(new)
    except HotkeyTakenError as error:
        return str(error)
    except OSError as error:
        # Windows' own texts end with a period, but not every OSError's does.
        reason = (error.strerror or str(error)).rstrip(".")
        return f"Windows refused the hotkey {new}: {reason}."
    return None


def main() -> int:
    """Run Screener until the user quits, or show the copy that is already running."""
    set_app_id()
    app = QApplication(sys.argv)
    app.setApplicationName("Screener")
    app.setQuitOnLastWindowClosed(False)
    apply_theme(app)

    log_file = configure_logging(log_dir())

    instance = SingleInstance(f"Screener-{getpass.getuser()}")
    try:
        result = instance.start()
    except SingleInstanceError as error:
        logger.error("Could not start: %s", error)
        QMessageBox.critical(None, "Screener", f"Screener couldn't start.\n\n{error}")
        return 1
    if result is StartResult.NOTIFIED:
        return 0
    if result is StartResult.NO_ANSWER:
        logger.error("Could not start: the running copy did not answer")
        QMessageBox.warning(
            None,
            "Screener",
            "Screener is already running but isn't responding.\n"
            "End it in Task Manager, then start it again.",
        )
        return 1

    # Allow rotation for first running instance.
    allow_rotation(log_file)
    logger.info("Screener %s started on %s", version("screener"), platform.platform())

    store = SettingsStore(data_dir() / "settings.json")
    set_detailed_logging(store.settings.detailed_logging)
    logger.debug("Settings: %s", store.settings)
    hotkey = GlobalHotkey(app)
    try:
        asyncio.run(run(app, instance, store, hotkey), loop_factory=lambda: QEventLoop(app))
    finally:
        hotkey.close()
        instance.close()
    logger.info("Screener stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
