"""Append tuicolors errors to the configured diagnostic log."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path


def default_error_log_file() -> Path:
    state_dir = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(state_dir) / "tuicolors" / "errors.log"


def configured_error_log_file() -> Path | None:
    default = default_error_log_file()
    config_root = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    config_file = Path(config_root) / "tuicolors" / "config"
    try:
        settings = json.loads(config_file.read_text())
    except (OSError, UnicodeError, json.JSONDecodeError):
        return default
    if not isinstance(settings, dict):
        return default

    value = settings.get("errorLogFile", str(default))
    if value is False:
        return None
    if not isinstance(value, str) or not value:
        return default
    path = Path(os.path.expanduser(value))
    return path if path.is_absolute() else default


def log_error(message: str, settings: dict[str, object] | None = None) -> bool:
    """Write one structured error line; never mask the original failure."""
    value = settings.get("errorLogFile") if settings is not None else None
    if value is False:
        return False
    if isinstance(value, str) and value:
        path = Path(os.path.expanduser(value))
        if not path.is_absolute():
            path = default_error_log_file()
    else:
        path = configured_error_log_file()
    if path is None:
        return False

    entry = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "event": os.environ.get("TUICOLORS_HOOK_EVENT"),
        "message": message,
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            if hasattr(os, "fchmod"):
                os.fchmod(descriptor, 0o600)
            os.write(descriptor, (json.dumps(entry, ensure_ascii=False) + "\n").encode())
        finally:
            os.close(descriptor)
    except OSError:
        return False
    return True
