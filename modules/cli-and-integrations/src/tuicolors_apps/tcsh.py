"""Install tcsh's interactive startup hooks."""

from pathlib import Path

from tuicolors_apps.zsh import color_preset as color_preset
from tuicolors_shell import configure_startup, shell_detected


def detected(home, environ):
    return shell_detected("tcsh", (home / ".tcshrc", home / ".cshrc"), environ)


def configure(executable, *, install, home=None):
    # @implements s-h3f6wb
    # @tested-by #ut-t3w8ks
    # #im-02df7c6a
    home = Path.home() if home is None else home
    preferred, alternate = home / ".tcshrc", home / ".cshrc"
    startup = preferred if preferred.is_file() or not alternate.is_file() else alternate
    configure_startup(
        "tcsh", executable, install=install, active=(startup,),
        known=(preferred, alternate),
    )
