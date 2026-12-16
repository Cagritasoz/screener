"""Sets up the log file, and sends errors that nothing else handled to it."""

import contextlib
import logging
import sys
import threading
from logging.handlers import RotatingFileHandler
from pathlib import Path
from types import TracebackType

from PySide6.QtCore import QMessageLogContext, QtMsgType, qInstallMessageHandler

MAX_LOG_BYTES = 1_000_000
OLD_LOG_FILES = 5

logger = logging.getLogger(__name__)
_qt_logger = logging.getLogger("qt")

_QT_LEVELS = {
    QtMsgType.QtDebugMsg: logging.DEBUG,
    QtMsgType.QtInfoMsg: logging.INFO,
    QtMsgType.QtWarningMsg: logging.WARNING,
    QtMsgType.QtCriticalMsg: logging.ERROR,
    QtMsgType.QtFatalMsg: logging.CRITICAL,
}


def configure_logging(log_dir: Path) -> RotatingFileHandler:
    """Write logs to a file in log_dir, and to the terminal if there is one.

    The file grows without limit until allow_rotation is called.
    """
    # Screener still works without a log file, so a problem with it must not stop the start.
    with contextlib.suppress(OSError):
        log_dir.mkdir(parents=True, exist_ok=True)
    # With delay, the file is opened by the first message, not now. Once rotation is allowed, the
    # folder holds at most OLD_LOG_FILES + 1 log files.
    log_file = RotatingFileHandler(
        log_dir / "screener.log", backupCount=OLD_LOG_FILES, encoding="utf-8", delay=True
    )
    handlers: list[logging.Handler] = [log_file]
    # A packaged Windows app has no terminal, and then sys.stderr is None. Otherwise, also log to
    # the terminal. StreamHandler writes to stderr by default.
    if sys.stderr is not None:
        handlers.append(logging.StreamHandler())

    formatter = logging.Formatter("%(asctime)s %(levelname)-8s %(name)s: %(message)s")
    root = logging.getLogger()
    for handler in handlers:
        handler.setFormatter(formatter)
        root.addHandler(handler)

    # Libraries may log private data at lower levels. For example, httpx logs every URL, and the
    # ntfy topic is part of its URL. Setting the root logger's level to WARNING prevents that.
    root.setLevel(logging.WARNING)
    logging.getLogger("screener").setLevel(logging.INFO)

    # asyncio needs no hook, because its event loop already logs unhandled errors with level ERROR.
    # main thread = sys.excepthook, another thread = threading.excepthook,
    sys.excepthook = _log_exception
    threading.excepthook = _log_thread_exception
    qInstallMessageHandler(_log_qt_message)
    return log_file


def set_detailed_logging(enabled: bool) -> None:
    """Also log Screener's debug messages, or go back to normal messages only."""
    logging.getLogger("screener").setLevel(logging.DEBUG if enabled else logging.INFO)


def allow_rotation(log_file: RotatingFileHandler) -> None:
    """Start a new file whenever the log gets too large.

    Only the first copy of Screener may do this. Windows cannot rename a file that another process
    has open, so two copies would get in each other's way.
    """
    log_file.maxBytes = MAX_LOG_BYTES


def _log_exception(
    kind: type[BaseException], error: BaseException, traceback: TracebackType | None
) -> None:

    # Do not log keyboard interrupts (Ctrl + C), call pythons original hook.
    if issubclass(kind, KeyboardInterrupt):
        sys.__excepthook__(kind, error, traceback)
        return
    logger.critical("Unhandled error", exc_info=error)


def _log_thread_exception(args: threading.ExceptHookArgs) -> None:
    thread = args.thread
    name = thread.name if thread else "unknown"
    logger.critical("Unhandled error in thread %s", name, exc_info=args.exc_value)


def _log_qt_message(kind: QtMsgType, _context: QMessageLogContext, message: str) -> None:

    # Fall back to WARNING level if kind is not in dictionary.
    _qt_logger.log(_QT_LEVELS.get(kind, logging.WARNING), "%s", message)
