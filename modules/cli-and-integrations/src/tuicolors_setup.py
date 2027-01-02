"""Initialize user settings and offer optional app integrations."""

import os
from pathlib import Path
import sys

from tuicolors_apps import app_module
from tuicolors_config import (
    LAUNCH_DEFAULT_RULES, compact_scope_rows, ordered_rows, serialize_config, update_config,
)
from tuicolors_files import file_lock, parse_yaml, write_text
from tuicolors_theme_history import migrate_theme_state
from tuicolors_themes import migrate_theme_registry


def initialize_home_config(home):
    config = home / ".tuicolors"
    with file_lock(config):
        if not config.exists() and not config.is_symlink():
            template = Path(__file__).with_name("tuicolors_default")
            rules, _ = parse_yaml(template.read_text(encoding="utf-8"))
            write_text(config, serialize_config(rules))


def initialize_profile(home):
    # @implements s-k9r4dw
    # @implements s-z9x7c2
    # @implements s-p8k4xf
    # @tested-by #ut-p6s9xd
    # @tested-by #ut-n5f4ck
    # #im-d5b48e29
    initialize_home_config(home)
    migrate_theme_registry()
    migrate_theme_state()


def bundled_app_theme_name(module):
    filename = getattr(module, "__file__", None)
    if not filename or Path(filename).name != "__init__.py":
        return None
    package = Path(filename).parent
    for filename in ("theme", "theme.yml"):
        if (package / filename).is_file():
            return package.name
    return None


def app_theme_includes(name):
    return {"include": f"app({name})"}, {"include": f"app_{name}"}


def app_theme_defaults(document, module, name):
    # @implements s-t6r4kc
    # @implements s-h3m7vp
    # @implements s-j2r7vk
    # @implements s-tc0185
    # @implements s-r9c7ms
    # @tested-by #ut-c3q8ah
    # #im-ce2144ac
    migrate = getattr(module, "migrate_defaults", None)
    if migrate is not None:
        document = migrate(document)
    include, legacy = app_theme_includes(name)
    rows = ordered_rows(document)
    positions = [index for index, row in enumerate(rows)
                 if row in (include, legacy)]
    if positions:
        rows[positions[-1]] = include
        for index in reversed(positions[:-1]):
            del rows[index]
    else:
        aliases = [{key: value} for key, value in LAUNCH_DEFAULT_RULES.items()]
        position = 0
        while position < len(rows) and rows[position] in aliases:
            position += 1
        rows.insert(position, include)
    return compact_scope_rows(rows) if isinstance(document, dict) else rows


def configure_app(module, executable, *, install):
    # @implements s-m3k8yd
    # @implements s-j6t8ra
    # @implements s-v5d7kn
    # @tested-by #ut-a3c6yk
    # #im-a9f3c725
    name = bundled_app_theme_name(module) if install else None
    module.configure(executable, install=install)
    if name is not None:
        home = Path.home().resolve()
        initialize_home_config(home)
        update_config(home, lambda body: app_theme_defaults(body, module, name))


def restore_app_defaults(document, previous, module):
    # @implements s-c4k8ve
    # @implements s-p3n8kr
    # @tested-by #ut-b9f3sz
    # #im-c6d9b31f
    restore = getattr(module, "restore_defaults", None)
    if restore is not None:
        document = restore(document)
    name = bundled_app_theme_name(module)
    if name is None:
        return document
    installed = getattr(module, "is_installed", None)
    enabled = (installed() if installed is not None
               else any(row in app_theme_includes(name)
                        for row in ordered_rows(previous)))
    if enabled:
        return app_theme_defaults(document, module, name)
    return document


def detected_apps(apps, home, environ):
    # @implements s-a9f3dp
    # @tested-by #ut-k8k6ty
    # #im-f015ac8b
    for app in apps:
        module = app_module(app)
        detect = getattr(module, "detected", None)
        if detect is not None and detect(home, environ):
            yield getattr(module, "DISPLAY_NAME", app), module


def choose(prompt, options, *, default):
    while True:
        answer = input(f"{prompt} ").strip().lower()
        if not answer:
            return default
        for option in options:
            if answer in (option[0], option):
                return option


def select_integrations(detected):
    # @implements s-e8r4nk
    # @implements s-o6j8wr
    # @implements s-b9p6dv
    # @implements s-f5x9rv
    # @implements s-k8v2zr
    # @tested-by #ut-n2v5mc
    # #im-7d926fb1
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        return []
    detected = list(detected)
    if not detected:
        print("No supported apps detected.")
        return []
    print(f"Detected {', '.join(name for name, _ in detected)}.")
    try:
        mode = choose("Install app support for [A]ll / [s]elected / [n]one?",
                      ("all", "selected", "none"), default="none")
        if mode == "all":
            return detected
        if mode == "selected":
            return [(name, module) for name, module in detected
                    if choose(f"Install app support for {name}? [Y]es / [n]o",
                              ("yes", "no"), default="yes") == "yes"]
    except (EOFError, KeyboardInterrupt):
        print()
    return []


def setup(executable, apps):
    home = Path.home()
    initialize_profile(home)
    failed = []
    for name, module in select_integrations(detected_apps(apps, home, os.environ)):
        try:
            configure_app(module, executable, install=True)
        except (OSError, ValueError, RuntimeError) as exc:
            failed.append(f"{name}: {exc}")
    if failed:
        raise RuntimeError("\n".join(failed))
