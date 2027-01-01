"""Initialize user settings and offer optional app integrations."""

import os
from pathlib import Path
import sys

import yaml

from tuicolors_apps import app_module
from tuicolors_bootstrap import ROOT
from tuicolors_config import (
    compact_scope_rows, normalize_rules, ordered_rows, serialize_config,
    update_config,
)
from tuicolors_files import file_lock, parse_yaml, write_text
from tuicolors_theme_history import migrate_theme_state
from tuicolors_themes import install_theme, install_theme_files, migrate_theme_registry


THEME_PACKS = (
    ROOT / "modules" / "default-theme-pack",
    ROOT / "theme-packs" / "coolors-trending",
    ROOT / "theme-packs" / "visual-styles",
)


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
    # @implements s-y8z5g4
    # @tested-by #ut-p6s9xd
    # #im-d5b48e29
    initialize_home_config(home)
    migrate_theme_registry()
    migrate_theme_state()
    for source in THEME_PACKS:
        if source.is_dir():
            register_bundled_theme_pack(source)


def register_bundled_theme_pack(source):
    # @implements s-q8m3v6
    # @implements s-z7n5x4
    # @tested-by #ut-n5f4ck
    # #im-855ac729
    install_theme(source, replace=False, normalize=normalize_rules,
                  skip_existing=True, refresh=matches_previous_palette)


def matches_previous_palette(target, document):
    if (target.is_symlink() or not target.is_file()
            or not isinstance(document, dict)):
        return False
    theme = document.get("theme")
    if not isinstance(theme, dict):
        return False
    previous = {**document, "theme": {
        name: {key: value for key, value in variant.items() if key != "palette"}
        if isinstance(variant, dict) else variant
        for name, variant in theme.items()
    }}
    if previous == document:
        return False
    try:
        installed, _ = parse_yaml(target.read_text(encoding="utf-8"))
    except (ValueError, OSError, yaml.YAMLError):
        return False
    return installed == previous


def bundled_app_theme(module):
    filename = getattr(module, "__file__", None)
    if not filename or Path(filename).name != "__init__.py":
        return None
    package = Path(filename).parent
    for filename in ("theme", "theme.yml"):
        source = package / filename
        if source.is_file():
            return f"app_{package.name}", source
    return None


def register_app_theme(name, source):
    # @implements s-q6w4mt
    # @implements s-n8p3sw
    # @implements s-k5d2tx
    # @implements s-x7z1wr
    # @implements s-g6f9jp
    # @implements s-y8z5qm
    # @implements s-m9a7hj
    # @implements s-f7m2kq
    # @tested-by #ut-c7h5mv
    # #im-d1f4bc25
    install_theme_files({name: source}, replace=False, normalize=normalize_rules,
                        skip_existing=True)


def app_theme_defaults(document, module, name):
    # @implements s-t6z3pc
    # @implements s-w8g5my
    # @implements s-j2n7vd
    # @implements s-tc0185
    # @implements s-r9c7ms
    # @tested-by #ut-c3q8ah
    # #im-ce2144ac
    migrate = getattr(module, "migrate_defaults", None)
    if migrate is not None:
        document = migrate(document)
    include = {"include": name}
    rows = ordered_rows(document)
    positions = [index for index, row in enumerate(rows) if row == include]
    if positions:
        for index in reversed(positions[:-1]):
            del rows[index]
    else:
        rows.insert(0, include)
    return compact_scope_rows(rows) if isinstance(document, dict) else rows


def configure_app(module, executable, *, install):
    # @implements s-f7z3wk
    # @implements s-j6t8ra
    # @implements s-v5j7nq
    # @implements s-b4r9kh
    # @tested-by #ut-a3c6yk
    # #im-a9f3c725
    theme = bundled_app_theme(module) if install else None
    if theme is not None:
        register_app_theme(*theme)
    module.configure(executable, install=install)
    if theme is not None:
        name, _ = theme
        home = Path.home().resolve()
        initialize_home_config(home)
        update_config(home, lambda document: app_theme_defaults(document, module, name))


def restore_app_defaults(document, previous, module):
    # @implements s-c4w8ge
    # @implements s-p3n8kr
    # @tested-by #ut-b9f3sz
    # #im-c6d9b31f
    restore = getattr(module, "restore_defaults", None)
    if restore is not None:
        document = restore(document)
    theme = bundled_app_theme(module)
    if theme is None:
        return document
    name, _ = theme
    installed = getattr(module, "is_installed", None)
    enabled = (installed() if installed is not None
               else {"include": name} in ordered_rows(previous))
    if enabled:
        register_app_theme(*theme)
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
