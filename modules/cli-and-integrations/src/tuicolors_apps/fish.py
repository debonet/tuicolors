"""Install fish's interactive startup hooks."""

import os
from pathlib import Path

from tuicolors_apps.zsh import color_preset as color_preset
from tuicolors_shell import configure_startup, shell_detected


def config_dir(home, environ):
    return Path(environ.get("XDG_CONFIG_HOME") or home / ".config") / "fish"


def detected(home, environ):
    return shell_detected("fish", (config_dir(home, environ),), environ)


def configure(executable, *, install, home=None):
    # @implements s-h3f6wb
    # @tested-by #ut-f9k2xa
    # #im-fba8743c
    home = Path.home() if home is None else home
    startup = config_dir(home, os.environ) / "config.fish"
    configure_startup("fish", executable, install=install, active=(startup,))
