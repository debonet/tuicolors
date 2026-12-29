"""Install Bash's interactive startup hooks."""

from pathlib import Path

from tuicolors_apps.zsh import color_preset as color_preset
from tuicolors_shell import configure_startup, shell_detected


def login_paths(home):
    return [home / name for name in (".bash_profile", ".bash_login", ".profile")]


def detected(home, environ):
    paths = [home / ".bashrc", *login_paths(home)[:2]]
    return shell_detected("bash", paths, environ)


def configure(executable, *, install, home=None):
    # @implements s-h3f6wb
    # @tested-by #ut-b9a7fc
    # #im-bca8d66e
    home = Path.home() if home is None else home
    candidates = login_paths(home)
    login_startup = next((path for path in candidates if path.is_file()), candidates[0])
    configure_startup(
        "bash", executable, install=install,
        active=(home / ".bashrc", login_startup), known=candidates,
    )
