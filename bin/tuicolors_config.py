"""Layer directory, application and state patterns from YAML configuration."""

from dataclasses import dataclass, field
from fnmatch import fnmatchcase
import os
from pathlib import Path
from random import choice
import re

from tuicolors_colors import COLOR_PREFIX, canonical_references, color_key, color_selector, legacy_color, parse_pattern
from tuicolors_files import ignore_project_config, read_yaml, update_yaml
from tuicolors_themes import ThemeResolver, installed_themes, mapping_child, rule_error, theme_name

DEFAULT_FILE = ".tuicolors-state"
DEFAULT_PATH = Path(__file__).with_name("tuicolors_default.yml")
DEFAULTS = read_yaml(DEFAULT_PATH)
GLOB_TOKENS = re.compile(r"\[[^\]]+\]|[*?]")


def entries(value, label):
    if not isinstance(value, list):
        raise ValueError(f"{label}: expected a YAML list of mappings")
    for item in value:
        if not isinstance(item, dict) or len(item) != 1:
            raise ValueError(f"{label}: expected a single entry per mapping")
        yield next(iter(item.items()))


def specificity(pattern):
    wildcards = GLOB_TOKENS.findall(pattern)
    literal_count = len(pattern) - sum(map(len, wildcards))
    return not wildcards, literal_count, -wildcards.count("*"), -len(wildcards)


def state_family(app, state):
    prefix = state.partition("-")[0]
    if app == "zsh" and prefix in {"working", "completed", "error"}:
        return prefix
    return state


def pattern_name(key, prefix):
    if not isinstance(key, str) or not key.startswith(prefix) or len(key) == len(prefix):
        raise ValueError(f"expected a {prefix}<pattern> key")
    return key[len(prefix):]


def state_path(directory, value):
    if not isinstance(value, str) or not value.strip() or Path(value).is_absolute():
        raise ValueError("state-file must be a path relative to the current directory")
    return (directory / value).resolve()


def migrate_flat_config(document):
    legacy_keys = {"color", "color-working", "color-blocked", "color-completed", "working", "blocked", "errorfile", "allow-in-git"}
    if not document or not document.keys() <= legacy_keys:
        return document
    colors = []
    for state in ("working", "completed", "blocked"):
        expression = document.get(f"color-{state}")
        if expression is None and "color" in document:
            base = legacy_color(document["color"])
            expression = {"working": f"dark dark {base}", "completed": f"dark {base}",
                          "blocked": [f"dark {base}", f"dark dark {base}"]}[state]
        if expression is not None:
            colors.append({f"bg-color-{state}": legacy_color(expression)})
    normalized = {"allow-in-git": document["allow-in-git"]} if "allow-in-git" in document else {}
    if colors:
        normalized["directory-*"] = [{"app-codex": colors}]
    return normalized


def normalize(document):
    normalized = migrate_flat_config(document).copy()
    for directory, rows in normalized.items():
        if isinstance(directory, str) and directory.startswith("directory-"):
            normalized[directory] = normalize_rules(rows, directory_scope=True)
    return normalized


def normalize_rules(rows, *, directory_scope=False):
    if not isinstance(rows, list):
        return rows
    normalized = []
    for row in rows:
        if not isinstance(row, dict) or len(row) != 1:
            normalized.append(row)
            continue
        key, value = next(iter(row.items()))
        if isinstance(key, str):
            key = color_key(key)
            if directory_scope and key.startswith("app-"):
                value = normalize_rules(value)
            elif color_selector(key) is not None:
                value = canonical_references(value)
        normalized.append({key: value})
    return normalized


def rule_color(rule):
    try:
        if rule.value is None:
            raise ValueError("has no color. Quote hexadecimal colors in YAML, such as '#050505'.")
        return parse_pattern(rule.value)
    except (ValueError, OverflowError) as exc:
        raise rule.error(f"{rule.key}: {exc}") from exc


@dataclass
class AppRules:
    path: Path | None = None
    colors: dict = field(default_factory=lambda: {channel: [] for channel in COLOR_PREFIX})
    values: dict = field(default_factory=dict)

    def add(self, rule):
        selector = color_selector(rule.key)
        if selector is None:
            self.values[rule.key] = rule
            return
        channel, pattern = selector
        if not pattern:
            raise rule.error(f"expected a state pattern after {rule.key}")
        self.colors[channel].append((pattern, rule_color(rule), rule))


@dataclass
class AppConfig:
    app: str
    path: Path
    colors: dict
    values: dict

    def color(self, state, *, channel="bg"):
        definition = self.find_color(channel, state)
        return self.expand_color(*definition, ()) if definition is not None else None

    def find_color(self, channel, state):
        for pattern, value, origin in reversed(self.colors[channel]):
            if fnmatchcase(state, pattern):
                return f"{COLOR_PREFIX[channel]}{state}", value, origin
        fallback = "working" if state == "active" else state_family(self.app, state)
        if fallback != state:
            return self.find_color(channel, fallback)
        return None

    def expand_color(self, key, value, origin, chain):
        if key in chain:
            path = " -> ".join(f"${name}" for name in (*chain, key))
            raise origin.error(f"circular color reference for {self.app}: {path}")

        def lookup(reference):
            selector = color_selector(reference)
            if selector is not None:
                definition = self.find_color(*selector)
            elif reference in self.values:
                rule = self.values[reference]
                definition = reference, rule_color(rule), rule
            else:
                definition = None
            if definition is None:
                raise origin.error(f"{origin.key}: undefined color reference ${reference} for {self.app}")
            return self.expand_color(*definition, (*chain, key))

        return value.expand(lookup)


class Config:
    def __init__(self, directory, *, home=None, local_document=None):
        self.directory = directory.resolve()
        user_config = (home if home is not None else Path.home()) / ".tuicolors"
        self.sources = config_sources(self.directory, user_config)
        self.themes = ThemeResolver()
        self.rules = []
        self.add(DEFAULTS, ".", DEFAULT_PATH)
        self.protected = {path.resolve() for path in self.sources}
        for path in self.sources:
            if path == user_config and path.is_dir():
                # v2 used this location as an optional directory for its settings.
                continue
            relative = os.path.relpath(self.directory, path.parent)
            if local_document is not None and path == self.directory / ".tuicolors":
                document, node = local_document, None
            else:
                document, node = read_yaml(path, with_node=True)
            self.add(document, relative, path, node)

    def add(self, document, relative, source, node=None):
        matching = []
        for key, rows in normalize(document).items():
            section = mapping_child(node, key)
            try:
                if key == "allow-in-git":
                    if not isinstance(rows, bool):
                        raise ValueError("allow-in-git must be true or false")
                    continue
                directory = pattern_name(key, "directory-")
                if Path(directory).is_absolute():
                    raise ValueError("directory patterns must be relative to the configuration file")
            except ValueError as exc:
                raise rule_error(source, section, (), str(exc)) from exc
            app_rules = [self.app_rules(rule) for rule in self.themes.expand(rows, source, section)]
            if fnmatchcase(relative, directory.removeprefix("./") or "."):
                matching.append((directory, app_rules))
        for _, rules in sorted(matching, key=lambda item: specificity(item[0])):
            self.rules.extend(rules)

    def app_rules(self, rule):
        definitions = AppRules()
        if not rule.key.startswith("app-"):
            if rule.key == "state-file":
                raise rule.error("state-file is only valid in app sections")
            definitions.add(rule)
            return "*", definitions
        try:
            app = pattern_name(rule.key, "app-")
        except ValueError as exc:
            raise rule.error(str(exc)) from exc
        for option in self.themes.expand(rule.value, rule.source, rule.value_node, rule.chain):
            if option.key.startswith("app-"):
                raise option.error("app sections are only valid at directory scope")
            if option.key == "state-file":
                try:
                    definitions.path = state_path(self.directory, option.value)
                except ValueError as exc:
                    raise option.error(str(exc)) from exc
                continue
            definitions.add(option)
        return app, definitions

    def for_app(self, app):
        effective = AppRules(path=self.directory / DEFAULT_FILE)
        for pattern, definitions in self.rules:
            if fnmatchcase(app, pattern):
                if definitions.path is not None:
                    effective.path = definitions.path
                for channel, rules in definitions.colors.items():
                    effective.colors[channel].extend(rules)
                effective.values.update(definitions.values)
        if effective.path in self.protected:
            raise ValueError(f"state-file refers to a tuicolors config: {effective.path}")
        return AppConfig(app, effective.path, effective.colors, effective.values)

    def state_paths(self):
        paths = {self.directory / DEFAULT_FILE}
        for _, definitions in self.rules:
            path = definitions.path
            if path is not None:
                if path in self.protected:
                    raise ValueError(f"state-file refers to a tuicolors config: {path}")
                paths.add(path)
        return paths


def set_options(directory, directory_glob, app_glob, overrides):
    if Path(directory_glob).is_absolute() or not directory_glob or not app_glob:
        raise ValueError("provide a relative directory pattern and a non-empty app pattern")
    if "state-file" in overrides:
        path = state_path(directory, overrides["state-file"])
        if path in {source.resolve() for source in config_sources(directory)}:
            raise ValueError(f"state-file refers to a tuicolors config: {path}")
    def replace_options(options):
        for key, value in overrides.items():
            options = replace_entry(options, key, lambda _: value)
        return options

    def edit(document):
        directory_key = f"directory-{directory_glob}"
        app_key = f"app-{app_glob}"
        apps = replace_entry(document.get(directory_key, []), app_key, replace_options)
        return {**document, directory_key: apps}

    update_config(directory, edit)


def set_theme(directory, directory_glob, app_glob, name):
    if name == "random":
        candidates = installed_themes()
        if not candidates:
            raise ValueError("no themes are installed")
        name = choice(candidates)
    theme_name(name)
    if Path(directory_glob).is_absolute() or not directory_glob or app_glob == "":
        raise ValueError("provide a relative directory pattern and a non-empty app pattern")

    def append_reference(rows):
        if not isinstance(rows, list):
            raise ValueError("expected a YAML sequence of rules")
        return [*rows, {"theme": name}]

    def edit(document):
        key = f"directory-{directory_glob}"
        rows = document.get(key, [])
        if app_glob is None:
            rows = append_reference(rows)
        else:
            rows = replace_entry(rows, f"app-{app_glob}", append_reference)
        return {**document, key: rows}

    update_config(directory, edit)
    return name


def set_allow_in_git(directory, allow):
    update_config(directory, lambda document: {**document, "allow-in-git": allow})


def update_config(directory, edit):
    config_path = directory / ".tuicolors"

    def edit_and_validate(document):
        updated = normalize(edit(normalize(document)))
        Config(directory, local_document=updated).state_paths()
        ignore_project_config(config_path, allow_in_git=updated.get("allow-in-git", False))
        return updated

    update_yaml(config_path, edit_and_validate)


def replace_entry(rows, key, update):
    # Keep earlier rules and copy the edited list even when it came from an alias.
    if not isinstance(rows, list):
        raise ValueError("expected a YAML sequence of rules")
    rows = rows.copy()
    for index in range(len(rows) - 1, -1, -1):
        if isinstance(rows[index], dict) and rows[index].keys() == {key}:
            rows[index] = {key: update(rows[index][key])}
            break
    else:
        rows.append({key: update([])})
    return rows


def config_sources(directory, user_config=None):
    user_config = user_config if user_config is not None else Path.home() / ".tuicolors"
    ancestors = (parent / ".tuicolors" for parent in reversed((directory, *directory.parents)))
    return list(dict.fromkeys((user_config, *ancestors)))
