"""Tests for running asyncio on Qt's event loop."""

import asyncio
import logging
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication
from qasync import QEventLoop

from screener import main
from screener.domain.hotkey import Hotkey
from screener.domain.settings import Settings
from screener.infrastructure.global_hotkey import GlobalHotkey
from screener.infrastructure.log_setup import set_detailed_logging
from screener.infrastructure.settings_file import SettingsStore, save_settings
from screener.infrastructure.single_instance import SingleInstance
from screener.main import run
from screener.ui.main_window import MainWindow
from screener.ui.tray_icon import TrayIcon


def test_qt_stays_responsive_during_slow_work(qt_app: QApplication) -> None:
    ticks: list[bool] = []
    timer = QTimer()
    timer.timeout.connect(lambda: ticks.append(True))

    async def scenario() -> None:
        timer.start(10)
        await asyncio.to_thread(time.sleep, 0.3)
        timer.stop()

    asyncio.run(scenario(), loop_factory=lambda: QEventLoop(qt_app))

    assert len(ticks) >= 5


@pytest.fixture(autouse=True)
def temporary_data_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Point the data folder at a temporary one, so no test touches the user's real folder."""
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))


# No normal program uses this, so the tests never take Win+Shift+Q from a running Screener.
TEST_HOTKEY = Hotkey.parse("Ctrl+Shift+F22")


@pytest.fixture(autouse=True)
def settings_with_test_hotkey(tmp_path: Path) -> None:
    """Start every test with settings that use TEST_HOTKEY."""
    save_settings(Settings(capture_hotkey=str(TEST_HOTKEY)), tmp_path / "settings.json")


@pytest.fixture
def hotkey(qt_app: QApplication) -> Iterator[GlobalHotkey]:
    """Provide the hotkey object that main() would create, and release it after the test."""
    hotkey = GlobalHotkey(qt_app)
    yield hotkey
    hotkey.close()


def visible_window(qt_app: QApplication) -> MainWindow:
    return next(
        widget
        for widget in qt_app.topLevelWidgets()
        if isinstance(widget, MainWindow) and widget.isVisible()
    )


def quit_from_tray(qt_app: QApplication) -> None:
    tray_icon = qt_app.findChild(TrayIcon)
    assert tray_icon is not None
    tray_icon.quit_action.trigger()


def test_app_keeps_running_until_quit(
    qt_app: QApplication, hotkey: GlobalHotkey, tmp_path: Path
) -> None:
    qt_app.setQuitOnLastWindowClosed(False)
    instance = SingleInstance("unused")
    store = SettingsStore(tmp_path / "settings.json")

    async def scenario() -> None:
        app_task = asyncio.create_task(run(qt_app, instance, store, hotkey))
        await asyncio.sleep(0.1)
        window = visible_window(qt_app)

        window.close()
        await asyncio.sleep(0.1)
        assert not window.isVisible()
        assert not app_task.done()

        instance.show_requested.emit()
        assert window.isVisible()

        quit_from_tray(qt_app)
        await asyncio.wait_for(app_task, timeout=5)

    asyncio.run(scenario(), loop_factory=lambda: QEventLoop(qt_app))


def test_start_hidden_shows_only_the_tray_icon(
    qt_app: QApplication, hotkey: GlobalHotkey, tmp_path: Path
) -> None:
    instance = SingleInstance("unused")
    store = SettingsStore(tmp_path / "settings.json")
    store.update(start_hidden=True)

    async def scenario() -> None:
        app_task = asyncio.create_task(run(qt_app, instance, store, hotkey))
        await asyncio.sleep(0.1)
        tray_icon = qt_app.findChild(TrayIcon)
        assert tray_icon is not None
        assert tray_icon.isVisible()
        assert not any(
            widget.isVisible()
            for widget in qt_app.topLevelWidgets()
            if isinstance(widget, MainWindow)
        )

        quit_from_tray(qt_app)
        await asyncio.wait_for(app_task, timeout=5)

    asyncio.run(scenario(), loop_factory=lambda: QEventLoop(qt_app))


def test_window_size_and_position_survive_a_restart(
    qt_app: QApplication, hotkey: GlobalHotkey, tmp_path: Path
) -> None:
    path = tmp_path / "settings.json"

    async def first_start() -> None:
        app_task = asyncio.create_task(
            run(qt_app, SingleInstance("unused"), SettingsStore(path), hotkey)
        )
        await asyncio.sleep(0.1)
        window = visible_window(qt_app)
        window.setGeometry(40, 50, 760, 500)
        await asyncio.sleep(0.1)

        quit_from_tray(qt_app)
        await asyncio.wait_for(app_task, timeout=5)

    async def second_start() -> None:
        app_task = asyncio.create_task(
            run(qt_app, SingleInstance("unused"), SettingsStore(path), hotkey)
        )
        await asyncio.sleep(0.1)
        assert visible_window(qt_app).geometry().getRect() == (40, 50, 760, 500)

        quit_from_tray(qt_app)
        await asyncio.wait_for(app_task, timeout=5)

    asyncio.run(first_start(), loop_factory=lambda: QEventLoop(qt_app))
    assert SettingsStore(path).settings.window_geometry is not None
    asyncio.run(second_start(), loop_factory=lambda: QEventLoop(qt_app))


def test_changing_a_setting_saves_it(
    qt_app: QApplication, hotkey: GlobalHotkey, tmp_path: Path
) -> None:
    path = tmp_path / "settings.json"

    async def scenario() -> None:
        app_task = asyncio.create_task(
            run(qt_app, SingleInstance("unused"), SettingsStore(path), hotkey)
        )
        await asyncio.sleep(0.1)
        window = visible_window(qt_app)

        window.settings_button.click()
        window.settings_page.start_hidden.click()

        quit_from_tray(qt_app)
        await asyncio.wait_for(app_task, timeout=5)

    asyncio.run(scenario(), loop_factory=lambda: QEventLoop(qt_app))
    assert SettingsStore(path).settings.start_hidden is True


def test_detailed_logging_starts_at_once_and_is_saved(
    qt_app: QApplication, hotkey: GlobalHotkey, tmp_path: Path
) -> None:
    path = tmp_path / "settings.json"
    screener_logger = logging.getLogger("screener")

    async def scenario() -> None:
        app_task = asyncio.create_task(
            run(qt_app, SingleInstance("unused"), SettingsStore(path), hotkey)
        )
        await asyncio.sleep(0.1)

        visible_window(qt_app).settings_page.detailed_logging.click()
        assert screener_logger.level == logging.DEBUG

        quit_from_tray(qt_app)
        await asyncio.wait_for(app_task, timeout=5)

    try:
        asyncio.run(scenario(), loop_factory=lambda: QEventLoop(qt_app))
    finally:
        set_detailed_logging(False)
    assert SettingsStore(path).settings.detailed_logging is True


def test_folder_buttons_open_the_data_and_log_folders(
    qt_app: QApplication, hotkey: GlobalHotkey, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[Path] = []
    # Replaces the real function, so no Explorer windows open.
    monkeypatch.setattr(main, "open_folder", opened.append)

    async def scenario() -> None:
        store = SettingsStore(tmp_path / "settings.json")
        app_task = asyncio.create_task(run(qt_app, SingleInstance("unused"), store, hotkey))
        await asyncio.sleep(0.1)

        page = visible_window(qt_app).settings_page
        assert page.data_folder.toolTip() == str(tmp_path / "Screener")
        page.open_data_folder.click()
        page.open_log_folder.click()

        quit_from_tray(qt_app)
        await asyncio.wait_for(app_task, timeout=5)

    asyncio.run(scenario(), loop_factory=lambda: QEventLoop(qt_app))
    assert opened == [tmp_path / "Screener", tmp_path / "Screener" / "logs"]


def test_hotkey_is_registered_until_quit(
    qt_app: QApplication, hotkey: GlobalHotkey, tmp_path: Path
) -> None:
    store = SettingsStore(tmp_path / "settings.json")

    async def scenario() -> None:
        app_task = asyncio.create_task(run(qt_app, SingleInstance("unused"), store, hotkey))
        await asyncio.sleep(0.1)
        assert hotkey.hotkey == TEST_HOTKEY

        quit_from_tray(qt_app)
        await asyncio.wait_for(app_task, timeout=5)

    asyncio.run(scenario(), loop_factory=lambda: QEventLoop(qt_app))
    assert hotkey.hotkey is None
    # Windows released it, so another program can register it now.
    other = GlobalHotkey(qt_app)
    try:
        other.register(TEST_HOTKEY)
    finally:
        other.close()


def test_hotkey_press_is_logged(
    qt_app: QApplication,
    hotkey: GlobalHotkey,
    tmp_path: Path,
    post_hotkey_press: Callable[[int | None], None],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="screener")
    store = SettingsStore(tmp_path / "settings.json")

    async def scenario() -> None:
        app_task = asyncio.create_task(run(qt_app, SingleInstance("unused"), store, hotkey))
        await asyncio.sleep(0.1)

        post_hotkey_press(hotkey.windows_id)
        await asyncio.sleep(0.1)

        quit_from_tray(qt_app)
        await asyncio.wait_for(app_task, timeout=5)

    asyncio.run(scenario(), loop_factory=lambda: QEventLoop(qt_app))
    assert caplog.messages.count("Capture hotkey pressed") == 1


@pytest.fixture
def tray_messages(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    """Record the tray icon's notifications instead of showing them."""
    messages: list[tuple[str, str]] = []

    def record(tray_icon: TrayIcon, title: str, message: str, *args: object) -> None:
        messages.append((title, message))

    monkeypatch.setattr(TrayIcon, "showMessage", record)
    return messages


def test_taken_hotkey_is_reported_and_screener_keeps_running(
    qt_app: QApplication,
    hotkey: GlobalHotkey,
    tmp_path: Path,
    tray_messages: list[tuple[str, str]],
    caplog: pytest.LogCaptureFixture,
) -> None:
    other_program = GlobalHotkey(qt_app)
    other_program.register(TEST_HOTKEY)
    store = SettingsStore(tmp_path / "settings.json")
    settings_page_text = ""

    async def scenario() -> None:
        app_task = asyncio.create_task(run(qt_app, SingleInstance("unused"), store, hotkey))
        await asyncio.sleep(0.1)
        nonlocal settings_page_text
        assert hotkey.hotkey is None
        assert visible_window(qt_app).isVisible()
        settings_page_text = visible_window(qt_app).settings_page.hotkey_description.text()

        quit_from_tray(qt_app)
        await asyncio.wait_for(app_task, timeout=5)

    try:
        asyncio.run(scenario(), loop_factory=lambda: QEventLoop(qt_app))
    finally:
        other_program.close()
    message = (
        "Ctrl+Shift+F22 is already used by another program. Choose another hotkey in Settings."
    )
    assert tray_messages == [("Capture hotkey unavailable", message)]
    assert f"No capture hotkey: {message}" in caplog.messages
    assert settings_page_text == "Ctrl+Shift+F22 is already used by another program."
    # The setting is kept, so the hotkey works again once the other program releases it.
    assert store.settings.capture_hotkey == str(TEST_HOTKEY)


def test_other_refusal_is_reported(
    qt_app: QApplication,
    hotkey: GlobalHotkey,
    tmp_path: Path,
    tray_messages: list[tuple[str, str]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def refuse(self: GlobalHotkey, new: Hotkey) -> None:
        raise OSError(5, "Access denied")

    monkeypatch.setattr(GlobalHotkey, "register", refuse)
    store = SettingsStore(tmp_path / "settings.json")

    async def scenario() -> None:
        app_task = asyncio.create_task(run(qt_app, SingleInstance("unused"), store, hotkey))
        await asyncio.sleep(0.1)
        quit_from_tray(qt_app)
        await asyncio.wait_for(app_task, timeout=5)

    asyncio.run(scenario(), loop_factory=lambda: QEventLoop(qt_app))
    assert tray_messages == [
        (
            "Capture hotkey unavailable",
            "Windows refused the hotkey Ctrl+Shift+F22: Access denied. "
            "Choose another hotkey in Settings.",
        )
    ]


NEW_HOTKEY = Hotkey.parse("Ctrl+Shift+F21")


def record_new_hotkey(qt_app: QApplication) -> None:
    """Click the hotkey button in the settings and press Ctrl+Shift+F21."""
    button = visible_window(qt_app).settings_page.capture_hotkey
    button.click()
    modifiers = Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier
    vk_f21 = 0x84
    QApplication.sendEvent(
        button, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_F21, modifiers, 0, vk_f21, 0)
    )


def test_recorded_hotkey_is_registered_and_saved(
    qt_app: QApplication, hotkey: GlobalHotkey, tmp_path: Path
) -> None:
    path = tmp_path / "settings.json"

    async def scenario() -> None:
        app_task = asyncio.create_task(
            run(qt_app, SingleInstance("unused"), SettingsStore(path), hotkey)
        )
        await asyncio.sleep(0.1)

        record_new_hotkey(qt_app)
        assert hotkey.hotkey == NEW_HOTKEY
        assert visible_window(qt_app).settings_page.capture_hotkey.text() == "Ctrl+Shift+F21"

        quit_from_tray(qt_app)
        await asyncio.wait_for(app_task, timeout=5)

    asyncio.run(scenario(), loop_factory=lambda: QEventLoop(qt_app))
    assert SettingsStore(path).settings.capture_hotkey == "Ctrl+Shift+F21"
    # The old one was released.
    other = GlobalHotkey(qt_app)
    try:
        other.register(TEST_HOTKEY)
    finally:
        other.close()


def test_refused_hotkey_keeps_the_old_one(
    qt_app: QApplication, hotkey: GlobalHotkey, tmp_path: Path
) -> None:
    path = tmp_path / "settings.json"
    other_program = GlobalHotkey(qt_app)
    other_program.register(NEW_HOTKEY)

    async def scenario() -> None:
        app_task = asyncio.create_task(
            run(qt_app, SingleInstance("unused"), SettingsStore(path), hotkey)
        )
        await asyncio.sleep(0.1)

        record_new_hotkey(qt_app)
        page = visible_window(qt_app).settings_page
        assert hotkey.hotkey == TEST_HOTKEY
        assert page.capture_hotkey.text() == "Ctrl+Shift+F22"
        assert page.hotkey_description.text() == (
            "Ctrl+Shift+F21 is already used by another program."
        )

        quit_from_tray(qt_app)
        await asyncio.wait_for(app_task, timeout=5)

    try:
        asyncio.run(scenario(), loop_factory=lambda: QEventLoop(qt_app))
    finally:
        other_program.close()
    assert SettingsStore(path).settings.capture_hotkey == str(TEST_HOTKEY)


def test_pressing_the_current_hotkey_while_recording_changes_nothing(
    qt_app: QApplication,
    hotkey: GlobalHotkey,
    tmp_path: Path,
    post_hotkey_press: Callable[[int | None], None],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="screener")
    store = SettingsStore(tmp_path / "settings.json")

    async def scenario() -> None:
        app_task = asyncio.create_task(run(qt_app, SingleInstance("unused"), store, hotkey))
        await asyncio.sleep(0.1)
        button = visible_window(qt_app).settings_page.capture_hotkey
        button.click()

        # Windows turns the keys of a registered hotkey into WM_HOTKEY, so the button never
        # sees them.
        post_hotkey_press(hotkey.windows_id)
        await asyncio.sleep(0.1)
        assert not button.is_recording
        assert button.text() == "Ctrl+Shift+F22"

        quit_from_tray(qt_app)
        await asyncio.wait_for(app_task, timeout=5)

    asyncio.run(scenario(), loop_factory=lambda: QEventLoop(qt_app))
    assert "Capture hotkey pressed" not in caplog.messages
    assert store.settings.capture_hotkey == str(TEST_HOTKEY)
