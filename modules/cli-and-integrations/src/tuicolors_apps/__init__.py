"""Independently installed application integrations."""

from importlib import import_module
from pkgutil import iter_modules

from . import bash, claude, codex, fish, tcsh, zsh


# @implements s-q6k3rv
# @tested-by #ut-r8m4hq
# #im-2abc59d6
BUILTINS = {module.__name__.rsplit(".", 1)[-1]: module
            for module in (bash, claude, codex, fish, tcsh, zsh)}
APP_NAMES = tuple(sorted(item.name for item in iter_modules(__path__)))


def app_module(name):
    module = BUILTINS.get(name)
    if module is not None:
        return module
    return import_module(f"{__name__}.{name}")
