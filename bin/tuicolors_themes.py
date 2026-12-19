"""Install theme files and expand ordered YAML rules with source locations."""

from dataclasses import dataclass
import os
from pathlib import Path
import re

import yaml

from tuicolors_files import file_lock, file_stamp, parse_yaml, write_text

NAME = re.compile(r"[a-z][a-z0-9_]*")


def theme_name(value):
    if not isinstance(value, str) or not NAME.fullmatch(value):
        raise ValueError(f"invalid theme name {value!r}; use a lowercase identifier such as sea_foam")
    return value


def theme_directory():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "tuicolors" / "themes"


def rule_error(source, node, chain, message):
    line = f":{node.start_mark.line + 1}" if node is not None else ""
    includes = f" (theme chain: {' -> '.join(chain)})" if chain else ""
    return ValueError(f"{source}{line}: {message}{includes}")


@dataclass
class Rule:
    key: str
    value: object
    source: Path
    node: object
    chain: tuple
    value_node: object

    def error(self, message):
        return rule_error(self.source, self.node, self.chain, message)


def rule_entries(value, source, node, chain, *, allow_mapping):
    if allow_mapping and isinstance(value, dict):
        nodes = {}
        if isinstance(node, yaml.MappingNode):
            nodes = {key.value: (key, child) for key, child in node.value if isinstance(key, yaml.ScalarNode)}
        for key, entry in value.items():
            yield key, entry, *nodes.get(key, (None, None))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            row = node.value[index] if isinstance(node, yaml.SequenceNode) else None
            if isinstance(item, str) and ":" in item:
                key, _, entry = item.partition(":")
                raise rule_error(source, row, chain, f"Write {key}: {entry.strip()}")
            if not isinstance(item, dict) or len(item) != 1:
                raise rule_error(source, row, chain, "expected a one-key rule mapping")
            key, entry = next(iter(item.items()))
            child = row.value[0][1] if isinstance(row, yaml.MappingNode) else None
            yield key, entry, row, child
    else:
        expected = "a YAML mapping or sequence of rules" if allow_mapping else "a YAML sequence of rules"
        raise rule_error(source, node, chain, f"expected {expected}")


def rules(value, source, node, chain, *, allow_mapping=False):
    for key, entry, row, child in rule_entries(value, source, node, chain, allow_mapping=allow_mapping):
        if not isinstance(key, str):
            raise rule_error(source, row, chain, "expected a string rule key")
        rule = Rule(key, entry, source, row, chain, child)
        if key == "theme":
            try:
                theme_name(entry)
            except ValueError as exc:
                raise rule.error(str(exc)) from exc
        yield rule


def parse_theme(text, path, chain):
    try:
        return parse_yaml(text)
    except (ValueError, yaml.YAMLError) as exc:
        raise rule_error(path, None, chain, str(exc)) from exc


def install_theme(source, *, replace):
    name = theme_name(source.stem)
    target = theme_directory() / f"{name}.yml"
    try:
        content = source.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise rule_error(source, None, (name,), str(exc)) from exc
    value, node = parse_theme(content, source, (name,))
    for _ in rules(value, source, node, (name,)):
        pass
    with file_lock(target):
        if target.exists() and not replace:
            raise ValueError(f"theme {name!r} is already installed; use --replace")
        write_text(target, content)


def installed_themes():
    return sorted(path.stem for path in theme_directory().glob("*.yml")
                  if NAME.fullmatch(path.stem) and path.is_file())


def uninstall_theme(name):
    target = theme_directory() / f"{theme_name(name)}.yml"
    with file_lock(target):
        try:
            target.unlink()
        except FileNotFoundError as exc:
            raise ValueError(f"theme {name!r} is not installed") from exc


class ThemeResolver:
    def __init__(self):
        self.directory = theme_directory()
        self.documents = {}
        self.stamps = {}

    def expand(self, value, source, node=None, chain=(), *, allow_mapping=True):
        for rule in rules(value, source, node, chain, allow_mapping=allow_mapping):
            if rule.key != "theme":
                yield rule
                continue
            name = rule.value
            path = self.directory / f"{name}.yml"
            include_chain = (*chain, name)
            if name in chain:
                raise rule_error(source, rule.node, include_chain, "circular theme include")
            if name not in self.documents:
                try:
                    self.stamps[path] = file_stamp(path)
                    content = path.read_text(encoding="utf-8")
                except FileNotFoundError as exc:
                    raise rule_error(source, rule.node, include_chain, f"theme {name!r} is not installed") from exc
                except (OSError, UnicodeError) as exc:
                    raise rule_error(path, None, include_chain, str(exc)) from exc
                self.documents[name] = parse_theme(content, path, include_chain)
            entries, entries_node = self.documents[name]
            yield from self.expand(entries, path, entries_node, include_chain, allow_mapping=False)
