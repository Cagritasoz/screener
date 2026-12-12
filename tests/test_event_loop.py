"""Tests for running asyncio on Qt's event loop."""

import asyncio
import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from qasync import QEventLoop

from screener.main import run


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


def test_closing_the_window_ends_the_app(qt_app: QApplication) -> None:
    qt_app.setQuitOnLastWindowClosed(False)

    async def scenario() -> None:
        asyncio.get_running_loop().call_later(0.1, qt_app.closeAllWindows)
        await asyncio.wait_for(run(qt_app), timeout=5)

    asyncio.run(scenario(), loop_factory=lambda: QEventLoop(qt_app))
