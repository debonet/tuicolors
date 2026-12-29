"""Layer directory, application and state patterns from YAML configuration."""

from dataclasses import dataclass, field, replace
from fnmatch import fnmatchcase
import os
from pathlib import Path
from random import choice
import re

from tuicolors_colors import (
    COLOR_CHANNELS, STATUS_COLOR_REFERENCE, STATUS_REFERENCE,
    add_color_modifiers, legacy_color, parse_pattern, status_color_key, structured_color_rule,
)
from tuicolors_files import DEFAULT_STATE_FILE, ignore_project_config, read_yaml, update_yaml
from tuicolors_theme_history import record_theme_use
from tuicolors_themes import ThemeResolver, installed_themes, rules, theme_name

GLOB_TOKENS = re.compile(r"\[[^\]]+\]|[*?]")
SCOPE = re.compile(r"(app|dir|directory|status)\((.*)\)")
VARIANT = re.compile(r"\$theme\.[^\s.,$\[\]*?]+")
SHELL_APPS = frozenset({"bash", "fish", "tcsh", "zsh"})


def status_sequence(value):
    return isinstance(value, list) and any(
        isinstance(frame, str) and STATUS_REFERENCE.fullmatch(frame) for frame in value
    )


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
    if app in SHELL_APPS and prefix in {"working", "completed", "error"}:
        return prefix
    return state


def scope_selector(key):
    # @implements s-tc0016
    # @implements s-tc0017
    # @implements s-tc0028
    # @tested-by #ut-d2h6rw
    # #im-d2b6ab53
    if match := SCOPE.fullmatch(key):
        kind, pattern = match.groups()
        kind = "directory" if kind == "dir" else kind
    elif key.startswith(("app-", "directory-")):
        kind, _, pattern = key.partition("-")
    elif key.startswith(("app(", "dir(", "directory(", "status(")):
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
    if not isinstance(document, dict) or not document or not document.keys() <= legacy_keys:
        return document
    colors = []
    for state in ("working", "completed", "blocked"):
        expression = document.get(f"color-{state}")
        if expression is None and "color" in document:
            base = legacy_color(document["color"])
            working = add_color_modifiers("dark dark", base)
            completed = add_color_modifiers("dark", base)
            expression = {"working": working, "completed": completed,
                          "blocked": [completed, working]}[state]
        if expression is not None:
            colors.append({f"status({state})": {"colors": {"bg": legacy_color(expression)}}})
    normalized = {"allow-in-git": document["allow-in-git"]} if "allow-in-git" in document else {}
    if colors:
        normalized["directory(*)"] = [{"app(codex)": colors}]
    return normalized


def normalize(document):
    return normalize_rules(migrate_flat_config(document))


def normalize_rules(rows, ancestors=()):
    # @implements s-tc0029
    # @implements s-tc0193
    # @tested-by #ut-j3m8ps
    # #im-323c18de
    if id(rows) in ancestors:
        raise ValueError("circular YAML scope")
    ancestors = (*ancestors, id(rows))
    if isinstance(rows, list):
        return [normalize_rules(row, ancestors) if isinstance(row, dict) and len(row) == 1 else row
                for row in rows]
    if isinstance(rows, dict):
        normalized = []
        for key, value in rows.items():
            if isinstance(key, str):
                if selector := scope_selector(key):
                    kind, pattern = selector
                    key = f"{kind}({pattern})"
                    value = normalize_rules(value, ancestors)
                else:
                    key, value = structured_color_rule(key, value)
            normalized.append({key: value})
        mapping = {key: value for row in normalized for key, value in row.items()}
        return mapping if len(mapping) == len(normalized) else normalized
    return rows


def rule_color(rule):
    # @implements s-g8r4mc
    # @tested-by #ut-y8r2mk
    # #im-4cde8823
    try:
        if rule.value is None:
            raise ValueError("has no color. Quote hexadecimal colors in YAML, such as '#050505'.")
        return parse_pattern(rule.value)
    except (ValueError, OverflowError) as exc:
        raise rule.error(f"{rule.key}: {exc}") from exc


@dataclass
class AppRules:
    path: Path | None = None
    colors: dict = field(default_factory=lambda: {channel: [] for channel in COLOR_CHANNELS})
    values: dict = field(default_factory=dict)

    def add(self, rule):
        # @implements s-tc0037
        # @implements s-tc0054
        # @tested-by #ut-g4m8rx
        # #im-7e20ab5f
        if rule.key in {"theme", "colorset"}:
            self.add_palette(rule)
            return
        if rule.key == "colors":
            self.add_colors(rule, "*")
            return
        self.values[rule.key] = rule

    def add_colors(self, rule, pattern):
        # @implements s-tc0036
        # @tested-by #ut-k9c5bf
        # #im-450ef627
        if not isinstance(rule.value, dict):
            raise rule.error("colors must be a mapping of bg and font")
        for channel, value in rule.value.items():
            if channel not in COLOR_CHANNELS:
                raise rule.error(f"expected bg or font in colors, got {channel}")
            entry = replace(rule, key=f"{rule.key}.{channel}", value=value)
            self.colors[channel].append((pattern, rule_color(entry), entry))

    def add_status(self, rule, pattern):
        # @implements s-tc0063
        # @implements s-tc0064
        # @implements s-tc0079
        # @tested-by #ut-c3v9dx
        # #im-34d2a7e1
        if isinstance(rule.value, str) and VARIANT.fullmatch(rule.value):
            colors = {channel: f"{rule.value}.colors.{channel}" for channel in COLOR_CHANNELS}
            self.add_colors(replace(rule, value=colors), pattern)
            return
        if status_sequence(rule.value):
            for frame in rule.value:
                if type(frame) not in (int, float) and not (
                    isinstance(frame, str) and STATUS_REFERENCE.fullmatch(frame)
                ):
                    raise rule.error(f"{rule.key}: expected a $status(name) reference or a duration in milliseconds")
            colors = {
                channel: [f"{frame}.colors.{channel}" if isinstance(frame, str) else frame for frame in rule.value]
                for channel in COLOR_CHANNELS
            }
            self.add_colors(replace(rule, value=colors), pattern)
            return
        for option in rules(rule.value, rule.source, rule.value_node, rule.chain):
            if option.key == "colors":
                self.add_colors(replace(option, node=option.node or rule.node, key=f"{rule.key}.colors"), pattern)

    def add_palette(self, rule):
        # @implements s-tc0076
        # @implements s-tc0077
        # @implements s-tc0078
        # @implements s-tc0080
        # @tested-by #ut-h5c7pq
        # #im-ee7176a3
        if not isinstance(rule.value, dict):
            raise rule.error(f"{rule.key} must be a mapping of named variants")
        for name, variant in rule.value.items():
            if rule.key == "theme" and name == "description":
                if not isinstance(variant, str) or not variant.strip():
                    raise rule.error("theme.description must be a nonempty string")
                self.values["theme.description"] = replace(rule, key="theme.description", value=variant)
                continue
            if not isinstance(name, str) or not VARIANT.fullmatch(f"$theme.{name}") or not isinstance(variant, dict):
                raise rule.error(f"each {rule.key} variant needs a name and a mapping")
            colors = variant if rule.key == "colorset" else variant.get("colors", {})
            if not isinstance(colors, dict):
                raise rule.error(f"{rule.key}.{name}.colors must be a mapping of bg and font")
            if rule.key == "theme":
                for key, value in variant.items():
                    if key != "colors":
                        path = f"theme.{name}.{key}"
                        self.values[path] = replace(rule, key=path, value=value)
            for channel, value in colors.items():
                if channel not in COLOR_CHANNELS:
                    raise rule.error(f"expected bg or font in {rule.key}, got {name}.{channel}")
                key = f"theme.{name}.colors.{channel}"
                entry = replace(rule, key=key, value=value)
                rule_color(entry)
                self.values[key] = entry
                self.values[f"{name}.{channel}"] = entry


@dataclass
class AppConfig:
    app: str
    path: Path
    colors: dict
    values: dict

    def color(self, state, *, channel="bg"):
        # @implements s-tc0066
        # @tested-by #ut-m8b2qf
        # #im-12fbca90
        definition = self.find_color(channel, state)
        if definition is None:
            return None
        frames = self.expand_color(*definition, ())
        return frames if any(expression is not None for expression, _ in frames) else None

    def find_color(self, channel, state):
        # @implements s-tc0014
        # @implements s-tc0024
        # @implements s-tc0127
        # @implements s-r4m8wq
        # @tested-by #ut-p9g5bc
        # #im-b8572fde
        for pattern, value, origin in reversed(self.colors[channel]):
            if fnmatchcase(state, pattern):
                return status_color_key(state, channel), value, origin
        fallback = "working" if state == "active" else state_family(self.app, state)
        if fallback != state:
            return self.find_color(channel, fallback)
        return None

    def expand_color(self, key, value, origin, chain):
        # @implements s-tc0056
        # @implements s-tc0057
        # @implements s-tc0058
        # @implements s-tc0059
        # @implements s-tc0062
        # @implements s-tc0065
        # @implements s-tc0067
        # @tested-by #ut-n4x7zk
        # #im-71a52df9
        if key in chain:
            path = " -> ".join(f"${name}" for name in (*chain, key))
            raise origin.error(f"circular color reference for {self.app}: {path}")

        def lookup(reference):
            if status_reference := STATUS_COLOR_REFERENCE.fullmatch(reference):
                state, channel = status_reference.groups()
                definition = self.find_color(channel, state)
                if definition is None and state == "working":
                    definition = self.find_color(channel, "completed")
                if definition is None and state in {"working", "completed"}:
                    return [(None, None)]
                if definition is None and any(
                    self.find_color(other, state) is not None for other in COLOR_CHANNELS
                ):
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
        # @implements s-tc0011
        # @implements s-tc0033
        # @implements s-tc0192
        # @tested-by #ut-p6x9vk
        # #im-26a00ec4
        self.directory = directory.resolve()
        user_config = (home if home is not None else Path.home()) / ".tuicolors"
        self.sources = config_sources(self.directory, user_config)
        self.themes = ThemeResolver()
        self.rules = []
        self.home_allow_in_git = False
        self.protected = {path.resolve() for path in self.sources}
        for path in self.sources:
            if path == user_config and path.is_dir():
                # v2 used this location as an optional directory for its settings.
                continue
            relative = os.path.relpath(self.directory, path.parent)
            if local_document is not None and path == self.directory / ".tuicolors":
                document, node = local_document, None
            else:
                document, node = read_yaml(path, with_node=True, allow_sequence=True)
            self.add(document, relative, path, node)
            if path == user_config:
                self.home_allow_in_git = document_entry(document, "allow-in-git", False)
        self.protected.update(path.resolve() for path in self.themes.stamps)

    def add(self, document, relative, source, node=None):
        # @implements s-tc0013
        # @implements s-tc0023
        # @implements s-tc0025
        # @implements s-tc0026
        # @tested-by #ut-r9f3xw
        # #im-1418ad93
        scopes = []
        for rule in self.themes.expand(migrate_flat_config(document), source, node):
            if rule.key == "allow-in-git":
                if not isinstance(rule.value, bool):
                    raise rule.error("allow-in-git must be true or false")
                continue
            selector = self.read_selector(rule)
            branch = selector[1] if selector is not None and selector[0] == "directory" else "*"
            scopes.append((specificity(branch), rule, selector))
        for _, rule, selector in sorted(scopes, key=lambda scope: scope[0]):
            self.rules.extend(self.scope_rules(rule, selector, relative))

    @staticmethod
    def read_selector(rule):
        try:
            return scope_selector(rule.key)
        except ValueError as exc:
            raise rule.error(str(exc)) from exc

    def scope_rules(self, rule, selector, relative, apps=(), matches=True, ancestors=()):
        # @implements s-tc0018
        # @implements s-tc0020
        # @implements s-tc0021
        # @implements s-tc0022
        # @implements s-tc0072
        # @implements s-tc0073
        # @implements s-tc0081
        # @implements s-y3k8jm
        # @tested-by #ut-v7q4nc
        # #im-3bad728e
        if selector is None or selector[0] == "status":
            definitions = AppRules()
            if selector is not None:
                definitions.add_status(rule, selector[1])
            elif rule.key == "state-file":
                try:
                    definitions.path = state_path(self.directory, rule.value)
                except ValueError as exc:
                    raise rule.error(str(exc)) from exc
            else:
                definitions.add(rule)
            if matches:
                yield apps, definitions, rule
            return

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
            if child is not None and child[0] == kind:
                raise option.error(f"{kind} scopes cannot directly contain other {kind} scopes")
            yield from self.scope_rules(option, child, relative, apps, matches, ancestors)

    def for_app(self, app):
        # @implements s-tc0015
        # @implements s-tc0055
        # @implements s-tc0082
        # @tested-by #ut-b9r5ph
        # #im-141ab5f9
        effective = AppRules(path=self.directory / DEFAULT_STATE_FILE)
        for definitions, _ in self.matching_rules(app):
            if definitions.path is not None:
                effective.path = definitions.path
            for channel, rules in definitions.colors.items():
                effective.colors[channel].extend(rules)
            effective.values.update(definitions.values)
        if effective.path in self.protected:
            raise ValueError(f"state-file refers to a tuicolors config: {effective.path}")
        return AppConfig(app, effective.path, effective.colors, effective.values)

    def matching_rules(self, app):
        # @implements s-tc0019
        # @implements s-tc0024
        # @tested-by #ut-x3c8mw
        # #im-e39d07fa
        for patterns, definitions, rule in self.rules:
            if all(fnmatchcase(app, pattern) for pattern in patterns):
                yield definitions, rule

    def state_paths(self):
        if not self.rules:
            return set()
        paths = {self.directory / DEFAULT_STATE_FILE}
        for _, definitions, _ in self.rules:
            path = definitions.path
            if path is not None:
                if path in self.protected:
                    raise ValueError(f"state-file refers to a tuicolors config: {path}")
                paths.add(path)
        return paths


def set_colors(directory, directory_glob, app_glob, channel, colors):
    # @implements s-tc0145
    # @implements s-tc0155
    # @implements s-e2m5bk
    # @implements s-w3v8cz
    # @tested-by #ut-k3v7cn
    # #im-0718addf
    overrides = {f"status({state})": {"colors": {channel: value}} for state, value in colors.items()}
    set_options(directory, directory_glob, app_glob, overrides)


def set_palette(directory, directory_glob, app_glob, color):
    # @implements s-tc0136
    # @implements s-tc0137
    # @implements s-tc0138
    # @implements s-tc0139
    # @implements s-tc0140
    # @tested-by #ut-b6q8tf
    # #im-1d9c5580
    if Path(directory_glob).is_absolute() or not directory_glob or not app_glob:
        raise ValueError("provide a relative directory pattern and a non-empty app pattern")
    palette = {"description": f"set via `tuicolors set color {color}`"}
    for variant, modifier in (("darker", "dark"), ("lighter", "light")):
        background = add_color_modifiers(modifier, color)
        palette[variant] = {"colors": {"bg": background, "font": f"contrast {background}"}}

    def edit_palette(body):
        rows = ordered_rows(body)
        if rows and entry_matches(rows[-1], "theme") and isinstance(rows[-1]["theme"], dict):
            rows[-1] = {"theme": {**rows[-1]["theme"], **palette}}
        else:
            rows.append({"theme": palette})
        return rows

    def edit(document):
        return edit_tail_section(document, f"directory({directory_glob})", lambda body:
                                 edit_tail_section(body, f"app({app_glob})", edit_palette))

    update_config(directory, edit)


def set_options(directory, directory_glob, app_glob, overrides):
    # @implements s-tc0027
    # @implements s-tc0130
    # @implements s-tc0146
    # @implements s-t7x6kn
    # @tested-by #ut-p8n3rf
    # #im-cffe5927
    if Path(directory_glob).is_absolute() or not directory_glob or not app_glob:
        raise ValueError("provide a relative directory pattern and a non-empty app pattern")
    if "state-file" in overrides:
        path = state_path(directory, overrides["state-file"])
        if path in {source.resolve() for source in config_sources(directory)}:
            raise ValueError(f"state-file refers to a tuicolors config: {path}")
    def replace_options(options):
        for key, value in overrides.items():
            if key == "state-file":
                options = replace_entry(options, key, lambda _: value)
                continue
            previous = document_entry(options, key, {})
            if isinstance(previous, dict) and isinstance(previous.get("colors", {}), dict):
                merged = {**previous, "colors": {**previous.get("colors", {}), **value["colors"]}}
                options = replace_entry(options, key, lambda _: merged)
            else:
                options = [*ordered_rows(options), {key: value}]
        return options

    def edit(document):
        directory_key = f"directory({directory_glob})"
        app_key = f"app({app_glob})"
        apps = replace_entry(document_entry(document, directory_key, []), app_key, replace_options)
        return set_document_entry(document, directory_key, apps)

    update_config(directory, edit)


def assign_field(mapping, path, value):
    if not isinstance(mapping, dict):
        raise ValueError("cannot assign a nested field beneath a non-mapping value")
    key, *children = path
    if children:
        value = assign_field(mapping.get(key, {}), children, value)
    return {**mapping, key: value}


def set_variable(directory, directory_glob, app_glob, field, value):
    # @implements s-q5cc6n
    # @implements s-t3wp9j
    # @implements s-c5gs7h
    # @implements s-r6mg2t
    # @implements s-jx3z6n
    # @tested-by #ut-v6k9qb
    # #im-52fe841b
    if Path(directory_glob).is_absolute() or not directory_glob or app_glob == "":
        raise ValueError("provide a relative directory pattern and a non-empty app pattern")
    key, *path = re.split(r"\.(?![^()]*\))", field)
    if not all(part and not any(char.isspace() for char in part)
               for part in (key, *path)):
        raise ValueError("provide a non-empty variable name or dot-separated field")
    selector = scope_selector(key)
    if selector is not None and selector[0] != "status":
        raise ValueError("select directory and application scope with --dir and --app")
    if key == "allow-in-git":
        if path or app_glob is not None or directory_glob != "*" or not isinstance(value, bool):
            raise ValueError("allow-in-git takes a boolean for the whole configuration")
        set_allow_in_git(directory, value)
        return

    def edit_field(body):
        if not path:
            return edit_tail_section(body, key, lambda _: value)
        rows = ordered_rows(body)
        last_matches = bool(rows and entry_matches(rows[-1], key))
        merges_fields = selector is not None or key in {"theme", "colorset", "colors"}
        if last_matches and isinstance(rows[-1][key], dict):
            return edit_tail_section(body, key, lambda previous: assign_field(previous, path, value))
        previous = {} if merges_fields else document_entry(body, key, {})
        return [*rows, {key: assign_field(previous, path, value)}]

    def edit_scope(body):
        return edit_field(body) if app_glob is None else edit_tail_section(
            body, f"app({app_glob})", edit_field
        )

    update_config(directory, lambda document: edit_tail_section(
        document, f"directory({directory_glob})", edit_scope
    ))


def set_theme(directory, directory_glob, app_glob, name, *, resolve_random=True):
    # @implements s-tc0090
    # @implements s-tc0091
    # @implements s-tc0092
    # @implements s-tc0093
    # @implements s-tc0094
    # @implements s-tc0095
    # @tested-by #ut-g7r4hx
    # #im-b729c0f6
    if resolve_random and name == "random":
        candidates = installed_themes()
        if not candidates:
            raise ValueError("no themes are installed")
        name = choice(candidates)
    theme_name(name)
    if Path(directory_glob).is_absolute() or not directory_glob or app_glob == "":
        raise ValueError("provide a relative directory pattern and a non-empty app pattern")

    def edit(document):
        key = f"directory({directory_glob})"
        reference = {"include": name}
        if app_glob is None:
            def without_selected_theme(body):
                return edit_document_sections(body, key, lambda options: remove_theme_includes(options) or None)

            updated = without_selected_theme(document)
            updated = edit_document_sections(updated, "app(*)", lambda body: without_selected_theme(body) or None)
            if directory_glob == "*":
                updated = remove_theme_includes(updated)
            return edit_tail_section(updated, key, lambda body: [*ordered_rows(body), reference])

        app_key = f"app({app_glob})"
        updated = remove_app_first_rules(document, app_key, key, all_directories=directory_glob == "*")
        updated = edit_document_sections(updated, key, lambda body: [
            row for row in ordered_rows(body) if not entry_matches(row, app_key)
        ] or None)
        return edit_tail_section(updated, key, lambda body: [*ordered_rows(body), {app_key: [reference]}])

    with record_theme_use(name):
        update_config(directory, edit)
    return name


def remove_theme_includes(document):
    def remove(body):
        updated = edit_document_sections(body, "include", lambda _: None)
        return edit_document_sections(updated, "theme", lambda value: None if isinstance(value, str) else value)

    updated = remove(document)
    return edit_document_sections(updated, "app(*)", lambda body: remove(body) or None)


def remove_app_first_rules(document, app_key, directory_key, *, all_directories):
    def edit(body):
        rows = ordered_rows(body)
        kept = []
        for row in rows:
            if entry_matches(row, directory_key):
                continue
            if all_directories and isinstance(row, dict) and len(row) == 1:
                key = next(iter(row))
                selector = scope_selector(key) if isinstance(key, str) else None
                if selector is None or selector[0] != "directory":
                    continue
            kept.append(row)
        return body if rows == kept else kept or None

    return edit_document_sections(document, app_key, edit)


def set_allow_in_git(directory, allow):
    update_config(directory, lambda document: set_document_entry(document, "allow-in-git", allow))


def update_config(directory, edit):
    # @implements s-tc0034
    # @implements s-tc0096
    # @implements s-tc0097
    # @implements s-bh4p2m
    # @tested-by #ut-z4h9mv
    # #im-5d5ae820
    config_path = directory / ".tuicolors"

    def edit_and_validate(document):
        updated = normalize(edit(normalize(document)))
        config = Config(directory, local_document=updated)
        config.state_paths()
        home_allow = config.home_allow_in_git
        ignore_project_config(config_path, allow_in_git=document_entry(updated, "allow-in-git", home_allow),
                              home_allow_in_git=home_allow)
        return updated

    update_yaml(config_path, edit_and_validate, allow_sequence=True)


def ordered_rows(rows):
    if isinstance(rows, dict):
        return [{key: value} for key, value in rows.items()]
    if isinstance(rows, list):
        return rows.copy()
    raise ValueError("expected a YAML mapping or sequence of rules")


def entry_matches(row, key):
    return isinstance(row, dict) and row.keys() == {key}


def document_entry(document, key, default):
    if isinstance(document, dict):
        return document.get(key, default)
    return next((row[key] for row in reversed(document) if entry_matches(row, key)), default)


def set_document_entry(document, key, value):
    if isinstance(document, dict):
        return {**document, key: value}
    return replace_entry(document, key, lambda _: value)


def edit_tail_section(document, key, edit):
    if isinstance(document, dict) and (key not in document or key == next(reversed(document))):
        return {**document, key: edit(document.get(key, []))}
    rows = ordered_rows(document)
    if rows and entry_matches(rows[-1], key):
        rows[-1] = {key: edit(rows[-1][key])}
    else:
        rows.append({key: edit([])})
    return rows


def edit_document_sections(document, key, edit):
    rows = []
    for row in ordered_rows(document):
        if entry_matches(row, key):
            value = edit(row[key])
            if value is not None:
                rows.append({key: value})
        else:
            rows.append(row)
    if isinstance(document, dict):
        return {name: value for row in rows for name, value in row.items()}
    return rows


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
