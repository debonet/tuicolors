"""Warn once per terminal kind about installed effects it cannot apply."""

import os
import sys

import yaml

from tuicolors_config import scope_selector
from tuicolors_files import file_lock, read_yaml, write_text
from tuicolors_theme_history import theme_history_path
from tuicolors_themes import Rule, ThemeResolver, rules


EFFECTS = {"wallpaper": "set_wallpaper", "shader": "set_shader"}


# @implements s-p7t4j2
# @tested-by #ut-f6q7nv
# #im-5ae9d31b
def installed_theme_effects(names):
    resolver = ThemeResolver()
    for name in names:
        source = resolver.directory / f"{name}.yml"
        yield from rule_effects(resolver, Rule(
            "include", name, source, None, (), None,
        ))


def rule_effects(resolver, rule):
    key, value = rule.key, rule.value
    try:
        if key == "include" or key == "theme" and isinstance(value, str):
            path, _ = resolver.locate(rule)
            if not path.is_file():
                return
            source, body, node, chain = resolver.load(rule)
        elif key == "theme" and isinstance(value, dict):
            for variant in value.values():
                if isinstance(variant, dict):
                    yield from (effect for effect in EFFECTS
                                if variant.get(effect) is not None)
            return
        elif scope_selector(key) and isinstance(value, (dict, list)):
            source, body, node, chain = (
                rule.source, value, rule.value_node, rule.chain,
            )
        else:
            if key in EFFECTS and value is not None:
                yield key
            return
        for child in rules(body, source, node, chain):
            yield from rule_effects(resolver, child)
    except (OSError, ValueError, yaml.YAMLError):
        return


# @implements s-t5y4c8
# @implements s-r6j4x9
# @implements s-m9n4x7
# @tested-by #ut-n4a9rx
# @tested-by #ut-s7p3br
# #im-368bb2d4
def warn_install_effects(selected, effects):
    name, adapter = selected or (os.environ.get("TERM_PROGRAM", ""), None)
    terminal = name.strip().casefold()
    if not terminal or not terminal.isprintable():
        return
    unavailable = {
        effect for effect, method in EFFECTS.items()
        if not callable(getattr(adapter, method, None))
    }
    if not unavailable:
        return
    warnings = unavailable.intersection(effects)
    if not warnings:
        return

    path = theme_history_path().with_name("terminal-install-warnings.yml")
    try:
        with file_lock(path):
            emitted = read_yaml(path)
            previous = emitted.get(terminal, [])
            if not isinstance(previous, list):
                previous = []
            previous = {effect for effect in previous
                        if isinstance(effect, str) and effect in EFFECTS}
            warnings.difference_update(previous)
            if warnings:
                emitted[terminal] = sorted(warnings | previous)
                write_text(path, yaml.safe_dump(emitted, sort_keys=True))
    except (OSError, ValueError):
        pass

    for effect in sorted(warnings):
        print(f"tuicolors: warning: live {effect} changes are unavailable in "
              f"{terminal}", file=sys.stderr)
