"""Install or remove the zsh startup entry without changing other startup code."""

import os
from pathlib import Path
import shlex

from tuicolors_colors import add_color_modifiers
from tuicolors_files import update_file

MARKER = " # tuicolors zsh integration"


def color_preset(color, *, channel="bg"):
    if channel == "font":
        error = "#ff6b6b"
        return {"working": color, "completed": add_color_modifiers("dark", color),
                "error": error, "blocked": [color, error]}
    completed = f".5*{color}"
    return {"completed": completed, "working": f".25*{color}", "blocked": [completed, ".5*red"]}


def configure(executable, *, install, home=None):
    home = home if home is not None else Path(os.environ.get("ZDOTDIR") or Path.home())
    path = (home / ".zshrc").resolve()
    if not install and not path.exists():
        return
    script = Path(__file__).with_suffix(".zsh")
    binary = os.environ.get("TUICOLORS_EXECUTABLE", str(executable))
    command = shlex.join(("source", str(script), binary)) + MARKER

    def read(target):
        return target.read_text(encoding="utf-8") if target.exists() else ""

    def edit(text):
        original = "".join(line for line in text.splitlines(keepends=True) if not line.rstrip("\r\n").endswith(MARKER))
        if not install:
            return original
        separator = "\n" if original and not original.endswith("\n") else ""
        return original + separator + command + "\n"

    update_file(path, read, edit, str)
    print(f"{'Installed' if install else 'Removed'} tuicolors zsh hooks")
