"""Record and order successful theme applications."""

from contextlib import contextmanager
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time

import yaml

from tuicolors_files import file_lock, migrate_yaml_filename, read_yaml, write_text
from tuicolors_themes import registry_theme_name


def theme_history_path():
    # @implements s-a8wn4m
    # @tested-by #ut-m9w6hh
    # #im-2e4a91c7
    state_home = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"
    return Path(state_home) / "tuicolors" / "theme-history"


def terminal_warnings_path():
    return theme_history_path().with_name("terminal-install-warnings")


def migrate_theme_state():
    for path in (theme_history_path(), terminal_warnings_path()):
        migrate_yaml_filename(path)


def recently_used_first(names):
    history = read_yaml(theme_history_path())
    timestamps = {}
    for name, timestamp in history.items():
        if type(timestamp) is int:
            name = registry_theme_name(name)
            timestamps[name] = max(timestamps.get(name, timestamp), timestamp)
    return sorted(names, key=lambda name: (name not in timestamps, -timestamps.get(name, 0), name))


def merge_theme_history(aliases):
    # @implements s-f8qs4k
    # @implements s-a6hr7c
    # @tested-by #ut-y4hr8g
    # #im-c239b8f5
    if not aliases:
        return
    path = theme_history_path()
    with file_lock(path):
        previous = read_yaml(path)
        updated = previous.copy()
        for old, new in aliases.items():
            timestamp = updated.get(old)
            if type(timestamp) is int:
                existing = updated.get(new)
                updated[new] = max(timestamp, existing) if type(existing) is int else timestamp
                del updated[old]
        if updated != previous:
            write_text(path, yaml.safe_dump(updated, sort_keys=True))


@contextmanager
def record_theme_use(name):
    path = theme_history_path()
    with file_lock(path):
        name = registry_theme_name(name)
        updated = {**read_yaml(path), name: time.time_ns()}
        with TemporaryDirectory(prefix=".theme-history-", dir=path.parent) as staging:
            staged = Path(staging) / path.name
            write_text(staged, yaml.safe_dump(updated, sort_keys=True))
            yield
            staged.replace(path)
