"""Layer directory, application and state patterns from YAML configuration."""

from dataclasses import dataclass, field
from fnmatch import fnmatchcase
import os
from pathlib import Path
from random import choice
import re

from tuicolors_colors import COLOR_PREFIX, canonical_references, color_key, color_selector, legacy_color, parse_pattern
from tuicolors_files import ignore_project_config, read_yaml, update_yaml
from tuicolors_themes import ThemeResolver, installed_themes, rules, theme_name

DEFAULT_FILE = ".tuicolors-state"
DEFAULT_PATH = Path(__file__).with_name("tuicolors_default.yml")
DEFAULTS = read_yaml(DEFAULT_PATH)
GLOB_TOKENS = re.compile(r"\[[^\]]+\]|[*?]")
SCOPE = re.compile(r"(app|dir|directory)\((.*)\)")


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


def scope_selector(key):
    if match := SCOPE.fullmatch(key):
        kind, pattern = match.groups()
        kind = "directory" if kind == "dir" else kind
    elif key.startswith(("app-", "directory-")):
        kind, _, pattern = key.partition("-")
    elif key.startswith(("app(", "dir(", "directory(")):
        raise ValueError(f"expected a closing parenthesis in {key}")
    else:
        return None
    if not pattern:
        raise ValueError(f"{kind} scope requires a pattern")
    if kind == "directory" and Path(pattern).is_absolute():
        raise ValueError("directory patterns must be relative to the configuration file")
    return kind, pattern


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
        normalized["directory(*)"] = [{"app(codex)": colors}]
    return normalized


def normalize(document):
    return normalize_rules(migrate_flat_config(document))


def normalize_rules(rows, ancestors=()):
    if id(rows) in ancestors:
        raise ValueError("circular YAML scope")
    ancestors = (*ancestors, id(rows))
    if isinstance(rows, list):
        return [normalize_rules(row, ancestors) if isinstance(row, dict) and len(row) == 1 else row
                for row in rows]
    if isinstance(rows, dict):
        normalized = {}
        for key, value in rows.items():
            if isinstance(key, str):
                if selector := scope_selector(key):
                    kind, pattern = selector
                    key = f"{kind}({pattern})"
                    value = normalize_rules(value, ancestors)
                else:
                    key = color_key(key)
                    if color_selector(key) is not None:
                        value = canonical_references(value)
            if key in normalized:
                raise ValueError(f"duplicate rule {key!r}; use a YAML sequence to keep both entries")
            normalized[key] = value
        return normalized
    return rows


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
        if definition is None:
            return None
        frames = self.expand_color(*definition, ())
        return frames if any(expression is not None for expression, _ in frames) else None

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
                if definition is None and selector == ("font", "working"):
                    definition = self.find_color("font", "completed")
                if definition is None and selector in {("font", "working"), ("font", "completed")}:
                    return [(None, None)]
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
        scopes = []
        for rule in rules(migrate_flat_config(document), source, node, (), allow_mapping=True):
            if rule.key == "allow-in-git":
                if not isinstance(rule.value, bool):
                    raise rule.error("allow-in-git must be true or false")
                continue
            selector = self.read_selector(rule)
            if selector is None:
                raise rule.error("expected a directory(...) or app(...) scope at the top level")
            kind, pattern = selector
            scopes.append((specificity(pattern if kind == "directory" else "*"), rule, selector))
        for _, rule, selector in sorted(scopes, key=lambda scope: scope[0]):
            self.rules.extend(self.scope_rules(rule, selector, relative))

    @staticmethod
    def read_selector(rule):
        try:
            return scope_selector(rule.key)
        except ValueError as exc:
            raise rule.error(str(exc)) from exc

    def scope_rules(self, rule, selector, relative, apps=(), matches=True, ancestors=()):
        if id(rule.value) in ancestors:
            raise rule.error("circular YAML scope")
        ancestors = (*ancestors, id(rule.value))
        kind, pattern = selector
        if kind == "directory":
            matches = matches and fnmatchcase(relative, pattern.removeprefix("./") or ".")
        else:
            apps = (*apps, pattern)

        for option in self.themes.expand(rule.value, rule.source, rule.value_node, rule.chain):
            child = self.read_selector(option)
            if child is not None:
                if child[0] == kind:
                    raise option.error(f"{kind} scopes cannot directly contain other {kind} scopes")
                yield from self.scope_rules(option, child, relative, apps, matches, ancestors)
                continue
            definitions = AppRules()
            if option.key == "state-file":
                try:
                    definitions.path = state_path(self.directory, option.value)
                except ValueError as exc:
                    raise option.error(str(exc)) from exc
            else:
                definitions.add(option)
            if matches:
                yield apps, definitions

    def for_app(self, app):
        effective = AppRules(path=self.directory / DEFAULT_FILE)
        for patterns, definitions in self.rules:
            if all(fnmatchcase(app, pattern) for pattern in patterns):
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
        directory_key = f"directory({directory_glob})"
        app_key = f"app({app_glob})"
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

    def edit(document):
        key = f"directory({directory_glob})"
        rows = ordered_rows(document.get(key, []))
        reference = {"theme": name}
        if app_glob is None:
            return {**document, key: [*rows, reference]}

        app_key = f"app({app_glob})"
        updated = remove_app_first_rules(document, app_key, key, all_directories=directory_glob == "*")
        rows = [row for row in rows if not entry_matches(row, app_key)]
        return {**updated, key: [*rows, {app_key: [reference]}]}

    update_config(directory, edit)
    return name


def remove_app_first_rules(document, app_key, directory_key, *, all_directories):
    if app_key not in document:
        return document
    rows = ordered_rows(document[app_key])
    kept = []
    for row in rows:
        if entry_matches(row, directory_key):
            continue
        if all_directories and isinstance(row, dict) and len(row) == 1:
            key = next(iter(row))
            if isinstance(key, str) and scope_selector(key) is None:
                continue
        kept.append(row)
    if rows == kept:
        return document
    updated = document.copy()
    if kept:
        updated[app_key] = kept
    else:
        del updated[app_key]
    return updated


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


def ordered_rows(rows):
    if isinstance(rows, dict):
        return [{key: value} for key, value in rows.items()]
    if isinstance(rows, list):
        return rows.copy()
    raise ValueError("expected a YAML mapping or sequence of rules")


def entry_matches(row, key):
    return isinstance(row, dict) and row.keys() == {key}


def replace_entry(rows, key, update):
    rows = ordered_rows(rows)
    for index in range(len(rows) - 1, -1, -1):
        if entry_matches(rows[index], key):
            rows[index] = {key: update(rows[index][key])}
            break
    else:
        rows.append({key: update([])})
    return rows


def config_sources(directory, user_config=None):
    user_config = user_config if user_config is not None else Path.home() / ".tuicolors"
    ancestors = (parent / ".tuicolors" for parent in reversed((directory, *directory.parents)))
    return list(dict.fromkeys((user_config, *ancestors)))
