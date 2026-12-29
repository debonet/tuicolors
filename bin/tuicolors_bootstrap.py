"""Locate the runtime modules relative to the public entry point."""

from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
MODULES = (
    "configuration-and-color-rules",
    "session-state",
    "terminal-monitor",
    "ghostty-support",
    "cli-and-integrations",
)


def add_module_paths():
    # @implements s-j9v2zn
    # @tested-by #ut-h6w9mr
    # #im-dc5a7b91
    paths = [str(ROOT / "modules" / name / "src") for name in MODULES]
    sys.path[:] = paths + [path for path in sys.path if path not in paths]
