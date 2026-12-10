"""Smoke test: verifies the package is installed and the toolchain works."""

import pytest

from screener import main


def test_main_prints_greeting(capsys: pytest.CaptureFixture[str]) -> None:
    main()

    captured = capsys.readouterr()

    assert captured.out == "Hello from screener!\n"
