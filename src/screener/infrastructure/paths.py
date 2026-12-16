"""Where Screener keeps its files."""

import os
from pathlib import Path


def data_dir() -> Path:
    """Return the folder for the user's data, which may not exist yet."""
    return Path(os.environ["LOCALAPPDATA"]) / "Screener"


def log_dir() -> Path:
    """Return the folder for the log files, which may not exist yet."""
    return data_dir() / "logs"
