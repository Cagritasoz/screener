"""Tests for Screener's Windows app ID."""

import subprocess
import sys

# Setting the ID affects the whole process, so it runs in a separate one.
SET_AND_READ_ID = """
import ctypes
from screener.infrastructure.app_id import set_app_id

set_app_id("Screener.Test")
value = ctypes.c_wchar_p()
ctypes.windll.shell32.GetCurrentProcessExplicitAppUserModelID(ctypes.byref(value))
print(value.value)
"""


def test_app_id_is_set() -> None:
    result = subprocess.run(
        [sys.executable, "-c", SET_AND_READ_ID], capture_output=True, text=True, check=True
    )

    assert result.stdout.strip() == "Screener.Test"
