"""Tests for running asyncio on Qt's event loop."""

import asyncio
import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from qasync import QEventLoop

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


def test_app_keeps_running_until_quit(qt_app: QApplication) -> None:
    qt_app.setQuitOnLastWindowClosed(False)
    instance = SingleInstance("unused")

    async def scenario() -> None:
        app_task = asyncio.create_task(run(qt_app, instance))
        await asyncio.sleep(0.1)
        window = next(
            widget
            for widget in qt_app.topLevelWidgets()
            if isinstance(widget, MainWindow) and widget.isVisible()
        )

        window.close()
        await asyncio.sleep(0.1)
        assert not window.isVisible()
        assert not app_task.done()

        instance.show_requested.emit()
        assert window.isVisible()

        tray_icon = qt_app.findChild(TrayIcon)
        assert tray_icon is not None
        tray_icon.quit_action.trigger()
        await asyncio.wait_for(app_task, timeout=5)

    asyncio.run(scenario(), loop_factory=lambda: QEventLoop(qt_app))
