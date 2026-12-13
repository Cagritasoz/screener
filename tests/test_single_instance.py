"""Tests for running only one copy of Screener.

The other copy is always a real second process, because that is what the code is for.
"""

import _winapi
import asyncio
import subprocess
import sys
import uuid
from collections.abc import Iterator

import pytest
from PySide6.QtWidgets import QApplication
from qasync import QEventLoop

from screener.infrastructure.single_instance import (
    SingleInstance,
    SingleInstanceError,
    StartResult,
)

OTHER_COPY = """
import sys
from screener.infrastructure.single_instance import SingleInstance
instance = SingleInstance(sys.argv[1])
print(instance.start(timeout_s=0.1).name, flush=True)
sys.stdin.read()
"""

# Accepts one connection and exits without replying, like a copy that dies at that moment.
DROP_CONNECTION = """
import sys
from PySide6.QtNetwork import QLocalServer
server = QLocalServer()
server.listen(sys.argv[1])
print("LISTENING", flush=True)
server.waitForNewConnection(10000)
"""


@pytest.fixture
def instance(qt_app: QApplication) -> Iterator[SingleInstance]:
    """Provide an instance with a unique name, so a running Screener is never affected."""
    instance = SingleInstance(f"Screener-test-{uuid.uuid4()}")
    yield instance
    instance.close()


def start_other_copy(name: str) -> str:
    """Start a second process with the same name, and return its StartResult."""
    command = [sys.executable, "-c", OTHER_COPY, name]
    process = subprocess.run(
        command, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20, check=True
    )
    return process.stdout.strip()


def test_name_can_be_claimed_again_after_close(instance: SingleInstance) -> None:
    other = SingleInstance(instance.name)

    assert instance.claim()
    assert not other.claim()

    instance.close()
    assert other.claim()
    other.close()


def test_notifying_fails_when_nobody_listens(instance: SingleInstance) -> None:
    assert not instance.notify_first()


def test_second_copy_notifies_the_first(qt_app: QApplication, instance: SingleInstance) -> None:
    requests: list[bool] = []
    instance.show_requested.connect(lambda: requests.append(True))
    assert instance.start() is StartResult.FIRST

    async def scenario() -> str:
        return await asyncio.to_thread(start_other_copy, instance.name)

    result = asyncio.run(scenario(), loop_factory=lambda: QEventLoop(qt_app))

    assert result == "NOTIFIED"
    assert requests == [True]


def test_closed_connection_without_a_reply_is_not_an_answer(instance: SingleInstance) -> None:
    command = [sys.executable, "-c", DROP_CONNECTION, instance.name]
    with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as first:
        assert first.stdout is not None
        assert first.stdout.readline().strip() == "LISTENING"

        assert not instance.notify_first()


def test_second_copy_gets_no_answer_from_a_frozen_first(instance: SingleInstance) -> None:
    assert instance.start() is StartResult.FIRST

    # No event loop is running here, so the first copy cannot react, as if it were frozen.
    assert start_other_copy(instance.name) == "NO_ANSWER"


def test_name_is_released_when_the_first_copy_is_killed(instance: SingleInstance) -> None:
    command = [sys.executable, "-c", OTHER_COPY, instance.name]
    with subprocess.Popen(
        command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
    ) as first:
        assert first.stdout is not None
        assert first.stdout.readline().strip() == "FIRST"
        assert not instance.claim()

        first.kill()

    assert instance.start() is StartResult.FIRST


def test_pipe_failure_is_reported_and_releases_the_name(qt_app: QApplication) -> None:
    name = f"Screener-test-{uuid.uuid4()}"
    # Another program owns the pipe name and allows only one instance of it.
    blocker = _winapi.CreateNamedPipe(
        rf"\\.\pipe\{name}", _winapi.PIPE_ACCESS_DUPLEX, 0, 1, 0, 0, 0, 0
    )

    try:
        # If the first attempt kept the mutex, the second would report another copy instead.
        for _ in range(2):
            with pytest.raises(SingleInstanceError, match="pipe"):
                SingleInstance(name).start(timeout_s=0.1)
    finally:
        _winapi.CloseHandle(blocker)


def test_mutex_failure_is_not_mistaken_for_another_copy(qt_app: QApplication) -> None:
    # Windows does not allow backslashes in mutex names.
    with pytest.raises(SingleInstanceError, match="mutex"):
        SingleInstance(f"Screener-test\\{uuid.uuid4()}").start(timeout_s=0.1)
