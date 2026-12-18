"""Layer directory, application and state patterns from YAML configuration."""

from dataclasses import dataclass
from fnmatch import fnmatchcase
import os
from pathlib import Path
import re

from tuicolors_colors import checked_frames, legacy_color
from tuicolors_files import ignore_project_config, read_yaml, update_yaml

DEFAULT_FILE = ".tuicolors-state"
DEFAULTS = read_yaml(Path(__file__).with_name("tuicolors_default.yml"))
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
            colors.append({f"color-{state}": legacy_color(expression)})
    normalized = {"allow-in-git": document["allow-in-git"]} if "allow-in-git" in document else {}
    if colors:
        normalized["directory-*"] = [{"app-codex": colors}]
    return normalized


def normalize(document):
    normalized = migrate_flat_config(document).copy()
    for directory, apps in normalized.items():
        if not isinstance(directory, str) or not directory.startswith("directory-"):
            continue
        app_rules = []
        for app, options in entries(apps, directory):
            rules = []
            for key, value in entries(options, app):
                if isinstance(key, str) and key.startswith("colordef-"):
                    key = f"color-{key.removeprefix('colordef-')}"
                rules.append({key: value})
            app_rules.append({app: rules})
        normalized[directory] = app_rules
    return normalized


@dataclass
class AppConfig:
    app: str
    path: Path
    colors: list

    def color(self, state):
        for pattern, value in reversed(self.colors):
            if fnmatchcase(state, pattern):
                return value
        fallback = "working" if state == "active" else state_family(self.app, state)
        if fallback != state:
            return self.color(fallback)
        return None


class Config:
    def __init__(self, directory, *, home=None, local_document=None):
        self.directory = directory.resolve()
        user_config = (home if home is not None else Path.home()) / ".tuicolors"
        self.sources = config_sources(self.directory, user_config)
        self.rules = []
        self.add(DEFAULTS, ".")
        self.protected = {path.resolve() for path in self.sources}
        for path in self.sources:
            if path == user_config and path.is_dir():
                # v2 used this location as an optional directory for its settings.
                continue
            relative = os.path.relpath(self.directory, path.parent)
            if local_document is not None and path == self.directory / ".tuicolors":
                document = local_document
            else:
                document = read_yaml(path)
            try:
                self.add(document, relative)
            except (ValueError, OverflowError) as exc:
                raise ValueError(f"{path}: {exc}") from exc

    def add(self, document, relative):
        matching = []
        for key, apps in normalize(document).items():
            if key == "allow-in-git":
                if not isinstance(apps, bool):
                    raise ValueError("allow-in-git must be true or false")
                continue
            directory = pattern_name(key, "directory-")
            if Path(directory).is_absolute():
                raise ValueError("directory patterns must be relative to the configuration file")
            app_rules = []
            for key, settings in entries(apps, key):
                app = pattern_name(key, "app-")
                path = None
                colors = []
                for key, value in entries(settings, key):
                    if key == "state-file":
                        path = state_path(self.directory, value)
                    else:
                        pattern = pattern_name(key, "color-")
                        if value is None:
                            raise ValueError(f"{key} has no color. Quote hexadecimal colors in YAML, such as '#050505'.")
                        try:
                            colors.append((pattern, checked_frames(value)))
                        except (ValueError, OverflowError) as exc:
                            raise ValueError(f"{key}: {exc}") from exc
                app_rules.append((app, path, colors))
            if fnmatchcase(relative, directory.removeprefix("./") or "."):
                matching.append((directory, sorted(app_rules, key=lambda item: specificity(item[0]))))
        for _, rules in sorted(matching, key=lambda item: specificity(item[0])):
            self.rules.extend(rules)

    def for_app(self, app):
        path = self.directory / DEFAULT_FILE
        colors = []
        for pattern, override, definitions in self.rules:
            if fnmatchcase(app, pattern):
                if override is not None:
                    path = override
                colors.extend(definitions)
        if path in self.protected:
            raise ValueError(f"state-file refers to a tuicolors config: {path}")
        colors.sort(key=lambda item: specificity(item[0]))
        return AppConfig(app, path, colors)

    def state_paths(self):
        paths = {self.directory / DEFAULT_FILE}
        for _, path, _ in self.rules:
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


def set_allow_in_git(directory, allow):
    update_config(directory, lambda document: {**document, "allow-in-git": allow})


def update_config(directory, edit):
    config_path = directory / ".tuicolors"

    def edit_and_validate(document):
        updated = edit(normalize(document))
        Config(directory, local_document=updated).state_paths()
        ignore_project_config(config_path, allow_in_git=updated.get("allow-in-git", False))
        return updated

    update_yaml(config_path, edit_and_validate)


def replace_entry(rows, key, update):
    # Keep earlier rules and copy the edited list even when it came from an alias.
    rows = rows.copy()
    for index in range(len(rows) - 1, -1, -1):
        if key in rows[index]:
            rows[index] = {key: update(rows[index][key])}
            break
    else:
        rows.append({key: update([])})
    return rows


def config_sources(directory, user_config=None):
    user_config = user_config if user_config is not None else Path.home() / ".tuicolors"
    ancestors = (parent / ".tuicolors" for parent in reversed((directory, *directory.parents)))
    return list(dict.fromkeys((user_config, *ancestors)))
