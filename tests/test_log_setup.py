"""Tests for the log file."""

import asyncio
import logging
import sys
import threading
from collections.abc import Iterator
from logging.handlers import RotatingFileHandler
from pathlib import Path

import pytest
from PySide6.QtCore import QTimer, qInstallMessageHandler, qWarning
from PySide6.QtWidgets import QApplication
from qasync import QEventLoop

from screener.infrastructure import log_setup
from screener.infrastructure.log_setup import allow_rotation, configure_logging


@pytest.fixture
def log_file(tmp_path: Path) -> Iterator[RotatingFileHandler]:
    """Set up logging in a temporary folder, and undo its global changes afterwards."""
    root = logging.getLogger()
    old_handlers, old_level = root.handlers.copy(), root.level
    old_hook, old_thread_hook = sys.excepthook, threading.excepthook

    yield configure_logging(tmp_path / "logs")

    for handler in set(root.handlers) - set(old_handlers):
        root.removeHandler(handler)
        handler.close()
    root.setLevel(old_level)
    sys.excepthook, threading.excepthook = old_hook, old_thread_hook
    qInstallMessageHandler(None)


def read(log_file: RotatingFileHandler) -> str:
    return Path(log_file.baseFilename).read_text(encoding="utf-8")


def test_only_screener_may_log_below_warning(log_file: RotatingFileHandler) -> None:
    logging.getLogger("screener.example").info("güneş")
    logging.getLogger("httpx").info("POST https://ntfy.sh/secret-topic")
    logging.getLogger("httpx").warning("library warning")

    text = read(log_file)
    assert "INFO     screener.example: güneş" in text
    assert "secret-topic" not in text
    assert "library warning" in text


def test_unhandled_errors_are_logged(qt_app: QApplication, log_file: RotatingFileHandler) -> None:
    def fail(place: str) -> None:
        raise ValueError(f"failed in {place}")

    async def scenario() -> None:
        QTimer.singleShot(0, lambda: fail("a Qt slot"))
        asyncio.get_running_loop().call_soon(fail, "asyncio")
        thread = threading.Thread(target=fail, args=("a thread",))
        thread.start()
        thread.join()
        await asyncio.sleep(0.1)

    asyncio.run(scenario(), loop_factory=lambda: QEventLoop(qt_app))

    text = read(log_file)
    for place in ("a Qt slot", "asyncio", "a thread"):
        assert f"ValueError: failed in {place}" in text


def test_qt_warnings_are_logged(log_file: RotatingFileHandler) -> None:
    qWarning("something is wrong")

    assert "WARNING  qt: something is wrong" in read(log_file)


def test_old_logs_are_limited(
    log_file: RotatingFileHandler, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(log_setup, "MAX_LOG_BYTES", 200)
    folder = Path(log_file.baseFilename).parent
    logger = logging.getLogger("screener.example")

    for number in range(20):
        logger.info("before %d %s", number, "x" * 100)
    assert len(list(folder.iterdir())) == 1

    allow_rotation(log_file)
    for number in range(20):
        logger.info("after %d %s", number, "x" * 100)
    assert len(list(folder.iterdir())) == 1 + log_setup.OLD_LOG_FILES
    assert "after 19" in read(log_file)


def test_missing_log_folder_does_not_stop_screener(
    tmp_path: Path, log_file: RotatingFileHandler
) -> None:
    blocked = tmp_path / "blocked"
    blocked.write_text("This is a file, so it cannot become a folder.")

    configure_logging(blocked / "logs")
    logging.getLogger("screener.example").info("still running")

    assert "still running" in read(log_file)
