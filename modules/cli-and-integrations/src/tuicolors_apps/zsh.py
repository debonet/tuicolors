"""Install or remove the zsh startup entry without changing other startup code."""

import os
from pathlib import Path
from tuicolors_colors import add_color_modifiers
from tuicolors_shell import configure_startup, shell_detected

MARKER = " # tuicolors zsh integration"


def color_preset(color, *, channel="bg"):
    # @implements s-tc0171
    # @implements s-tc0172
    # @implements s-tc0173
    # @implements s-tc0174
    # @implements s-tc0175
    # @implements s-tc0176
    # @implements s-tc0177
    # @tested-by #ut-z8c2xv
    # #im-078eb52a
    if channel == "font":
        error = "#ff6b6b"
        return {"working": color, "completed": add_color_modifiers("dark", color),
                "error": error, "blocked": [color, error]}
    completed = f".5*{color}"
    return {"completed": completed, "working": f".25*{color}", "blocked": [completed, ".5*red"]}


def detected(home, environ):
    directory = Path(environ.get("ZDOTDIR") or home)
    return shell_detected("zsh", (directory / ".zshrc",), environ)


def configure(executable, *, install, home=None):
    directory = home if home is not None else Path(
        os.environ.get("ZDOTDIR") or Path.home()
    )
    configure_startup(
        "zsh", executable, install=install, active=(directory / ".zshrc",),
    )
