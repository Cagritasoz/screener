"""Tests for running asyncio on Qt's event loop."""

import asyncio
import logging
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from qasync import QEventLoop

from screener import main
from screener.infrastructure.log_setup import set_detailed_logging
from screener.infrastructure.settings_file import SettingsStore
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


def test_app_keeps_running_until_quit(qt_app: QApplication, tmp_path: Path) -> None:
    qt_app.setQuitOnLastWindowClosed(False)
    instance = SingleInstance("unused")
    store = SettingsStore(tmp_path / "settings.json")

    async def scenario() -> None:
        app_task = asyncio.create_task(run(qt_app, instance, store))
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


def test_start_hidden_shows_only_the_tray_icon(qt_app: QApplication, tmp_path: Path) -> None:
    instance = SingleInstance("unused")
    store = SettingsStore(tmp_path / "settings.json")
    store.update(start_hidden=True)

    async def scenario() -> None:
        app_task = asyncio.create_task(run(qt_app, instance, store))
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


def test_window_size_and_position_survive_a_restart(qt_app: QApplication, tmp_path: Path) -> None:
    path = tmp_path / "settings.json"

    async def first_start() -> None:
        app_task = asyncio.create_task(run(qt_app, SingleInstance("unused"), SettingsStore(path)))
        await asyncio.sleep(0.1)
        window = visible_window(qt_app)
        window.setGeometry(40, 50, 760, 500)
        await asyncio.sleep(0.1)

        quit_from_tray(qt_app)
        await asyncio.wait_for(app_task, timeout=5)

    async def second_start() -> None:
        app_task = asyncio.create_task(run(qt_app, SingleInstance("unused"), SettingsStore(path)))
        await asyncio.sleep(0.1)
        assert visible_window(qt_app).geometry().getRect() == (40, 50, 760, 500)

        quit_from_tray(qt_app)
        await asyncio.wait_for(app_task, timeout=5)

    asyncio.run(first_start(), loop_factory=lambda: QEventLoop(qt_app))
    assert SettingsStore(path).settings.window_geometry is not None
    asyncio.run(second_start(), loop_factory=lambda: QEventLoop(qt_app))


def test_changing_a_setting_saves_it(qt_app: QApplication, tmp_path: Path) -> None:
    path = tmp_path / "settings.json"

    async def scenario() -> None:
        app_task = asyncio.create_task(run(qt_app, SingleInstance("unused"), SettingsStore(path)))
        await asyncio.sleep(0.1)
        window = visible_window(qt_app)

        window.settings_button.click()
        window.settings_page.start_hidden.click()

        quit_from_tray(qt_app)
        await asyncio.wait_for(app_task, timeout=5)

    asyncio.run(scenario(), loop_factory=lambda: QEventLoop(qt_app))
    assert SettingsStore(path).settings.start_hidden is True


def test_detailed_logging_starts_at_once_and_is_saved(qt_app: QApplication, tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    screener_logger = logging.getLogger("screener")

    async def scenario() -> None:
        app_task = asyncio.create_task(run(qt_app, SingleInstance("unused"), SettingsStore(path)))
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
    qt_app: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[Path] = []
    # Replaces the real function, so no Explorer windows open.
    monkeypatch.setattr(main, "open_folder", opened.append)

    async def scenario() -> None:
        store = SettingsStore(tmp_path / "settings.json")
        app_task = asyncio.create_task(run(qt_app, SingleInstance("unused"), store))
        await asyncio.sleep(0.1)

        page = visible_window(qt_app).settings_page
        assert page.data_folder.toolTip() == str(tmp_path / "Screener")
        page.open_data_folder.click()
        page.open_log_folder.click()

        quit_from_tray(qt_app)
        await asyncio.wait_for(app_task, timeout=5)

    asyncio.run(scenario(), loop_factory=lambda: QEventLoop(qt_app))
    assert opened == [tmp_path / "Screener", tmp_path / "Screener" / "logs"]
