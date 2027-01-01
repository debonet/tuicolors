"""Install or remove the zsh startup entry without changing other startup code."""

import os
from pathlib import Path
from tuicolors_shell import configure_startup, shell_detected

MARKER = " # tuicolors zsh integration"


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
