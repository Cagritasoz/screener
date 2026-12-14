"""Makes sure only one copy of Screener runs at a time."""

import ctypes
import logging
import time
from ctypes import wintypes
from enum import Enum, auto

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

logger = logging.getLogger(__name__)

ERROR_ACCESS_DENIED = 5
ERROR_ALREADY_EXISTS = 183
ASFW_ANY = 0xFFFFFFFF

# ctypes must know the C types, otherwise it would cut 64-bit handles down to 32 bits.
# Load kernel32 and user32 dlls, let python know about the types expected by the native functions.
# argtypes = the types of the function's arguments, restype = the function's return type.
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
_kernel32.CreateMutexW.restype = wintypes.HANDLE
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_user32 = ctypes.WinDLL("user32")
_user32.AllowSetForegroundWindow.argtypes = [wintypes.DWORD]


class SingleInstanceError(Exception):
    """Windows could not create the mutex or the pipe, so Screener cannot start safely."""


class StartResult(Enum):
    """What a newly started copy of Screener should do."""

    FIRST = auto()
    """No other copy is running, so run normally."""
    NOTIFIED = auto()
    """Another copy is running and shows its window, so exit."""
    NO_ANSWER = auto()
    """Another copy is running but did not answer, so tell the user."""


class SingleInstance(QObject):
    """Claims a name that only one process can hold, and lets later copies contact its holder.

    A named mutex decides which copy is first. Windows releases it when the process ends, even
    after a crash. A named pipe then lets a later copy ask the first one to show its window.
    """

    show_requested = Signal()

    def __init__(self, name: str) -> None:
        super().__init__()
        self.name = name
        self._mutex: int | None = None
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self._server.newConnection.connect(self._on_connection)

    def start(self, timeout_s: float = 2.0) -> StartResult:
        """Become the first copy or notify it, retrying while the other one starts or quits.

        Raises SingleInstanceError if Windows could not create the mutex or the pipe.
        """
        deadline = time.monotonic() + timeout_s
        while True:
            if self.claim():
                return StartResult.FIRST
            if self.notify_first():
                return StartResult.NOTIFIED
            if time.monotonic() >= deadline:
                return StartResult.NO_ANSWER
            time.sleep(0.05)

    def claim(self) -> bool:
        """Try to become the first copy, and start listening for later ones.

        Returns False only if another copy holds the name. Raises SingleInstanceError if Windows
        could not create the mutex or the pipe.
        """
        mutex = _kernel32.CreateMutexW(None, False, self.name)
        error = ctypes.get_last_error()
        if not mutex:
            if error == ERROR_ACCESS_DENIED:
                # The name exists but this copy may not open it, for example because the first
                # copy runs as administrator.
                return False
            raise SingleInstanceError(f"Could not create the mutex: {ctypes.WinError(error)}")
        if error == ERROR_ALREADY_EXISTS:
            # Windows still returned a handle. Keeping it open would keep the name taken.
            _kernel32.CloseHandle(mutex)
            return False

        self._mutex = mutex
        if not self._server.listen(self.name):
            reason = self._server.errorString()
            self.close()
            raise SingleInstanceError(f"Could not listen on the pipe: {reason}")
        return True

    def notify_first(self, timeout_ms: int = 2000) -> bool:
        """Ask the first copy to show its window, and return whether it answered."""
        # Only the program the user is working with may bring a window to the front. That is this
        # copy, because the user just started it, so it passes the permission on.
        _user32.AllowSetForegroundWindow(ASFW_ANY)

        socket = QLocalSocket()
        socket.connectToServer(self.name)
        if not socket.waitForConnected(timeout_ms):
            return False

        # Windows accepts the connection even if the first copy is frozen, so wait for its reply.
        return socket.waitForReadyRead(timeout_ms)

    def close(self) -> None:
        """Stop listening and release the name."""
        self._server.close()
        if self._mutex is not None:
            _kernel32.CloseHandle(self._mutex)
            self._mutex = None

    def _on_connection(self) -> None:
        while self._server.hasPendingConnections():
            socket = self._server.nextPendingConnection()
            socket.disconnected.connect(socket.deleteLater)
            socket.write(b"ok")
            socket.disconnectFromServer()
            logger.info("Screener was started again, showing this copy")
            self.show_requested.emit()
