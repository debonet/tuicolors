"""Terminal protocol selection for the wrapper process."""

from __future__ import annotations

import importlib
import os
import sys


def for_current_terminal():
    if sys.platform != "darwin":
        if sys.platform.startswith("linux"):
            return importlib.import_module("tuicolors_platforms.linux")
        if sys.platform == "win32":
            return importlib.import_module("tuicolors_platforms.windows")
        raise RuntimeError(f"tuicolors does not support this operating system ({sys.platform})")
    terminal = os.environ.get("TERM_PROGRAM", "").strip().lower()
    if terminal == "ghostty":
        return importlib.import_module("tuicolors_platforms.macos_ghostty")
    if not terminal:
        raise RuntimeError("TERM_PROGRAM is unset; cannot select a macOS terminal adapter")
    raise RuntimeError(f"macOS terminal {terminal!r} has no tuicolors background adapter")
