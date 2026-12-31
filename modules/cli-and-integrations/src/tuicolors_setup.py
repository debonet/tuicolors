"""Initialize user settings and offer optional app integrations."""

import os
from pathlib import Path
import sys

from tuicolors_apps import app_module
from tuicolors_bootstrap import ROOT
from tuicolors_config import normalize_rules
from tuicolors_files import file_lock, write_text
from tuicolors_themes import install_theme


THEME_PACKS = (
    ROOT / "modules" / "default-theme-pack",
    ROOT / "theme-packs" / "coolors-trending",
    ROOT / "theme-packs" / "visual-styles",
)


def initialize_profile(home):
    # @implements s-k9r4dw
    # @implements s-w5g7zm
    # @implements s-z4j6g8
    # @tested-by #ut-p6s9xd
    # #im-d5b48e29
    config = home / ".tuicolors"
    with file_lock(config):
        if not config.exists() and not config.is_symlink():
            template = Path(__file__).with_name("tuicolors_default.yml")
            write_text(config, template.read_text(encoding="utf-8"))
    for source in THEME_PACKS:
        if source.is_dir():
            install_theme(source, replace=False, normalize=normalize_rules,
                          skip_existing=True)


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
            module.configure(executable, install=True)
        except (OSError, ValueError, RuntimeError) as exc:
            failed.append(f"{name}: {exc}")
    if failed:
        raise RuntimeError("\n".join(failed))
