"""File locations, following the XDG base directory rules."""
import os
from pathlib import Path

NAME = "activity-log"


def _xdg(variable, default):
    value = os.environ.get(variable, "")
    return Path(value) if os.path.isabs(value) else Path.home() / default


def data_home():
    return _xdg("XDG_DATA_HOME", ".local/share")


def config_home():
    return _xdg("XDG_CONFIG_HOME", ".config")


def data_dir():
    """Directory holding one CSV file of records per day."""
    return data_home() / NAME


def config_dir():
    return config_home() / NAME


def runtime_dir():
    base = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return Path(base) / NAME


def ensure_private(path):
    """Creates a directory readable by the current user only."""
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(path, 0o700)
    return path


def write_atomic(path, text, mode=0o600):
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(text)
    os.replace(temporary, path)
