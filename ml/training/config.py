"""Paths for future training commands. No data access at import time."""
import os
from pathlib import Path


def dataset_directory() -> Path:
    """Resolve the explicit mount only when a training task needs it."""
    value = os.environ.get("CARESPACE_DATASET_DIR", "").strip()
    if not value:
        raise ValueError("Set CARESPACE_DATASET_DIR in the training environment")
    directory = Path(value).expanduser()
    if not directory.is_absolute():
        raise ValueError("CARESPACE_DATASET_DIR must be an absolute path")
    if not directory.is_dir():
        raise FileNotFoundError("Check the Drive mount and CARESPACE_DATASET_DIR")
    return directory
