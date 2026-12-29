"""Install themes and expand ordered YAML rules with source locations."""

from contextlib import ExitStack
from dataclasses import dataclass
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import yaml

from tuicolors_colors import structured_color_rule
from tuicolors_files import file_lock, file_stamp, parse_yaml, write_text

NAME = re.compile(r"[a-z][a-z0-9_]*")
PACKAGED_DEFAULT = Path(__file__).resolve().parents[1] / "themes/default.yml"


def theme_name(value):
    if not isinstance(value, str) or not NAME.fullmatch(value):
        raise ValueError(f"invalid theme name {value!r}; use a lowercase identifier such as sea_foam")
    return value


def theme_directory():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "tuicolors" / "themes"


def rule_error(source, node, chain, message):
    line = f":{node.start_mark.line + 1}" if node is not None else ""
    includes = f" (theme chain: {' -> '.join(include.name for include in chain)})" if chain else ""
    return ValueError(f"{source}{line}: {message}{includes}")


@dataclass(frozen=True)
class Include:
    name: str
    path: Path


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


def rule_entries(value, source, node, chain):
    if isinstance(value, dict):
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
        raise rule_error(source, node, chain, "expected a YAML mapping or sequence of rules")


def rules(value, source, node, chain):
    for key, entry, row, child in rule_entries(value, source, node, chain):
        if not isinstance(key, str):
            raise rule_error(source, row, chain, "expected a string rule key")
        canonical, entry = structured_color_rule(key, entry)
        rule = Rule(canonical, entry, source, row, chain, child if canonical == key else None)
        if key == "theme" and not isinstance(entry, dict):
            try:
                theme_name(entry)
            except ValueError as exc:
                raise rule.error(str(exc)) from exc
        if key == "include" and (not isinstance(entry, str) or not entry.strip()):
            raise rule.error("include must name a theme or a file")
        yield rule


def parse_theme(text, path, chain):
    try:
        return parse_yaml(text)
    except (ValueError, yaml.YAMLError) as exc:
        raise rule_error(path, None, chain, str(exc)) from exc


def theme_content(source, name, normalize):
    chain = (Include(name, source),)
    try:
        content = source.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise rule_error(source, None, chain, str(exc)) from exc
    value, node = parse_theme(content, source, chain)
    for _ in rules(value, source, node, chain):
        pass
    normalized = normalize(value)
    if value != normalized:
        content = yaml.safe_dump(normalized, sort_keys=False, allow_unicode=True)
    return content


def check_theme_install(target, replace):
    if target.exists() and not replace:
        raise ValueError(f"theme {target.stem!r} is already installed; use --replace")


def install_theme(source, *, replace, normalize, skip_existing=False):
    if replace and skip_existing:
        raise ValueError("cannot replace and skip existing themes together")
    if source.is_dir():
        install_theme_pack(
            source, replace=replace, normalize=normalize, skip_existing=skip_existing
        )
        return
    name = theme_name(source.stem)
    target = theme_directory() / f"{name}.yml"
    content = theme_content(source, name, normalize)
    with file_lock(target):
        if skip_existing and target.exists():
            return
        check_theme_install(target, replace)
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

    def expand(self, value, source, node=None, chain=()):
        for rule in rules(value, source, node, chain):
            if rule.key != "include" and not (rule.key == "theme" and isinstance(rule.value, str)):
                yield rule
                continue
            path, entries, entries_node, include_chain = self.load(rule)
            yield from self.expand(entries, path, entries_node, include_chain)

    def load(self, rule):
        try:
            path, missing = self.locate(rule)
            selected = Include(rule.value, path.resolve())
        except OSError as exc:
            raise rule.error(str(exc)) from exc
        chain = (*rule.chain, selected)
        if any(include.path == selected.path for include in rule.chain):
            raise rule_error(rule.source, rule.node, chain, "circular theme include")
        if path not in self.documents:
            try:
                content = path.read_text(encoding="utf-8")
            except FileNotFoundError as exc:
                raise rule_error(rule.source, rule.node, chain, missing) from exc
            except (OSError, UnicodeError) as exc:
                raise rule_error(path, None, chain, str(exc)) from exc
            self.documents[path] = parse_theme(content, path, chain)
        value, node = self.documents[path]
        return path, value, node, chain

    def locate(self, rule):
        name = rule.value
        if NAME.fullmatch(name):
            path = self.directory / f"{name}.yml"
            missing = f"theme {name!r} is not installed"
            if self.watch(path) or name != "default":
                return path, missing
            if self.watch(PACKAGED_DEFAULT):
                return PACKAGED_DEFAULT, missing
            default = Path.home() / ".local/share/tuicolors/themes/default.yml"
            self.watch(default)
            return default, missing

        file = Path(name)
        path = rule.source.parent / file
        if not self.watch(path) and name == file.name and file.suffix in {".yml", ".yaml"}:
            installed = self.directory / f"{file.stem}.yml"
            if self.watch(installed):
                return installed, f"missing include file {name!r}"
        return path, f"missing include file {name!r}"

    def watch(self, path):
        if path not in self.stamps:
            self.stamps[path] = file_stamp(path)
        return self.stamps[path][1] is not None


# @implements s-h5xy9z
# @implements s-f8nd6q
# @implements s-c9qy2h
# @tested-by #ut-z4a6r1
# @tested-by #ut-a2w6k8
def install_theme_pack(source, *, replace, normalize, skip_existing):
    destination = theme_directory()
    files = theme_pack_files(source)
    updates = {
        destination / f"{name}.yml": theme_content(path, name, normalize)
        for name, path in sorted(files.items())
    }
    with ExitStack() as locks:
        for target in updates:
            locks.enter_context(file_lock(target))
        if skip_existing:
            updates = {target: value for target, value in updates.items()
                       if not target.exists()}
        for target in updates:
            check_theme_install(target, replace)
            if target.exists() and not target.is_file():
                raise ValueError(f"{target}: cannot replace a non-file with a theme")
        if updates:
            write_theme_pack(destination, updates)


def theme_pack_files(source):
    files = {}
    for path in sorted(source.iterdir()):
        if path.suffix not in (".yml", ".yaml") or not path.is_file():
            continue
        try:
            name = theme_name(path.stem)
        except ValueError as exc:
            raise ValueError(f"{path}: {exc}") from exc
        if name in files:
            raise ValueError(
                f"{source}: duplicate theme {name!r} in {files[name].name} and {path.name}"
            )
        files[name] = path
    if not files:
        raise ValueError(f"{source}: no .yml or .yaml theme files")
    return files


def write_theme_pack(destination, updates):
    with TemporaryDirectory(prefix=".theme-pack-", dir=destination) as backup:
        originals = {}
        for target in updates:
            original = Path(backup) / target.name
            if target.is_symlink():
                original.symlink_to(target.readlink())
            elif target.exists():
                os.link(target, original)
            else:
                continue
            originals[target] = original
        with ExitStack() as rollback:
            for target, content in updates.items():
                write_text(target, content)
                if target in originals:
                    rollback.callback(originals[target].replace, target)
                else:
                    rollback.callback(target.unlink, missing_ok=True)
            rollback.pop_all()
