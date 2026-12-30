"""Describe the settings that tuicolors applies in a directory."""

from fnmatch import fnmatchcase
from itertools import groupby
import os
from pathlib import Path

import yaml

from tuicolors_colors import COLOR_CHANNELS, TITLE, resolve, status_color_key
from tuicolors_config import (
    Config, normalize_rules, scope_selector, split_field_path, status_sequence,
)
from tuicolors_files import read_yaml
from tuicolors_state import read_states, selected_state
from tuicolors_themes import Rule, ThemeResolver, installed_themes, rules, theme_name


COLOR_PAIRS = ("cursor", "selection")
VISUAL_FIELDS = {"wallpaper", "shader", "title", *COLOR_PAIRS}


def dump(value):
    return yaml.safe_dump(value, sort_keys=False, allow_unicode=True)


def theme_rules(resolver, name):
    name = theme_name(name)
    source = resolver.directory / f"{name}.yml"
    path, settings, node, chain = resolver.load(Rule("include", name, source, None, (), None))
    normalized = normalize_rules(settings)
    if normalized != settings:
        settings, node = normalized, None
    return list(rules(settings, path, node, chain)), isinstance(settings, dict)


def theme_description(entries):
    # @implements s-tc0104
    # @implements s-tc0108
    # @tested-by #ut-r2cz9f
    # #im-1f07ab38
    properties = {rule.key: rule.value for rule in entries}
    variants = properties.get("theme")
    description = variants.get("description") if isinstance(variants, dict) else None
    return description or properties.get("description") or "No description provided."


def describe_themes():
    # @implements s-tc0103
    # @tested-by #ut-w7kh2d
    # #im-f97ad462
    resolver = ThemeResolver()
    descriptions = {}
    for name in sorted({"default", *installed_themes()}):
        entries, _ = theme_rules(resolver, name)
        descriptions[name] = theme_description(entries)
    return dump(descriptions)


def describe_theme(name):
    # @implements s-tc0107
    # @tested-by #ut-z6mk3d
    # #im-042bb378
    entries, mapping = theme_rules(ThemeResolver(), name)
    rows = []
    for rule in entries:
        if rule.key == "description":
            continue
        value = rule.value
        if rule.key == "theme" and isinstance(value, dict):
            value = {key: item for key, item in value.items() if key != "description"}
        rows.append({rule.key: value})
    details = {key: value for row in rows for key, value in row.items()} if mapping else rows
    return f"{theme_description(entries)}\n\n{dump(details)}"


def compact(rows):
    mapping = {key: value for row in rows for key, value in row.items()}
    return mapping if len(mapping) == len(rows) else rows


def merge_properties(previous, current, nested=("colors", *COLOR_PAIRS)):
    result = {**previous, **current}
    for key in nested:
        if key not in previous or key not in current:
            continue
        if not isinstance(previous[key], dict) or not isinstance(current[key], dict):
            return None
        pair = merge_properties(previous[key], current[key], ("colors",) if key in COLOR_PAIRS else ())
        if pair is None:
            return None
        result[key] = pair
    return result


def combined_body(entries):
    body = []
    palette_index = None
    for _, _, rule in entries:
        key, value = rule.key, rule.value
        if key.startswith("status("):
            value = normalize_rules(value)
        if key == "theme":
            if palette_index is not None:
                previous = body[palette_index]["theme"]
                variants = {**previous, **value}
                for name in previous.keys() & value.keys():
                    if name != "description":
                        merged = merge_properties(previous[name], value[name])
                        if merged is None:
                            break
                        variants[name] = merged
                else:
                    body[palette_index] = {"theme": variants}
                    continue
            palette_index = len(body)
        elif key == "colorset" or key.startswith("theme.") or key.endswith((".bg", ".font")):
            palette_index = None

        if body and key in body[-1] and key not in {"theme", "colorset"}:
            previous = body[-1][key]
            if key.startswith("status("):
                if isinstance(previous, dict) and isinstance(value, dict):
                    merged = merge_properties(previous, value)
                    if merged is not None:
                        body[-1] = {key: merged}
                        continue
            elif key in ("colors", *COLOR_PAIRS):
                merged = merge_properties({key: previous}, {key: value})
                if merged is not None:
                    body[-1] = merged
                    continue
            else:
                body[-1] = {key: value}
                continue
        body.append({key: value})
    return body


def describe_stack(config):
    # @implements s-tc0110
    # @tested-by #ut-k9q8mc
    # #im-942af107
    settings = []
    def app_scopes(entry):
        return tuple(dict.fromkeys(pattern for pattern in entry[0] if pattern != "*"))

    for patterns, entries in groupby(config.rules, key=app_scopes):
        body = combined_body(entries)
        if not patterns:
            settings.extend(body)
            continue
        scope = {f"app({patterns[-1]})": compact(body)}
        for pattern in reversed(patterns[:-1]):
            scope = {f"app({pattern})": {"dir(*)": scope}}
        settings.append(scope)
    return compact(settings)


def is_pattern(name):
    return any(token in name for token in "*?[")


def app_names(config, active_app):
    names = {active_app}
    for patterns, _, _ in config.rules:
        names.update(name for name in patterns if not is_pattern(name))
    for path in config.state_paths():
        names.update(read_states(read_yaml(path)))
    return sorted(names)


def current_status(config, app, sessions):
    session = os.environ.get("CODEX_SESSION_ID") if app == "codex" else str(os.getppid())
    if session in sessions:
        return sessions[session]
    selected, state = selected_state(config, foreground=app)
    return state if selected == app else "completed"


def status_names(config, app, settings, sessions):
    names = dict.fromkeys(sessions.values())
    for _, rule in config.matching_rules(app):
        selector = scope_selector(rule.key)
        if selector is not None and selector[0] == "status":
            names.setdefault(selector[1])
    for entries in settings.colors.values():
        for pattern, _, _ in entries:
            names.setdefault(pattern)
    return names


def render_frames(config, frames):
    items = []
    for expression, duration in frames or ():
        # A title-dependent expression stays inspectable without a TTY query.
        color = expression
        if expression is not None and not TITLE.search(expression):
            color = resolve(expression, config.directory.name)
        items.append(color)
        if duration is not None:
            milliseconds = duration * 1000
            items.append(int(milliseconds) if milliseconds.is_integer() else milliseconds)
    return items[0] if len(items) == 1 else items or None


def colors_for(config, app, status, channels, *, pattern):
    # @implements s-tc0114
    # @tested-by #ut-z8pm3r
    # #im-ac9917bf
    colors = {}
    for channel in channels:
        if pattern:
            frames = None
            for name, value, origin in reversed(app.colors[channel]):
                if name == status:
                    frames = app.expand_color(status_color_key(name, channel), value, origin, ())
                    break
        else:
            frames = app.color(status, channel=channel) or app.color("completed", channel=channel)
        colors[channel] = render_frames(config, frames)
    return colors


def fields_for(config, app, status, *, pattern, field):
    # @implements s-g8v5dm
    # @implements s-r3v5g8
    # @tested-by #ut-gh3n5k
    # #im-c7fa35b2
    settings = {"state-file": str(app.path)}
    resolved_fields = {"colors", "state-file", *VISUAL_FIELDS}
    for key, rule in app.values.items():
        if key.startswith("theme."):
            branch = settings
            *parents, leaf = key.split(".")
            for parent in parents:
                branch = branch.setdefault(parent, {})
            branch[leaf] = rule.value
        elif key != "state-file":
            settings[key] = rule.value
    palette_name = None
    for _, rule in config.matching_rules(app.app):
        if rule.key in {"theme", "colorset"} and rule.chain:
            palette_name = Path(rule.chain[0].name).stem
        selector = scope_selector(rule.key)
        if selector is None or selector[0] != "status":
            continue
        match = selector[1] == status if pattern else fnmatchcase(status, selector[1])
        if not match:
            continue
        if isinstance(rule.value, str):
            variant = settings.get("theme", {}).get(rule.value.removeprefix("$theme."), {})
            settings.update({key: value for key, value in variant.items()
                             if key not in resolved_fields})
        elif not status_sequence(rule.value):
            for entry in rules(rule.value, rule.source, rule.value_node, rule.chain):
                if entry.key not in resolved_fields:
                    settings[entry.key] = entry.value
    if palette_name and "theme" in settings:
        settings["theme"] = {"name": palette_name, **settings["theme"]}

    if not field or field.partition(".")[0] in VISUAL_FIELDS:
        for key, value in app.visuals(status, exact_pattern=pattern).items():
            group, _, member = key.partition(".")
            if group in COLOR_PAIRS:
                pair = settings.setdefault(group, {})
                if member.startswith("colors."):
                    channel = member.removeprefix("colors.")
                    pair.setdefault("colors", {})[channel] = render_frames(config, value)
                else:
                    pair[member] = value
            else:
                settings[key] = value.source if key == "title" and value is not None else value
    if not field or field == "colors":
        settings["colors"] = colors_for(config, app, status, COLOR_CHANNELS, pattern=pattern)
    elif field.startswith("colors."):
        channel = field.partition(".")[2]
        if channel in COLOR_CHANNELS:
            settings["colors"] = colors_for(config, app, status, (channel,), pattern=pattern)
    return settings


def field_value(settings, path):
    if not path:
        return settings
    if not isinstance(settings, dict):
        raise KeyError(path)
    if path in settings:
        return settings[path]
    first, dot, rest = path.partition(".")
    if dot and first in settings:
        return field_value(settings[first], rest)
    raise KeyError(path)


def describe_field(config, app, selector, field):
    settings = config.for_app(app)
    sessions = read_states(read_yaml(settings.path)).get(app, {})
    if selector is not None and is_pattern(selector):
        values = {}
        for status in status_names(config, app, settings, sessions):
            if fnmatchcase(status, selector):
                contextual = fields_for(config, settings, status, pattern=is_pattern(status), field=field)
                try:
                    values[status] = field_value(contextual, field)
                except KeyError:
                    continue
        return values
    status = selector or current_status(config, app, sessions)
    try:
        return field_value(fields_for(config, settings, status, pattern=False, field=field), field)
    except KeyError as exc:
        raise ValueError(f"unknown field {field!r}") from exc


def describe(directory, fields, active_app):
    # @implements s-tc0105
    # @implements s-tc0106
    # @implements s-tc0109
    # @implements s-q9p3dw
    # @implements s-tc0112
    # @implements s-tc0113
    # @implements s-tc0115
    # @tested-by #ut-v8rg2n
    # #im-ebafa249
    if not fields:
        return dump(describe_stack(Config(directory)))
    if len(fields) == 1 and fields[0] == "themes":
        return describe_themes()
    if fields[0] == "theme" and len(fields) > 1:
        if len(fields) != 2:
            raise ValueError("provide one theme name")
        return describe_theme(fields[1])

    configs = {}
    values = {}
    for path in fields:
        selectors, field = split_field_path(path, allow_absolute_directory=True)
        target = (directory / Path(selectors.get("dir", ".")).expanduser()).resolve()
        if target not in configs:
            if not target.is_dir():
                raise ValueError(f"directory does not exist: {target}")
            configs[target] = Config(target)
        config = configs[target]
        app = selectors.get("app", active_app)
        status = selectors.get("status")
        if is_pattern(app):
            value = {name: describe_field(config, name, status, field) for name in app_names(config, active_app)
                     if fnmatchcase(name, app)}
        else:
            value = describe_field(config, app, status, field)
        values[path] = value
    return dump(values[fields[0]] if len(fields) == 1 else values)
