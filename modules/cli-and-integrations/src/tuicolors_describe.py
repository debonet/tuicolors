"""Describe the settings that tuicolors applies in a directory."""

from fnmatch import fnmatchcase
from itertools import groupby
import math
import os
from pathlib import Path

import yaml

from tuicolors_colors import COLOR_CHANNELS, TITLE, ColorWindow, resolve
from tuicolors_config import (
    Config, normalize_rules, scope_selector, split_field_path, state_sequence,
)
from tuicolors_state import read_state_file, selected_state
from tuicolors_themes import (
    Rule, ThemeResolver, function_reference, installed_themes, rules,
    theme_include, theme_name,
)


COLOR_PAIRS = ("cursor", "selection")
NESTED_SETTINGS = ("colors", "palette", *COLOR_PAIRS)
VISUAL_FIELDS = {"wallpaper", "shader", "title", "palette", *COLOR_PAIRS}


def dump(value):
    return yaml.safe_dump(value, sort_keys=False, allow_unicode=True)


def theme_rules(resolver, name):
    name = theme_name(name)
    source = resolver.directory / name
    path, settings, node, chain = resolver.load(Rule("include", theme_include(name), source, None, (), None))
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


def theme_catalog():
    return sorted({"default", *installed_themes()})


def describe_themes():
    # @implements s-tc0103
    # @tested-by #ut-w7kh2d
    # #im-f97ad462
    resolver = ThemeResolver()
    descriptions = {}
    for name in theme_catalog():
        entries, _ = theme_rules(resolver, name)
        descriptions[name] = theme_description(entries)
    return dump(descriptions)


def setting_text(value):
    pending = [value]
    visited = set()
    while pending:
        item = pending.pop()
        if not isinstance(item, (dict, list)):
            yield "null" if item is None else str(item)
        elif id(item) not in visited:
            visited.add(id(item))
            if isinstance(item, dict):
                pending.extend(item.values())
            pending.extend(item)


def theme_search_text(resolver, entries, ancestors=()):
    # @implements s-r7h2zx
    # @implements s-v2x8mj
    # @tested-by #ut-b6r3mg
    # #im-4c2fc479
    for rule in entries:
        yield rule.key
        yield from setting_text(rule.value)
        try:
            if rule.key == "include" or (
                rule.key == "theme" and isinstance(rule.value, str)
            ):
                source, value, node, chain = resolver.load(rule)
            else:
                selector = scope_selector(rule.key)
                if selector is None or selector[0] == "state":
                    continue
                source, value = rule.source, rule.value
                node, chain = rule.value_node, rule.chain
            if id(value) not in ancestors:
                yield from theme_search_text(
                    resolver, rules(value, source, node, chain),
                    (*ancestors, id(value)),
                )
        except (OSError, ValueError, yaml.YAMLError):
            continue


def find_themes(pattern):
    # @implements s-p4c9mv
    # @implements s-a8n3qw
    # @implements s-m5e8bt
    # @implements s-k6y3dg
    # @implements s-w9u4pc
    # @implements s-f1z8mq
    # @implements s-g6r9vn
    # @tested-by #ut-s3j8mr
    # #im-25accb11
    pattern = pattern.casefold()
    glob = is_pattern(pattern)

    def matches(text):
        text = text.casefold()
        return fnmatchcase(text, pattern) if glob else pattern in text

    resolver = ThemeResolver()
    descriptions = {}
    for name in theme_catalog():
        try:
            entries, _ = theme_rules(resolver, name)
        except (OSError, ValueError, yaml.YAMLError):
            continue
        if matches(name) or any(matches(text) for text in
                                theme_search_text(resolver, entries)):
            descriptions[name] = theme_description(entries)
    return dump(descriptions)


def describe_theme(name):
    # @implements s-tc0107
    # @implements s-g6r9vn
    # @tested-by #ut-z6mk3d
    # #im-042bb378
    entries, mapping = theme_rules(ThemeResolver(), name)
    rows = []
    for rule in entries:
        if rule.key == "description":
            continue
        value = rule.value
        if rule.key == "theme" and isinstance(value, dict):
            value = {key: item for key, item in value.items()
                     if key not in {"name", "description"}}
        rows.append({rule.key: value})
    for row in reversed(rows):
        palette = row.get("theme")
        if isinstance(palette, dict):
            row["theme"] = {"name": name, **palette}
            break
    else:
        rows.append({"theme": {"name": name}})
    details = compact(rows) if mapping else rows
    return f"{theme_description(entries)}\n\n{dump(details)}"


def compact(rows):
    mapping = {key: value for row in rows for key, value in row.items()}
    return mapping if len(mapping) == len(rows) else rows


def merge_properties(previous, current, nested=NESTED_SETTINGS):
    result = {**previous, **current}
    for key in nested:
        if key not in previous or key not in current:
            continue
        if not isinstance(previous[key], dict) or not isinstance(current[key], dict):
            return None
        children = ()
        if key in COLOR_PAIRS:
            children = ("colors",)
        elif key == "palette":
            children = previous[key].keys() & current[key].keys()
        pair = merge_properties(previous[key], current[key], children)
        if pair is None:
            return None
        result[key] = pair
    return result


def combined_body(entries):
    body = []
    palette_index = None
    for _, _, rule in entries:
        key, value = rule.key, rule.value
        if key == "include" and function_reference(value) is not None:
            body.append({key: value})
            palette_index = None
            continue
        if key.startswith("state("):
            value = normalize_rules(value)
        if key == "theme":
            if palette_index is not None:
                previous = body[palette_index]["theme"]
                variants = {**previous, **value}
                shared_variants = (previous.keys() & value.keys()) - {
                    "name", "description",
                }
                for name in shared_variants:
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
            if key.startswith("state("):
                if isinstance(previous, dict) and isinstance(value, dict):
                    merged = merge_properties(previous, value)
                    if merged is not None:
                        body[-1] = {key: merged}
                        continue
            elif key in NESTED_SETTINGS:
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
    # @implements s-u2v7c9
    # @implements s-x8f3jq
    # @implements s-mk9q2f
    # @tested-by #ut-k9q8mc
    # @tested-by #ut-n8q6tf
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
        names.update(read_state_file(path))
    return sorted(names)


def current_state(config, app, sessions):
    session = os.environ.get("CODEX_SESSION_ID") if app == "codex" else str(os.getppid())
    if session in sessions:
        return sessions[session]["state"]
    selected, state = selected_state(config, foreground=app, prune=False)
    return state if selected == app else "completed"


def state_names(config, app, settings, sessions):
    names = dict.fromkeys(record["state"] for record in sessions.values())
    for _, rule in config.matching_rules(app):
        selector = scope_selector(rule.key)
        if selector is not None and selector[0] == "state":
            names.setdefault(selector[1])
    for entries in settings.colors.values():
        for pattern, _, _ in entries:
            names.setdefault(pattern)
    return names


def milliseconds(seconds):
    duration = seconds * 1000.0
    return int(duration) if duration.is_integer() else duration


def render_frames(config, frames, *, nested=False):
    items = []
    for expression, duration in frames or ():
        # A title-dependent expression stays inspectable without a TTY query.
        color = expression
        if isinstance(expression, ColorWindow):
            color = render_frames(config, expression.frames, nested=True)
        elif expression is None and nested:
            color = "default"
        elif expression is not None and not TITLE.search(expression):
            color = resolve(expression, config.directory.name)
        items.append(color)
        if duration is None:
            continue
        if math.isinf(duration):
            items.append("stop")
        else:
            items.append(milliseconds(duration))
    if nested:
        return items
    return items[0] if len(items) == 1 else items or None


def colors_for(config, app, state, channels, *, pattern):
    # @implements s-tc0114
    # @implements s-n7g3qk
    # @implements s-u4w9fc
    # @tested-by #ut-z8pm3r
    # #im-ac9917bf
    colors = {}
    for channel in channels:
        if pattern:
            definition = app.find_color(channel, state, exact_pattern=True)
            frames = app.expand_color(*definition, ()) if definition else None
        else:
            frames = app.color(state, channel=channel) or app.color("completed", channel=channel)
        colors[channel] = render_frames(config, frames)
    return colors


def fields_for(config, app, state, *, pattern, field):
    # @implements s-g8v5dm
    # @implements s-e8n1sx
    # @implements s-q5a4x8
    # @implements s-k7b9x2
    # @implements s-r6t1mv
    # @tested-by #ut-gh3n5k
    # @tested-by #ut-k2s8wd
    # @tested-by #ut-z6m9p2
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
    for _, rule in config.matching_rules(app.app, state=None if pattern else state):
        selector = scope_selector(rule.key)
        if selector is None or selector[0] != "state":
            continue
        match = selector[1] == state if pattern else fnmatchcase(state, selector[1])
        if not match:
            continue
        if isinstance(rule.value, str):
            variant = settings.get("theme", {}).get(rule.value.removeprefix("$theme."), {})
            if isinstance(variant, dict):
                settings.update({key: value for key, value in variant.items()
                                 if key not in resolved_fields})
        elif not state_sequence(rule.value):
            for entry in rules(rule.value, rule.source, rule.value_node, rule.chain):
                if entry.key not in resolved_fields:
                    settings[entry.key] = entry.value
    timeouts = settings.get("timeouts")
    has_idle = isinstance(timeouts, dict) and "idle" in timeouts
    if field == "timeouts.idle" or has_idle:
        idle = [milliseconds(value) for value in app.idle_timeouts_for(state)]
        settings["timeouts"] = {
            **(timeouts if isinstance(timeouts, dict) else {}), "idle": idle,
        }
    if not field or field.partition(".")[0] in VISUAL_FIELDS:
        for key, value in app.visuals(state, exact_pattern=pattern).items():
            group, _, member = key.partition(".")
            if group in COLOR_PAIRS:
                pair = settings.setdefault(group, {})
                if member.startswith("colors."):
                    channel = member.removeprefix("colors.")
                    pair.setdefault("colors", {})[channel] = render_frames(config, value)
                else:
                    pair[member] = value
            elif group == "palette":
                name, _, channel = member.partition(".")
                pair = settings.setdefault(group, {}).setdefault(name, {})
                pair[channel] = render_frames(config, value)
            else:
                settings[key] = value.source if key == "title" and value is not None else value
    if not field or field == "colors":
        settings["colors"] = colors_for(config, app, state, COLOR_CHANNELS, pattern=pattern)
    elif field.startswith("colors."):
        channel = field.partition(".")[2]
        if channel in COLOR_CHANNELS:
            settings["colors"] = colors_for(config, app, state, (channel,), pattern=pattern)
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
    # @implements s-tk8n3q
    # @implements s-hf4m8d
    # @tested-by #ut-e8m2pd
    # @tested-by #ut-m4t7nc
    # #im-57c217e9
    settings = config.for_app(app)
    sessions = read_state_file(settings.path).get(app, {})
    if selector is not None and is_pattern(selector):
        states = [state for state in state_names(config, app, settings, sessions)
                  if fnmatchcase(state, selector)]
        if any(
            rule.key == "include" and function_reference(rule.value) is not None
            for _, rule in config.matching_rules(app)
        ):
            states = [state for state in states if not is_pattern(state)]
            if not states:
                state = current_state(config, app, sessions)
                if fnmatchcase(state, selector):
                    states.append(state)
        values = {}
        for state in states:
            pattern = is_pattern(state)
            scoped = settings if pattern else config.for_app(app, state=state)
            contextual = fields_for(config, scoped, state, pattern=pattern,
                                    field=field)
            try:
                values[state] = field_value(contextual, field)
            except KeyError:
                continue
        return values
    state = selector or current_state(config, app, sessions)
    scoped = config.for_app(app, state=state)
    try:
        contextual = fields_for(config, scoped, state, pattern=False, field=field)
        return field_value(contextual, field)
    except KeyError as exc:
        raise ValueError(f"unknown field {field!r}") from exc


def describe(directory, fields, active_app):
    # @implements s-tc0105
    # @implements s-tc0106
    # @implements s-b5x8n2
    # @implements s-tc0109
    # @implements s-p3x5jn
    # @implements s-qf64r9
    # @implements s-b1v6td
    # @implements s-k8c4mx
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
        state = selectors.get("state")
        if is_pattern(app):
            value = {name: describe_field(config, name, state, field) for name in app_names(config, active_app)
                     if fnmatchcase(name, app)}
        else:
            value = describe_field(config, app, state, field)
        values[path] = value
    return dump(values[fields[0]] if len(fields) == 1 else values)
