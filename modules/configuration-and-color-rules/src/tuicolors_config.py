"""Layer directory, application and state patterns from YAML configuration."""

from dataclasses import dataclass, field, replace
from fnmatch import fnmatchcase
import math
import os
from pathlib import Path
from random import choice
import re

from tuicolors_colors import (
    COLOR_CHANNELS, DURATION, STATE_COLOR_REFERENCE, STATE_REFERENCE,
    ColorPattern, add_color_modifiers, color_expressions, is_stop,
    legacy_color, parse_pattern, state_color_key, state_rule_key, state_rule_reference,
    structured_color_rule, window_frames,
)
from tuicolors_files import (
    DEFAULT_STATE_FILE, VERSION, ignore_project_config, read_versioned,
    serialize_versioned, update_versioned, version_major,
)
from tuicolors_theme_history import record_theme_use
from tuicolors_themes import (
    Rule, ThemeResolver, app_theme_reference, function_reference, installed_themes,
    rule_entries, rules, theme_include, theme_name,
)
from tuicolors_visuals import (
    ANSI_COLOR_FIELDS, ANSI_PALETTE_NAMES, PAIRED_VISUALS, VARIANT,
    VISUAL_COLOR_FIELDS, VISUAL_FIELDS, visual_fields,
)
from tuicolors_visuals import shader_name as shader_name

GLOB_TOKENS = re.compile(r"\[[^\]]+\]|[*?]")
SCOPE = re.compile(r"(app|dir|directory|state)\((.*)\)")
FIELD_SCOPE = re.compile(r"(dir|directory|app|state)\(([^)]*)\)(?=\.|$)")
SCOPE_ORDER = ("dir", "app", "state")
THEME_FIELDS = frozenset({"theme", "include", "colorset"})
DIRECTORY_APP_FIELDS = THEME_FIELDS | {"timeouts"}
ANSI_ENTRY = re.compile(rf"({VARIANT.pattern})\.palette\.([^.]+)")
VARIANT_COLORS = re.compile(rf"{VARIANT.pattern}\.colors")
SHELL_APPS = frozenset({"bash", "fish", "tcsh", "zsh"})
STATE_PREFIX = re.compile(r"[^\s(),$\[\]*?]+\*")
PREFIX_STATE_ALIAS = re.compile(rf"\$state\(({STATE_PREFIX.pattern})\)")
REMOVED_FIELD = object()


def state_sequence(value):
    return isinstance(value, list) and any(
        isinstance(frame, str) and (
            STATE_REFERENCE.fullmatch(frame) or VARIANT.fullmatch(frame)
        )
        for frame in value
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


def matching_state_family(app, state):
    return "working" if state == "active" else state_family(app, state)


def scope_selector(key):
    # @implements s-tc0016
    # @implements s-tc0017
    # @implements s-tc0028
    # @implements s-5c0075
    # @tested-by #ut-d2h6rw
    # #im-d2b6ab53
    if match := SCOPE.fullmatch(key):
        kind, pattern = match.groups()
        kind = "directory" if kind == "dir" else kind
    elif key.startswith(("app-", "directory-")):
        kind, _, pattern = key.partition("-")
    elif key.startswith(("app(", "dir(", "directory(", "state(")):
        raise ValueError(f"expected a closing parenthesis in {key}")
    else:
        return None
    if not pattern:
        raise ValueError(f"{kind} scope requires a pattern")
    if kind == "directory" and Path(pattern).is_absolute():
        raise ValueError("directory patterns must be relative to the configuration file")
    return kind, pattern


def split_field_path(path, *, allow_absolute_directory=False):
    # @implements s-5c0072
    # @implements s-5c0045
    # @implements s-v6b2n5
    # @implements s-a9q5f2
    # @tested-by #ut-j5dy8q
    # #im-7936b1e5
    selectors = {}
    rank = -1
    while match := FIELD_SCOPE.match(path):
        kind, pattern = match.groups()
        kind = "dir" if kind == "directory" else kind
        index = SCOPE_ORDER.index(kind)
        if index <= rank:
            raise ValueError("selectors must appear once in dir, app, state order")
        if not pattern:
            raise ValueError(f"{kind} scope requires a pattern")
        if kind == "dir" and not allow_absolute_directory and Path(pattern).is_absolute():
            raise ValueError("directory patterns must be relative to the configuration file")
        selectors[kind] = pattern
        rank = index
        path = path[match.end():]
        if not path:
            return selectors, ""
        path = path[1:]
    if any(not re.fullmatch(r"[^.\s()]+", part) for part in path.split(".")):
        raise ValueError("provide a valid dot-separated field")
    return selectors, path


def validate_function_output(document, source):
    # @implements s-v2k7jr
    # @implements s-c8q4jn
    # @tested-by #ut-t6w3bx
    # #im-b5e3c7ad
    pending = [document]
    seen = set()
    while pending:
        body = pending.pop()
        if id(body) in seen:
            continue
        seen.add(id(body))
        for key, value, _, _ in rule_entries(body, source, None, ()):
            if key == "include" or (key == "theme" and isinstance(value, str)):
                raise ValueError("function output cannot contain an include")
            if key == "state-file":
                raise ValueError("function output cannot set state-file")
            selector = scope_selector(state_rule_key(key)) if isinstance(key, str) else None
            if selector and isinstance(value, (dict, list)) and not state_sequence(value):
                pending.append(value)


def state_path(directory, value):
    if not isinstance(value, str) or not value.strip() or Path(value).is_absolute():
        raise ValueError("state-file must be a path relative to the current directory")
    return (directory / value).resolve()


CONFIG_DEFAULT = {"version": VERSION, "rules": {}}
LAUNCH_DEFAULT_RULES = {
    "state(launched)": "$state(completed)",
    "state(launched*)": "$state(completed*)",
}
LITERAL_RULES = {"description", "include", "label", "name", "shader", "title", "wallpaper"}


def has_config_version(document):
    return isinstance(document, dict) and "version" in document and (
        "rules" in document
        or (next(iter(document)) == "version"
            and version_major(document["version"]) is not None)
    )


# @implements s-5c0064
# @implements s-5c0065
# @implements s-5c0066
# @implements s-5c0067
# @tested-by #ut-k6w9cf
# #im-8a4c320f
def rewrite_state_rules(body, memo, *, selectors=True):
    if isinstance(body, str):
        return state_rule_reference(body)
    if not isinstance(body, (dict, list)):
        return body
    identity = (id(body), selectors)
    if identity in memo:
        return memo[identity]
    if isinstance(body, list):
        rows = memo[identity] = []
        rows.extend(rewrite_state_rules(row, memo, selectors=selectors) for row in body)
        return rows
    keys = [state_rule_key(key) if selectors else key for key in body]
    collision = len(set(keys)) != len(keys)
    renamed = memo[identity] = [] if collision else {}
    for key, value in zip(keys, body.values()):
        child_selector = selectors and isinstance(key, str) and key.startswith((
            "app(", "app-", "dir(", "directory(", "directory-", "state(",
        ))
        if key not in LITERAL_RULES:
            value = rewrite_state_rules(value, memo, selectors=child_selector)
        if collision:
            renamed.append({key: value})
        else:
            renamed[key] = value
    return renamed


def migrate_config_to_v5(document):
    if has_config_version(document):
        extras = {key: value for key, value in document.items() if key not in CONFIG_DEFAULT}
        body = document.get("rules", extras)
        if "rules" in document and extras and isinstance(body, (dict, list)):
            body = [*ordered_rows(body), *ordered_rows(extras)]
    else:
        body = document
    return {"version": "5.0.0", "rules": rewrite_state_rules(body, {})}


CONFIG_MIGRATIONS = {0: migrate_config_to_v5, 4: migrate_config_to_v5}


def config_body(path, document):
    if unknown := document.keys() - CONFIG_DEFAULT.keys():
        names = ", ".join(map(str, unknown))
        raise ValueError(f"{path}: put configuration fields under rules: {names}")
    body = document.get("rules")
    if not isinstance(body, (dict, list)):
        raise ValueError(f"{path}: rules must be a YAML mapping or sequence")
    return body


def add_launch_defaults(body):
    body = migrate_flat_config(body)
    rows = ordered_rows(body)
    existing = {key for row in rows if isinstance(row, dict) for key in row}
    defaults = [{key: value} for key, value in LAUNCH_DEFAULT_RULES.items()
                if key not in existing]
    updated = defaults + rows
    return compact_scope_rows(updated) if isinstance(body, dict) else updated


HOME_CONFIG_MIGRATIONS = {"5.0.2": add_launch_defaults}


def version_components(version):
    release = re.split(r"[-+]", version, maxsplit=1)[0]
    return tuple(map(int, release.split(".")))


def migrate_home_config(path, document):
    version = version_components(document["version"])
    for target in sorted(HOME_CONFIG_MIGRATIONS, key=version_components):
        if version < version_components(target):
            migrate = HOME_CONFIG_MIGRATIONS[target]
            document = {"version": target, "rules": migrate(config_body(path, document))}
    return document


def is_home_config(path):
    return path.name == ".tuicolors" and path.parent.resolve() == Path.home().resolve()


def read_config(path, *, with_node=False, persist=True, home_config=None):
    # @implements s-k7v4jp
    # @implements s-5c0063
    # @implements s-5c0071
    # @implements s-z5q8mf
    # @implements s-f4m9vr
    # @implements s-n8q2kh
    # @tested-by #ut-j3w9kf
    # @tested-by #ut-j6r9cm
    # #im-5a66f32c
    if home_config is None:
        home_config = is_home_config(path)
    result = read_versioned(
        path, CONFIG_MIGRATIONS, default=CONFIG_DEFAULT,
        with_node=with_node, persist=persist, versioned=has_config_version,
        compatible=migrate_home_config if home_config else None,
    )
    if not with_node:
        return config_body(path, result)
    document, node = result
    rules_node = next((value for key, value in node.value if key.value == "rules"), None) if node else None
    return config_body(path, document), rules_node


def serialize_config(rules):
    # @implements s-5c0061
    # @tested-by #ut-f7j4vp
    # #im-5b6f2e82
    return serialize_versioned({"version": VERSION, "rules": rules})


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
            colors.append({f"state({state})": {"colors": {"bg": legacy_color(expression)}}})
    normalized = {"allow-in-git": document["allow-in-git"]} if "allow-in-git" in document else {}
    if colors:
        normalized["directory(*)"] = [{"app(codex)": colors}]
    return normalized


def normalize(document):
    return normalize_rules(migrate_flat_config(document))


def normalize_rules(rows, ancestors=()):
    # @implements s-tc0029
    # @implements s-5c0060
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
                key = state_rule_key(key)
                if selector := scope_selector(key):
                    kind, pattern = selector
                    key = f"{'dir' if kind == 'directory' else kind}({pattern})"
                    value = normalize_rules(value, ancestors)
                else:
                    key, value = structured_color_rule(key, value)
            normalized.append({key: value})
        mapping = {key: value for row in normalized for key, value in row.items()}
        return mapping if len(mapping) == len(normalized) else normalized
    return state_rule_reference(rows) if isinstance(rows, str) else rows


def rule_color(rule):
    # @implements s-5c0014
    # @tested-by #ut-y8r2mk
    # #im-4cde8823
    try:
        if rule.value is None:
            raise ValueError("has no color. Quote hexadecimal colors in YAML, such as '#050505'.")
        return parse_pattern(rule.value)
    except (ValueError, OverflowError) as exc:
        raise rule.error(f"{rule.key}: {exc}") from exc


def color_pair(value):
    if isinstance(value, str):
        palette_entry = ANSI_ENTRY.fullmatch(value)
        if VARIANT.fullmatch(value):
            prefix = f"{value}.colors"
        elif (VARIANT_COLORS.fullmatch(value)
              or palette_entry and palette_entry[2] in ANSI_PALETTE_NAMES):
            prefix = value
        else:
            return value
        return {channel: f"{prefix}.{channel}" for channel in COLOR_CHANNELS}
    return value


# @implements s-b6r7wp
# @tested-by #ut-j6n3tf
# #im-7ab83d4c
def idle_thresholds(rule):
    message = "timeouts.idle requires strictly increasing positive finite milliseconds"
    idle = rule.value["idle"]
    _, _, node, _ = next(
        entry for entry in rule_entries(
            rule.value, rule.source, rule.value_node, rule.chain,
        ) if entry[0] == "idle"
    )
    origin = replace(rule, node=node or rule.node)
    if not isinstance(idle, list) or any(type(value) not in (int, float) for value in idle):
        raise origin.error(message)
    try:
        seconds = tuple(value / 1000 for value in idle)
    except OverflowError as exc:
        raise origin.error(message) from exc
    if any(not math.isfinite(value) or value <= previous
           for previous, value in zip((0, *seconds), seconds)):
        raise origin.error(message)
    return seconds


@dataclass(frozen=True)
class StateAlias:
    state: str
    origin: Rule
    prefix: str | None = None

    def target(self, state):
        if self.prefix is not None:
            return self.state + state.removeprefix(self.prefix)
        return self.state


@dataclass(frozen=True)
class ScopedColorSequence:
    origin: Rule
    pattern: ColorPattern
    theme: bool

    @classmethod
    def parse(cls, rule):
        values = rule.value if isinstance(rule.value, list) else [rule.value]
        references = [
            value for value in values if isinstance(value, str)
            and not is_stop(value) and not DURATION.fullmatch(value)
        ]
        theme = all(VARIANT.fullmatch(value) for value in references)
        state = all(STATE_REFERENCE.fullmatch(value) for value in references)
        if (not references or not (theme or state)
                or any(isinstance(value, list) for value in values)):
            raise rule.error(
                f"{rule.key}: expected references to theme variants or to named"
                " states, with optional durations in milliseconds"
            )
        if state:
            value = [
                f"{frame}.colors.bg"
                if isinstance(frame, str) and STATE_REFERENCE.fullmatch(frame)
                else frame
                for frame in values
            ]
            rule_for_pattern = replace(rule, value=value)
        else:
            rule_for_pattern = rule
        pattern = rule_color(rule_for_pattern)
        return cls(rule, pattern, theme)

    @property
    def targets(self):
        return (
            reference.key if self.theme else reference.key.removesuffix(".colors.bg")
            for reference, _ in self.pattern.frames
        )

    def combine(self, sequences):
        fallback = next((frames for frames in sequences if frames is not None),
                        None)
        if fallback is None:
            return None
        default = 0.5 if self.pattern.repeat else None
        return [
            frame
            for (_, duration), frames in zip(self.pattern.frames, sequences)
            for frame in window_frames(
                fallback if frames is None else frames, duration, default,
            )
        ]


@dataclass
class AppRules:
    path: Path | None = None
    colors: dict = field(default_factory=lambda: {channel: [] for channel in COLOR_CHANNELS})
    values: dict = field(default_factory=dict)
    visual_rules: list = field(default_factory=list)
    visual_variants: dict = field(default_factory=dict)
    idle_timeout_rules: list = field(default_factory=list)
    function_scope: tuple[str, str | None] | None = None

    def add_timeouts(self, rule, pattern=None):
        if isinstance(rule.value, dict) and "idle" in rule.value:
            self.idle_timeout_rules.append((pattern, idle_thresholds(rule)))
            return True
        return False

    def add(self, rule):
        # @implements s-5c0011
        # @implements s-tc0054
        # @implements s-5c0018
        # @implements s-5c0019
        # @tested-by #ut-g4m8rx
        # #im-7e20ab5f
        if rule.key in {"theme", "colorset"}:
            self.add_palette(rule)
            return
        if rule.key == "colors":
            self.add_colors(rule, "*")
            return
        if rule.key in PAIRED_VISUALS or rule.key == "palette":
            if fields := visual_fields(rule, "scope"):
                self.visual_rules.append(("*", fields))
            return
        if rule.key == "timeouts":
            self.add_timeouts(rule)
        self.values[rule.key] = rule

    def add_colors(self, rule, pattern):
        # @implements s-tc0036
        # @implements s-h8g4t5
        # @implements s-vm2g9x
        # @implements s-q6v2zc
        # @implements s-5c0012
        # @implements s-5c0013
        # @tested-by #ut-k9c5bf
        # @tested-by #ut-c8h5td
        # #im-450ef627
        if state_sequence(rule.value):
            sequence = ScopedColorSequence.parse(rule)
            if not sequence.theme:
                raise rule.error(f"{rule.key}: expected a list of theme variants")
            self.add_color_sequence(pattern, sequence)
            return
        colors = color_pair(rule.value)
        if not isinstance(colors, dict):
            raise rule.error("colors must use bg and font, a theme variant, or a palette entry")
        for channel, value in colors.items():
            if channel not in COLOR_CHANNELS:
                raise rule.error(f"expected bg or font in colors, got {channel}")
            entry = replace(rule, key=f"{rule.key}.{channel}", value=value)
            self.colors[channel].append((pattern, rule_color(entry), entry))

    def add_color_sequence(self, pattern, sequence):
        for channel in COLOR_CHANNELS:
            self.colors[channel].append((pattern, sequence, sequence.origin))

    def add_state(self, rule, pattern, directory):
        # @implements s-5c0028
        # @implements s-5c0039
        # @implements s-5c0025
        # @implements s-5c0058
        # @implements s-5c0031
        # @implements s-5c0032
        # @implements s-5c0033
        # @implements s-5c0003
        # @implements s-l4p8mz
        # @tested-by #ut-c3v9dx
        # @tested-by #ut-p9j2fk
        # @tested-by #ut-j2k7vm
        # @tested-by #ut-q8m2kz
        # #im-34d2a7e1
        variant = isinstance(rule.value, str) and VARIANT.fullmatch(rule.value)
        if isinstance(rule.value, str):
            target = STATE_REFERENCE.fullmatch(rule.value)
            prefix_target = PREFIX_STATE_ALIAS.fullmatch(rule.value)
            if prefix_target and not STATE_PREFIX.fullmatch(pattern):
                raise rule.error("a wildcard alias requires a state prefix ending in '*'")
            if target or prefix_target:
                alias = (StateAlias(prefix_target[1][:-1], rule, pattern[:-1])
                         if prefix_target else StateAlias(target[1], rule))
                for channel in COLOR_CHANNELS:
                    self.colors[channel].append((pattern, alias, rule))
                self.visual_rules.append((pattern, alias))
                return
        if variant or state_sequence(rule.value):
            sequence = ScopedColorSequence.parse(rule)
            if sequence.theme:
                self.add_color_sequence(pattern, sequence)
            else:
                colors = {
                    channel: [
                        f"{frame}.colors.{channel}"
                        if isinstance(frame, str) and STATE_REFERENCE.fullmatch(frame)
                        else frame
                        for frame in rule.value
                    ]
                    for channel in COLOR_CHANNELS
                }
                self.add_colors(replace(rule, value=colors), pattern)
            self.visual_rules.append((pattern, sequence))
            return
        for option in rules(rule.value, rule.source, rule.value_node, rule.chain):
            if option.key == "colors":
                self.add_colors(replace(option, node=option.node or rule.node, key=f"{rule.key}.colors"), pattern)
            elif option.key == "state-file":
                if pattern != "*":
                    raise option.error("state-file requires state(*)")
                try:
                    self.path = state_path(directory, option.value)
                except ValueError as exc:
                    raise option.error(str(exc)) from exc
            elif option.key == "timeouts" and self.add_timeouts(option, pattern):
                continue
            elif visuals := visual_fields(option, rule.key):
                self.visual_rules.append((pattern, visuals))
            elif pattern == "*":
                self.values[option.key] = option

    def add_palette(self, rule):
        # @implements s-tc0076
        # @implements s-tc0077
        # @implements s-tc0078
        # @implements s-tc0080
        # @implements s-nh2f6k
        # @implements s-5c0038
        # @implements s-vm2g9x
        # @tested-by #ut-h5c7pq
        # @tested-by #ut-q8mv9r
        # #im-ee7176a3
        if not isinstance(rule.value, dict):
            raise rule.error(f"{rule.key} must be a mapping of named variants")
        for name, variant, node, variant_node in rule_entries(
            rule.value, rule.source, rule.value_node, rule.chain
        ):
            if rule.key == "theme" and name in ("name", "description"):
                key = f"theme.{name}"
                if not isinstance(variant, str) or not variant.strip():
                    raise rule.error(f"{key} must be a nonempty string")
                self.values[key] = replace(rule, key=key, value=variant)
                continue
            if not isinstance(name, str) or not VARIANT.fullmatch(f"$theme.{name}") or not isinstance(variant, dict):
                raise rule.error(f"each {rule.key} variant needs a name and a mapping")
            colors = variant if rule.key == "colorset" else color_pair(
                variant.get("colors", {})
            )
            if not isinstance(colors, dict):
                raise rule.error(
                    f"{rule.key}.{name}.colors must use bg and font or a palette entry"
                )
            scope = f"theme.{name}"
            visuals = self.visual_variants.setdefault(scope, {})
            if rule.key == "theme":
                for key, value, option_node, value_node in rule_entries(
                    variant, rule.source, variant_node, rule.chain
                ):
                    if key != "colors":
                        option = replace(rule, key=key, value=value,
                                         node=option_node or node or rule.node,
                                         value_node=value_node)
                        fields = visual_fields(option, scope)
                        visuals.update(fields)
                        if key == "palette":
                            for field, visual in fields.items():
                                _, name_key, channel = field.split(".")
                                self.values[visual.key] = replace(
                                    visual, value=value[name_key][channel]
                                )
                        else:
                            path = f"{scope}.{key}"
                            self.values[path] = replace(option, key=path)
            for channel, value in colors.items():
                if channel not in COLOR_CHANNELS:
                    raise rule.error(f"expected bg or font in {rule.key}, got {name}.{channel}")
                key = f"theme.{name}.colors.{channel}"
                entry = replace(rule, key=key,
                                value="default" if value is None else value)
                rule_color(entry)
                self.values[key] = entry
                self.values[f"{name}.{channel}"] = entry


@dataclass
class AppConfig:
    app: str
    path: Path
    colors: dict
    values: dict
    visual_rules: list = field(default_factory=list)
    visual_variants: dict = field(default_factory=dict)
    idle_timeouts: tuple = ()
    idle_timeout_rules: list = field(default_factory=list)

    def idle_timeouts_for(self, state, *, fallback=True):
        # @implements s-5c0004
        # @implements s-5c0005
        # @implements s-5c0006
        # @implements s-5c0007
        # @tested-by #ut-f8h3nq
        # #im-61d8af3e
        candidates = (state,)
        if fallback:
            candidates = dict.fromkeys((state, matching_state_family(self.app, state)))
        for candidate in candidates:
            for pattern, thresholds in reversed(self.idle_timeout_rules):
                if pattern is None or fnmatchcase(candidate, pattern):
                    return thresholds
        return self.idle_timeouts

    def color(self, state, *, channel="bg", fallback=True):
        # @implements s-tc0066
        # @tested-by #ut-m8b2qf
        # #im-12fbca90
        definition = self.find_color(channel, state, fallback=fallback)
        if definition is None:
            return None
        frames = self.expand_color(*definition, ())
        return frames if any(
            expression is not None for expression in color_expressions(frames)
        ) else None

    def find_color(self, channel, state, *, exact_pattern=False, fallback=True):
        # @implements s-tc0014
        # @implements s-5c0001
        # @implements s-tc0127
        # @implements s-r4m8wq
        # @implements s-5c0009
        # @tested-by #ut-p9g5bc
        # @tested-by #ut-w6n2gm
        # #im-b8572fde
        for pattern, value, origin in reversed(self.colors[channel]):
            matches = (state == pattern if exact_pattern else
                       fnmatchcase(state, pattern))
            if not matches:
                continue
            if isinstance(value, ScopedColorSequence) and all(
                target in self.visual_variants
                and f"{target}.colors.{channel}" not in self.values
                for target in value.targets
            ):
                continue
            return state_color_key(state, channel), value, origin
        if fallback and not exact_pattern:
            family = matching_state_family(self.app, state)
            if family != state:
                return self.find_color(channel, family, fallback=False)
        return None

    def expand_color(self, key, value, origin, chain):
        # @implements s-tc0056
        # @implements s-5c0026
        # @implements s-tc0058
        # @implements s-tc0059
        # @implements s-tc0062
        # @implements s-5c0029
        # @implements s-5c0030
        # @implements s-r3j7vf
        # @implements s-h5n7t9
        # @tested-by #ut-n4x7zk
        # @tested-by #ut-x8j5zp
        # #im-71a52df9
        if key in chain:
            path = " -> ".join(f"${name}" for name in (*chain, key))
            kind = "state" if isinstance(value, StateAlias) else "color"
            raise origin.error(f"circular {kind} reference for {self.app}: {path}")

        if isinstance(value, StateAlias):
            channel = key.rsplit(".", 1)[-1]
            state = key.removeprefix("state(").removesuffix(f").colors.{channel}")
            definition = self.find_color(channel, value.target(state))
            return self.expand_color(*definition, (*chain, key)) if definition else []

        def lookup(reference):
            reference = theme_palette_reference(reference)
            if state_reference := STATE_COLOR_REFERENCE.fullmatch(reference):
                state, channel = state_reference.groups()
                definition = self.find_color(channel, state)
                if definition is None and state == "working":
                    definition = self.find_color(channel, "completed")
                if definition is None and state in {"working", "completed"}:
                    return [(None, None)]
                if definition is None and any(
                    self.find_color(other, state) is not None for other in COLOR_CHANNELS
                ):
                    return [(None, None)]
            else:
                theme, variant, field = reference.split(".", 2) if (
                    reference.startswith("theme.") and reference.count(".") >= 2
                ) else ("", "", "")
                visual = self.visual_variants.get(f"{theme}.{variant}", {}).get(field)
                if field in VISUAL_COLOR_FIELDS and visual is not None:
                    resolved = self.visual_color_origin(visual)
                    if resolved is not None:
                        if resolved.value is None:
                            return [(None, None)]
                        return self.expand_color(
                            resolved.key, resolved.value, resolved, (*chain, key)
                        )
                rule = self.values.get(reference)
                definition = (reference, rule_color(rule), rule) if rule else None
            if definition is None:
                raise origin.error(f"{origin.key}: undefined color reference ${reference} for {self.app}")
            return self.expand_color(*definition, (*chain, key))

        if isinstance(value, ScopedColorSequence):
            field = key.rsplit(".", 2)[-2:]
            leaf = ".".join(field)
            sequences = [
                lookup(f"{target}.{leaf}")
                if f"{target}.{leaf}" in self.values or target not in self.visual_variants
                else None
                for target in value.targets
            ]
            return value.combine(sequences) or []
        return value.expand(lookup)

    def visuals(self, state, *, exact_pattern=False, fallback=True):
        # @implements s-gb3d4v
        # @implements s-5c0022
        # @implements s-k5uf2c
        # @implements s-5c0021
        # @implements s-6crx8k
        # @implements s-q7bn5r
        # @implements s-r6av8x
        # @implements s-5c0020
        # @implements s-c7hf2z
        # @implements s-n4ga8p
        # @implements s-t6qp3h
        # @implements s-z3dr9v
        # @implements s-5c0024
        # @implements s-hqp5x6
        # @implements s-y4aj86
        # @implements s-5c0010
        # @tested-by #ut-w8p3h9
        # @tested-by #ut-r4c9kh
        # @tested-by #ut-m5g8q2
        # @tested-by #ut-g7x5dn
        # #im-ae7a97c5
        return self.select_visuals(state, exact_pattern=exact_pattern,
                                   fallback=fallback)

    def select_visuals(self, state, *, exact_pattern=False, fallback=True,
                       fields=None, chain=()):
        candidates = (state,)
        if fallback and not exact_pattern:
            family = matching_state_family(self.app, state)
            candidates = dict.fromkeys((state, family, "completed"))
        selected = {}
        for candidate in candidates:
            for pattern, options in reversed(self.visual_rules):
                matches = (state == pattern if exact_pattern else
                           fnmatchcase(candidate, pattern))
                if not matches:
                    continue
                if isinstance(options, ScopedColorSequence):
                    options = self.sequence_visuals(
                        options, fields, selected.keys(), (*chain, state)
                    )
                elif isinstance(options, StateAlias):
                    options = self.alias_visuals(
                        options, candidate, fields, selected.keys(), (*chain, state)
                    )
                else:
                    options = self.resolve_visuals(options, fields, selected.keys())
                selected.update(options)
        return selected

    def alias_visuals(self, alias, state, fields, excluded, chain):
        if fields is None:
            fields = VISUAL_FIELDS | VISUAL_COLOR_FIELDS | {"cursor.shape"}
        fields = fields - excluded
        if not fields:
            return {}
        target = alias.target(state)
        if target in chain:
            path = " -> ".join((*chain, target))
            raise alias.origin.error(f"circular state reference: {path}")
        return self.select_visuals(target, fields=fields, chain=chain)

    def visual_color_origin(self, origin):
        if isinstance(origin.value, str):
            palette = self.values.get(origin.value)
            return replace(palette, value=rule_color(palette)) if palette else None
        return origin

    def resolve_visuals(self, options, fields, excluded):
        result = {}
        for key, origin in options.items():
            if key in excluded or fields is not None and key not in fields:
                continue
            if key in VISUAL_COLOR_FIELDS:
                origin = self.visual_color_origin(origin)
                if origin is None:
                    continue
                value = origin.value
                if value is not None:
                    value = self.expand_color(origin.key, value, origin, ())
            else:
                value = origin.value
            result[key] = value
        return result

    def sequence_visuals(self, sequence, fields, excluded, chain):
        # @implements s-5c0034
        # @implements s-5c0035
        # @implements s-5c0036
        # @implements s-5c0037
        # @implements s-rx6v92
        # @implements s-e5qj9v
        # @tested-by #ut-j2w5qm
        # @tested-by #ut-y9z3wx
        # #im-41a856fd
        if sequence.theme:
            variants = [
                self.resolve_visuals(self.visual_variants.get(target, {}), fields, excluded)
                for target in sequence.targets
            ]
        else:
            palette = ANSI_COLOR_FIELDS - excluded
            if fields is not None:
                palette &= fields
            if not palette:
                return {}
            variants = []
            for target in sequence.targets:
                state = STATE_REFERENCE.fullmatch(f"${target}")[1]
                if state in chain:
                    path = " -> ".join((*chain, state))
                    raise sequence.origin.error(f"circular palette state reference: {path}")
                variants.append(self.select_visuals(state, fields=palette, chain=chain))
        if not sequence.pattern.repeat:
            return variants[0]
        return sequence_leaves(sequence, variants)


def theme_palette_reference(reference):
    parts = reference.split(".")
    if (len(parts) == 4 and parts[0] == "theme"
            and parts[2] in ANSI_PALETTE_NAMES and parts[3] in COLOR_CHANNELS):
        parts.insert(2, "palette")
        return ".".join(parts)
    return reference


def sequence_leaves(sequence, variants):
    result = {}
    for variant in variants:
        for key, value in variant.items():
            if key in result:
                continue
            if key in VISUAL_COLOR_FIELDS:
                value = sequence.combine([
                    (step[key] if step[key] is not None else [(None, None)])
                    if key in step else None
                    for step in variants
                ])
            result[key] = value
    return result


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
        local_path = self.directory / ".tuicolors"

        def rules_at(path, *, with_node=False):
            if local_document is not None and path.resolve() == local_path:
                return (local_document, None) if with_node else local_document
            return read_config(path, with_node=with_node, home_config=path == user_config)

        self.themes = ThemeResolver(read_config=rules_at)
        self.rules = []
        self.home_allow_in_git = False
        self.protected = {path.resolve() for path in self.sources}
        for path in self.sources:
            if path == user_config and path.is_dir():
                # v2 used this location as an optional directory for its settings.
                continue
            relative = os.path.relpath(self.directory, path.parent)
            document, node = rules_at(path, with_node=True)
            self.add(document, relative, path, node)
            if path == user_config:
                self.home_allow_in_git = document_entry(document, "allow-in-git", False)
        self.protected.update(path.resolve() for path in self.themes.stamps)

    def add(self, document, relative, source, node=None):
        # @implements s-tc0013
        # @implements s-tc0023
        # @implements s-5c0002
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

    def scope_rules(self, rule, selector, relative, apps=(), matches=True,
                    ancestors=(), parent=None):
        # @implements s-tc0018
        # @implements s-tc0020
        # @implements s-tc0021
        # @implements s-tc0022
        # @implements s-tc0072
        # @implements s-tc0073
        # @implements s-5c0040
        # @implements s-y3k8jm
        # @implements s-g6p8vr
        # @tested-by #ut-v7q4nc
        # @tested-by #ut-k7s4vx
        # #im-3bad728e
        if selector is None or selector[0] == "state":
            definitions = AppRules()
            if selector is not None:
                definitions.add_state(rule, selector[1], self.directory)
            elif rule.key == "include" and (name := function_reference(rule.value)):
                if matches:
                    self.themes.register_function(name)
                    definitions.function_scope = relative, parent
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
            yield from self.scope_rules(option, child, relative, apps, matches,
                                        ancestors, parent=kind)

    def for_app(self, app, *, state=None):
        # @implements s-tc0015
        # @implements s-tc0055
        # @implements s-tc0082
        # @implements s-vr2n7m
        # @implements s-v8m4qa
        # @implements s-f4d2nk
        # @implements s-5c0008
        # @implements s-m4r7vc
        # @tested-by #ut-b9r5ph
        # @tested-by #ut-s4y7bc
        # @tested-by #ut-z3x8wv
        # #im-141ab5f9
        effective = AppRules(path=self.directory / DEFAULT_STATE_FILE)
        for definitions, _ in self.matching_rules(app, state=state):
            if definitions.path is not None:
                effective.path = definitions.path
            effective.idle_timeout_rules.extend(definitions.idle_timeout_rules)
            for channel, rules in definitions.colors.items():
                effective.colors[channel].extend(rules)
            effective.values.update(definitions.values)
            effective.visual_rules.extend(definitions.visual_rules)
            for variant, visuals in definitions.visual_variants.items():
                effective.visual_variants.setdefault(variant, {}).update(visuals)
        if effective.path in self.protected:
            raise ValueError(f"state-file refers to a tuicolors config: {effective.path}")
        idle_timeouts = next((
            thresholds for pattern, thresholds in reversed(effective.idle_timeout_rules)
            if pattern is None
        ), ())
        return AppConfig(app, effective.path, effective.colors, effective.values,
                         effective.visual_rules, effective.visual_variants,
                         idle_timeouts, effective.idle_timeout_rules)

    # @implements s-d6n4qp
    # @tested-by #ut-v8j5qc
    # #im-5f8c789e
    def has_app_rules(self, app):
        return any(
            any(pattern != "*" for pattern in patterns)
            and all(fnmatchcase(app, pattern) for pattern in patterns)
            for patterns, _, _ in self.rules
        )

    def matching_rules(self, app, *, state=None):
        # @implements s-tc0019
        # @implements s-5c0001
        # @implements s-k8j2wf
        # @tested-by #ut-x3c8mw
        # @tested-by #ut-a6n9vp
        # #im-e39d07fa
        for patterns, definitions, rule in self.rules:
            if all(fnmatchcase(app, pattern) for pattern in patterns):
                if definitions.function_scope is not None and state is not None:
                    yield from self.function_rules(rule, definitions.function_scope,
                                                   app, state)
                else:
                    yield definitions, rule

    def function_rules(self, rule, scope, app, state):
        # @implements s-h7r2km
        # @implements s-j6p3hv
        # @tested-by #ut-e7q2pk
        # #im-ad93c4f1
        relative, parent = scope
        source, document, node = self.themes.function_document(
            rule, self.directory, app, state,
        )
        try:
            validate_function_output(document, source)
            for option in self.themes.expand(document, source, node, rule.chain):
                selector = self.read_selector(option)
                if selector is not None and selector[0] == parent:
                    raise option.error(f"{parent} scopes cannot directly contain other {parent} scopes")
                for patterns, definitions, entry in self.scope_rules(option, selector, relative):
                    if all(fnmatchcase(app, pattern) for pattern in patterns):
                        yield definitions, entry
        except (ValueError, OverflowError, RecursionError) as exc:
            raise rule.error(f"{rule.value}: {exc}") from exc
        named = replace(rule, key="theme", value={"name": function_reference(rule.value)},
                        value_node=None)
        definitions = AppRules()
        definitions.add(named)
        yield definitions, named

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
    # @implements s-5c0056
    # @implements s-tc0155
    # @implements s-e2m5bk
    # @implements s-w3v8cz
    # @tested-by #ut-k3v7cn
    # #im-0718addf
    overrides = {f"state({state})": {"colors": {channel: value}} for state, value in colors.items()}
    set_options(directory, directory_glob, app_glob, overrides)


def set_palette(directory, directory_glob, app_glob, color):
    # @implements s-b7r2q4
    # @implements s-tc0137
    # @implements s-tc0138
    # @implements s-tc0139
    # @implements s-5c0055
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
        return edit_scoped_body(document, directory_glob, app_glob, edit_palette)

    update_config(directory, edit)


def set_options(directory, directory_glob, app_glob, overrides):
    # @implements s-tc0027
    # @implements s-tc0130
    # @implements s-5c0057
    # @implements s-t7x6kn
    # @tested-by #ut-p8n3rf
    # #im-cffe5927
    if Path(directory_glob).is_absolute() or not directory_glob or not app_glob:
        raise ValueError("provide a relative directory pattern and a non-empty app pattern")
    if "state-file" in overrides:
        validate_state_file(directory, overrides["state-file"])

    def replace_options(options):
        for key, value in overrides.items():
            if key == "state-file":
                options = edit_state_field(options, "*", key, value)
                continue
            _, state = scope_selector(key)
            for channel, expression in value["colors"].items():
                options = edit_state_field(options, state, f"colors.{channel}", expression)
        return options

    def edit(document):
        document = canonical_edit_scopes(document, directory_glob)
        directory_key = f"dir({directory_glob})"
        app_key = f"app({app_glob})"
        document = edit_document_sections(document, directory_key, lambda body:
            edit_document_sections(body, app_key, lambda options:
                repair_missing_colors(options, overrides)))
        return edit_tail_section(document, directory_key, lambda body:
                                 edit_tail_section(body, app_key, replace_options))

    update_config(directory, edit)


def repair_missing_colors(options, overrides):
    def remove_missing_colors(body, channels):
        if not isinstance(body, (list, dict)) or state_sequence(body):
            return body

        def remove(colors):
            return {channel: value for channel, value in colors.items()
                    if value is not None or channel not in channels} if isinstance(colors, dict) else colors

        return edit_document_sections(body, "colors", remove)

    for key, value in overrides.items():
        if key != "state-file":
            options = edit_document_sections(options, key, lambda body:
                remove_missing_colors(body, value["colors"]))
    return options


def assign_field(mapping, path, value):
    if not isinstance(mapping, dict):
        raise ValueError("cannot assign a nested field beneath a non-mapping value")
    key, *children = path
    if children:
        value = assign_field(mapping.get(key, {}), children, value)
    return {**mapping, key: value}


def validate_state_file(directory, value):
    path = state_path(directory, value)
    if path in {source.resolve() for source in config_sources(directory)}:
        raise ValueError(f"state-file refers to a tuicolors config: {path}")


def edit_named_field(body, field, value):
    key, *path = field.split(".")
    if not path:
        return edit_tail_section(body, key, lambda _: value)
    rows = ordered_rows(body)
    mergeable = key in {"theme", "colorset", "colors", "palette", *PAIRED_VISUALS}
    if rows and entry_matches(rows[-1], key) and isinstance(rows[-1][key], dict):
        try:
            updated = assign_field(rows[-1][key], path, value)
        except ValueError:
            if not (
                key in PAIRED_VISUALS
                or key == "theme" and len(path) > 1
                and path[1] in {"colors", *PAIRED_VISUALS}
            ):
                raise
        else:
            return edit_tail_section(body, key, lambda _: updated)
    previous = {} if mergeable else document_entry(body, key, {})
    return [*rows, {key: assign_field(previous, path, value)}]


def edit_state_field(body, state, field, value):
    key = f"state({state})"
    if not field:
        return edit_tail_section(body, key, lambda _: value)
    rows = ordered_rows(body)
    if rows and entry_matches(rows[-1], key):
        current = rows[-1][key]
        if not isinstance(current, (dict, list)) or state_sequence(current):
            return [*rows, {key: edit_named_field({}, field, value)}]
    return edit_tail_section(body, key, lambda options: edit_named_field(options, field, value))


def edit_scoped_body(document, directory_glob, app_glob, edit):
    directory_key = f"dir({directory_glob})"
    document = canonical_edit_scopes(document, directory_glob)
    if app_glob is None:
        return edit_tail_section(document, directory_key, edit)
    return edit_tail_section(document, directory_key, lambda body:
                             edit_tail_section(body, f"app({app_glob})", edit))


def set_scoped_variable(directory, directory_glob, app_glob, state_glob,
                        field, value, *, state_explicit=False):
    # @implements s-q5cc6n
    # @implements s-5c0044
    # @implements s-5c0046
    # @implements s-5c0054
    # @implements s-r6mg2t
    # @implements s-5c0059
    # @implements s-jx3z6n
    # @implements s-5c0047
    # @tested-by #ut-v6k9qb
    # @tested-by #ut-k9x4hn
    # #im-52fe841b
    if Path(directory_glob).is_absolute() or not directory_glob or app_glob == "" or not state_glob:
        raise ValueError("provide a relative directory pattern and non-empty selectors")
    if field:
        selectors, _ = split_field_path(field)
        if selectors:
            raise ValueError("the variable name follows its selectors")
    key, _, child = field.partition(".")
    if key == "allow-in-git":
        if child or app_glob is not None or directory_glob != "*" or state_glob != "*" or not isinstance(value, bool):
            raise ValueError("allow-in-git takes a boolean for the whole configuration")
        set_allow_in_git(directory, value)
        return
    if (key in THEME_FIELDS or
            key == "timeouts" and state_glob == "*" and not state_explicit):
        if state_glob != "*":
            raise ValueError("theme settings belong to a directory or application scope")
        update_config(directory, lambda document: edit_scoped_body(
            document, directory_glob, app_glob, lambda body: edit_named_field(body, field, value)
        ))
        return
    if key == "state-file":
        if child or state_glob != "*":
            raise ValueError("state-file requires state(*)")
        validate_state_file(directory, value)
    update_config(directory, lambda document: edit_scoped_body(
        document, directory_glob, app_glob or "*",
        lambda body: edit_state_field(body, state_glob, field, value),
    ))


def without_field(key, value, path):
    if not path:
        return REMOVED_FIELD

    original = value
    child, *remaining = path
    if key == "colors":
        value = color_pair(value)
    elif (isinstance(value, str) and VARIANT.fullmatch(value)
          and key in PAIRED_VISUALS and child == "colors" and not remaining):
        return REMOVED_FIELD
    elif value is None and key in PAIRED_VISUALS:
        value = {"colors": None}
        if key == "cursor":
            value["shape"] = None

    if not isinstance(value, dict) or child not in value:
        return original
    updated = without_field(child, value[child], remaining)
    if updated is REMOVED_FIELD:
        result = {name: item for name, item in value.items() if name != child}
        return result or REMOVED_FIELD
    if updated == value[child]:
        return original
    return {**value, child: updated}


def clear_matching_rules(body, selectors, implied, path):
    if not isinstance(body, (list, dict)) or state_sequence(body):
        return body

    rows = []
    exact_scope = all(implied.get(kind) == pattern
                      for kind, pattern in selectors.items())
    for row in ordered_rows(body):
        if not isinstance(row, dict) or len(row) != 1:
            rows.append(row)
            continue
        key, value = next(iter(row.items()))
        updated = value
        if isinstance(key, str) and (scope := scope_selector(key)):
            kind, pattern = scope
            if selectors.get(kind) == pattern:
                nested = {name: item for name, item in selectors.items()
                          if name != kind}
                updated = clear_matching_rules(value, nested, implied, path)
                if not updated and updated != value:
                    continue
        elif exact_scope and key == path[0]:
            updated = without_field(key, value, path[1:])
        if updated is not REMOVED_FIELD:
            rows.append({key: updated})
    if isinstance(body, dict):
        return {key: value for row in rows for key, value in row.items()}
    return rows


def clear_scoped_variable(directory, directory_glob, app_glob, state_glob,
                          field, *, state_explicit=False):
    # @implements s-5c0048
    # @implements s-x4f8w2
    # @implements s-k7d2m5
    # @implements s-h8p4r6
    # @implements s-5c0053
    # @implements s-w9t2c4
    # @implements s-5c0049
    # @tested-by #ut-f6p8v3
    # @tested-by #ut-j5r8hv
    # #im-f2d4a8c1
    if (not directory_glob or Path(directory_glob).is_absolute()
            or app_glob == "" or not state_glob):
        raise ValueError("provide a relative directory pattern and non-empty selectors")
    if split_field_path(field)[0]:
        raise ValueError("the variable name follows its selectors")
    path = field.split(".")
    key = path[0]
    selectors = {"directory": directory_glob}
    implied = {"directory": "*"}
    if key == "allow-in-git":
        if len(path) != 1 or (directory_glob, app_glob, state_glob) != ("*", None, "*"):
            raise ValueError("allow-in-git belongs to the whole configuration")
        selectors = {}
    elif (key in THEME_FIELDS or
          key == "timeouts" and state_glob == "*" and not state_explicit):
        if state_glob != "*":
            raise ValueError("theme settings belong to a directory or application scope")
        if app_glob is not None:
            selectors["app"] = app_glob
    else:
        if key == "state-file" and (len(path) != 1 or state_glob != "*"):
            raise ValueError("state-file requires state(*)")
        selectors.update(app=app_glob or "*", state=state_glob)
        implied["app"] = "*"
        if key != "timeouts":
            implied["state"] = "*"

    update_config(directory, lambda document: clear_matching_rules(
        document, selectors, implied, path,
    ), skip_if_unchanged=True)


def set_variable(directory, directory_glob, app_glob, field, value):
    selectors, field = split_field_path(field)
    if selectors.keys() - {"state"}:
        raise ValueError("directory and app are already supplied")
    set_scoped_variable(directory, directory_glob, app_glob,
                        selectors.get("state", "*"), field, value,
                        state_explicit="state" in selectors)


def validate_theme_target(directory_glob, app_glob, name):
    theme_name(name)
    if (Path(directory_glob).is_absolute() or not directory_glob
            or app_glob == ""):
        raise ValueError(
            "provide a relative directory pattern and a non-empty app pattern"
        )


def add_theme(directory, directory_glob, app_glob, name):
    # @implements s-a6u3kv
    # @implements s-w9e5qn
    # @implements s-v8k4jx
    # @implements s-m9z2pt
    # @implements s-r8x6wd
    # @implements s-j5k7yn
    # @implements s-r6j4qn
    # @tested-by #ut-j6w3zx
    # @tested-by #ut-x4m2df
    # #im-3e9bc7a4
    validate_theme_target(directory_glob, app_glob, name)

    def append_reference(body):
        return [*ordered_rows(body), {"include": theme_include(name)}]

    def edit(document):
        directory_key = f"dir({directory_glob})"
        if app_glob is None:
            return edit_tail_section(document, directory_key, append_reference)
        return edit_tail_section(
            document, directory_key, lambda body: edit_tail_section(
                body, f"app({app_glob})", append_reference,
            ),
        )

    with record_theme_use(name):
        update_config(directory, edit)
    return name


def set_theme(directory, directory_glob, app_glob, name, *, resolve_random=True):
    # @implements s-c4s7m2
    # @implements s-tc0091
    # @implements s-tc0092
    # @implements s-tc0093
    # @implements s-tc0094
    # @implements s-tc0095
    # @implements s-r6j4qn
    # @implements s-b8m3vx
    # @tested-by #ut-g7r4hx
    # #im-b729c0f6
    if resolve_random and name == "random":
        candidates = installed_themes()
        if not candidates:
            raise ValueError("no themes are installed")
        name = choice(candidates)
    validate_theme_target(directory_glob, app_glob, name)

    def edit(document):
        key = f"dir({directory_glob})"
        reference = {"include": theme_include(name)}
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
        updated = edit_document_sections(body, "include", lambda value: (
            value if app_theme_reference(value) is not None else None
        ))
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


def update_config(directory, edit, *, skip_if_unchanged=False):
    # @implements s-tc0034
    # @implements s-tc0096
    # @implements s-tc0097
    # @implements s-bh4p2m
    # @tested-by #ut-z4h9mv
    # #im-5d5ae820
    config_path = directory / ".tuicolors"
    if skip_if_unchanged and not config_path.exists():
        return

    def edit_and_validate(document):
        previous = normalize(config_body(config_path, document))
        updated = edit(previous)
        if skip_if_unchanged and updated == previous:
            return document
        updated = normalize(updated)
        config = Config(directory, local_document=updated)
        config.state_paths()
        home_allow = config.home_allow_in_git
        ignore_project_config(config_path, allow_in_git=document_entry(updated, "allow-in-git", home_allow),
                              home_allow_in_git=home_allow)
        return {"version": VERSION, "rules": updated}

    update_versioned(config_path, CONFIG_MIGRATIONS, edit_and_validate,
                     default=CONFIG_DEFAULT, versioned=has_config_version,
                     compatible=migrate_home_config if is_home_config(config_path) else None)


def ordered_rows(rows):
    if isinstance(rows, dict):
        return [{key: value} for key, value in rows.items()]
    if isinstance(rows, list):
        return rows.copy()
    raise ValueError("expected a YAML mapping or sequence of rules")


def compact_scope_rows(rows):
    if all(isinstance(row, dict) and len(row) == 1 for row in rows):
        mapping = {key: value for row in rows for key, value in row.items()}
        if len(mapping) == len(rows):
            return mapping
    return rows


def append_scope_row(rows, key, value):
    selector = scope_selector(key) if isinstance(key, str) else None
    if (selector is not None and selector[0] in {"directory", "app"}
            and rows and entry_matches(rows[-1], key)
            and isinstance(rows[-1][key], (dict, list))
            and isinstance(value, (dict, list))):
        children = ordered_rows(rows[-1][key])
        for row in ordered_rows(value):
            if isinstance(row, dict) and len(row) == 1:
                append_scope_row(children, *next(iter(row.items())))
            else:
                children.append(row)
        rows[-1] = {key: compact_scope_rows(children)}
    else:
        rows.append({key: value})


def canonical_state_body(body):
    rows = []
    for row in ordered_rows(body):
        if not isinstance(row, dict) or len(row) != 1:
            rows.append(row)
            continue
        key, value = next(iter(row.items()))
        if (not isinstance(key, str) or scope_selector(key)
                or key in DIRECTORY_APP_FIELDS or key in VISUAL_FIELDS):
            rows.append(row)
        elif (rows and entry_matches(rows[-1], "state(*)")
                and isinstance(rows[-1]["state(*)"], dict)
                and key not in rows[-1]["state(*)"]):
            rows[-1] = {"state(*)": {**rows[-1]["state(*)"], key: value}}
        else:
            rows.append({"state(*)": row})
    return compact_scope_rows(rows) if isinstance(body, dict) else rows


def canonical_directory_body(body):
    rows = []
    for row in ordered_rows(body):
        if not isinstance(row, dict) or len(row) != 1:
            rows.append(row)
            continue
        key, value = next(iter(row.items()))
        scope = scope_selector(key) if isinstance(key, str) else None
        if scope is not None and scope[0] == "app":
            append_scope_row(rows, key, canonical_state_body(value))
        elif (not isinstance(key, str) or key in DIRECTORY_APP_FIELDS
              or scope is not None and scope[0] != "state"):
            rows.append(row)
        else:
            append_scope_row(rows, "app(*)", canonical_state_body(row))
    return compact_scope_rows(rows) if isinstance(body, dict) else rows


def compatible_app_body(body):
    rows = []
    for row in ordered_rows(body):
        if not isinstance(row, dict) or len(row) != 1:
            return None
        key, value = next(iter(row.items()))
        selector = scope_selector(key) if isinstance(key, str) else None
        if selector is None or selector[0] == "state":
            rows.append(row)
            continue
        if selector[0] != "directory" or selector[1].removeprefix("./") != "*":
            return None
        for child in ordered_rows(value):
            if not isinstance(child, dict) or len(child) != 1:
                return None
            name, child_value = next(iter(child.items()))
            if not isinstance(name, str):
                return None
            nested = scope_selector(name)
            if (nested is not None and nested[0] != "state"
                    or name == "include" or name == "theme" and isinstance(child_value, str)):
                return None
            rows.append(child)
    return compact_scope_rows(rows) if isinstance(body, dict) else rows


def canonical_edit_scopes(document, directory_glob):
    # @implements s-a6x8m3
    # @tested-by #ut-z5gn3r
    # #im-4d1cfa38
    directory_key = f"dir({directory_glob})"
    rows = []
    for row in ordered_rows(document):
        if not isinstance(row, dict) or len(row) != 1:
            rows.append(row)
            continue
        key, value = next(iter(row.items()))
        if key == directory_key:
            append_scope_row(rows, key, canonical_directory_body(value))
        elif (directory_glob == "*" and isinstance(key, str)
              and key not in DIRECTORY_APP_FIELDS | {"allow-in-git"}):
            scope = scope_selector(key)
            if scope is not None and scope[0] == "directory":
                rows.append(row)
                continue
            if scope is not None and scope[0] == "app":
                value = compatible_app_body(value)
                if value is None:
                    rows.append(row)
                    continue
                row = {key: value}
            append_scope_row(rows, directory_key, canonical_directory_body(row))
        else:
            rows.append(row)
    return compact_scope_rows(rows) if isinstance(document, dict) else rows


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
