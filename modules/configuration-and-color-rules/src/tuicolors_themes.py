"""Install themes and expand ordered YAML rules with source locations."""

from contextlib import ExitStack
from dataclasses import dataclass, replace
from functools import cache
from itertools import count
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import yaml

from tuicolors_bootstrap import ROOT
from tuicolors_colors import structured_color_rule
from tuicolors_files import (
    file_lock, file_stamp, parse_yaml, read_yaml, write_bytes, write_text,
)

NAME = re.compile(r"[a-z][a-z0-9_-]*")
PACKAGED_DEFAULT = ROOT / "modules/default-theme-pack/default.yml"
COOLORS_ALIASES = ".coolors-renames.yml"
COOLORS_LEGACY_PREFIX = "coolors_"
COOLORS_NAMES = Path(__file__).with_name("tuicolors_coolors_renames.yml")


def theme_name(value):
    if not isinstance(value, str) or not NAME.fullmatch(value):
        raise ValueError(f"invalid theme name {value!r}; use a lowercase identifier such as sea_foam")
    return value


def theme_directory():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "tuicolors" / "themes"


@cache
def historical_coolors_names():
    return frozenset(read_yaml(COOLORS_NAMES, allow_sequence=True))


def unprefixed_coolors_name(name):
    if isinstance(name, str) and name.startswith(COOLORS_LEGACY_PREFIX):
        candidate = name.removeprefix(COOLORS_LEGACY_PREFIX)
        if candidate in historical_coolors_names():
            return candidate
    return None


def migrated_coolors_target(directory, original, canonical):
    aliases = read_yaml(directory / COOLORS_ALIASES)
    name = theme_name(aliases.get(original, canonical))
    return directory / f"{name}.yml"


def registry_theme_name(name):
    if canonical := unprefixed_coolors_name(name):
        directory = theme_directory()
        if not (directory / f"{name}.yml").exists():
            target = migrated_coolors_target(directory, name, canonical)
            if target.is_file():
                return target.stem
    return name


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
    return content, normalized


def wallpaper_references(document):
    pending = [document]
    seen = set()
    while pending:
        body = pending.pop()
        if id(body) in seen:
            continue
        seen.add(id(body))
        if isinstance(body, list):
            pending.extend(body)
        elif isinstance(body, dict):
            for key, value in body.items():
                if key == "theme" and isinstance(value, dict):
                    for variant in value.values():
                        if isinstance(variant, dict):
                            yield variant.get("wallpaper")
                elif isinstance(key, str) and key.startswith("status("):
                    entries = value if isinstance(value, list) else [value]
                    for entry in entries:
                        if isinstance(entry, dict):
                            yield entry.get("wallpaper")
                elif isinstance(key, str) and key.startswith((
                    "app(", "app-", "dir(", "directory(", "directory-",
                )):
                    pending.append(value)


def wallpaper_updates(destination, source, name, document):
    updates = {}
    namespace = Path("wallpapers") / name
    source_root = source.parent.resolve() / namespace
    destination_root = destination.resolve()
    for value in wallpaper_references(document):
        if not isinstance(value, str):
            continue
        relative = Path(value)
        if not relative.is_relative_to(namespace):
            continue
        asset = source.parent / relative
        target = destination / relative
        if (".." in relative.parts or not asset.resolve().is_relative_to(source_root)
                or target.parent.resolve() != destination_root / relative.parent):
            raise ValueError(f"{source}: wallpaper escapes its theme assets: {value}")
        try:
            updates[target] = asset.read_bytes()
        except OSError as exc:
            raise ValueError(f"{source}: cannot read wallpaper {value!r}: {exc}") from exc
    return updates


def check_theme_install(target, replace):
    if target.exists() and not replace:
        raise ValueError(f"theme {target.stem!r} is already installed; use --replace")


def install_theme(source, *, replace, normalize, skip_existing=False,
                  refresh=None):
    # @implements s-tc0085
    # @implements s-tc0086
    # @implements s-tc0087
    # @implements s-nm4r8p
    # @tested-by #ut-m7p2fd
    # #im-72ca6d9b
    if replace and skip_existing:
        raise ValueError("cannot replace and skip existing themes together")
    if source.is_dir():
        return install_theme_pack(
            source, replace=replace, normalize=normalize,
            skip_existing=skip_existing, refresh=refresh,
        )
    name = theme_name(source.stem)
    return install_theme_files(
        {name: source}, replace=replace, normalize=normalize,
        skip_existing=skip_existing, refresh=refresh,
    )


def installed_themes():
    # @implements s-tc0088
    # @tested-by #ut-v8f3nc
    # #im-79c3d51a
    return sorted(path.stem for path in theme_directory().glob("*.yml")
                  if NAME.fullmatch(path.stem) and path.is_file())


def uninstall_theme(name):
    # @implements s-tc0089
    # @tested-by #ut-d9n2fh
    # #im-84dbf139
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
        # @implements s-tc0068
        # @implements s-tc0069
        # @implements s-tc0071
        # @implements s-tc0074
        # @implements s-tc0075
        # @implements s-nh2f6k
        # @implements s-nr8g4w
        # @implements s-ni7c3q
        # @tested-by #ut-e8j7px
        # #im-cb2ef7d3
        for rule in rules(value, source, node, chain):
            if rule.key != "include" and not (rule.key == "theme" and isinstance(rule.value, str)):
                yield rule
                continue
            path, entries, entries_node, include_chain = self.load(rule)
            yield from self.expand(entries, path, entries_node, include_chain)
            if NAME.fullmatch(rule.value):
                yield replace(rule, key="theme", value={"name": rule.value},
                              value_node=None)

    def load(self, rule):
        # @implements s-tc0099
        # @implements s-tc0100
        # @tested-by #ut-y2k8qw
        # #im-65b713ac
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
        # @implements s-tc0070
        # @implements s-x7dp2x
        # @tested-by #ut-e2d6jq
        # @tested-by #ut-w7p4z3
        # #im-a7214e9f
        name = rule.value
        if NAME.fullmatch(name):
            path = self.directory / f"{name}.yml"
            missing = f"theme {name!r} is not installed"
            if self.watch(path):
                return path, missing
            if canonical := unprefixed_coolors_name(name):
                self.watch(self.directory / COOLORS_ALIASES)
                target = migrated_coolors_target(self.directory, name, canonical)
                if self.watch(target):
                    return target, missing
            if name != "default":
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


def install_theme_pack(source, *, replace, normalize, skip_existing,
                       refresh=None):
    # @implements s-h5xy9z
    # @implements s-f8nd6q
    # @implements s-c9qy2h
    # @implements s-d3vp9w
    # @tested-by #ut-z4a6r1
    # @tested-by #ut-a2w6k8
    # @tested-by #ut-d8k7pv
    # @tested-by #ut-sc8pn4
    # #im-27ce450f
    return install_theme_files(
        theme_pack_files(source), replace=replace, normalize=normalize,
        skip_existing=skip_existing, refresh=refresh,
    )


def install_theme_files(files, *, replace, normalize, skip_existing,
                        refresh=None):
    # @implements s-wa6p2x
    # @tested-by #ut-az7s3k
    # #im-a7e3ac92
    destination = theme_directory()
    themes = {
        name: theme_content(path, name, normalize)
        for name, path in sorted(files.items())
    }
    assets = {}
    updates = {}
    with ExitStack() as locks:
        for name in themes:
            locks.enter_context(file_lock(destination / f"{name}.yml"))
        for name, (text, document) in themes.items():
            target = destination / f"{name}.yml"
            if skip_existing and (target.exists() or target.is_symlink()):
                if refresh is None or not refresh(target, document):
                    continue
            else:
                check_theme_install(target, replace)
            if target.exists() and not target.is_file():
                raise ValueError(f"{target}: cannot replace a non-file with a theme")
            assets.update(wallpaper_updates(destination, files[name], name, document))
            updates[target] = text
        if updates:
            write_theme_pack(destination, {**assets, **updates})
    return tuple(target.stem for target in updates)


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
        for index, target in enumerate(updates):
            original = Path(backup) / str(index)
            if target.is_symlink():
                original.symlink_to(target.readlink())
            elif target.exists():
                os.link(target, original)
            else:
                continue
            originals[target] = original
        with ExitStack() as rollback:
            for target, content in updates.items():
                if isinstance(content, bytes):
                    write_bytes(target, content)
                else:
                    write_text(target, content)
                if target in originals:
                    rollback.callback(originals[target].replace, target)
                else:
                    rollback.callback(target.unlink, missing_ok=True)
            rollback.pop_all()


def migrate_coolors_themes():
    # @implements s-w6mv4z
    # @implements s-b5nj3p
    # @implements s-v4kq8d
    # @implements s-g3tp6n
    # @tested-by #ut-x3j9q7
    # @tested-by #ut-c2f6h8
    # @tested-by #ut-k8j5q2
    # @tested-by #ut-v2q5x8
    # @tested-by #ut-p5c8k2
    # #im-6f32acbe
    directory = theme_directory()
    alias_path = directory / COOLORS_ALIASES
    sources = [
        (source, canonical)
        for source in sorted(directory.glob(f"{COOLORS_LEGACY_PREFIX}*.yml"))
        if (canonical := unprefixed_coolors_name(source.stem)) and source.is_file()
    ]
    if not sources and not alias_path.is_file():
        return {}
    with file_lock(alias_path):
        aliases = read_yaml(alias_path)
        for source, canonical in sources:
            migrate_coolors_entry(source, canonical, alias_path, aliases)
        return {
            old: new for old, new in aliases.items()
            if unprefixed_coolors_name(old) is not None
            and not (directory / f"{old}.yml").exists()
            and (directory / f"{theme_name(new)}.yml").is_file()
        }


def migrate_coolors_entry(source, canonical, alias_path, aliases):
    for index in count():
        name = canonical
        if index:
            suffix = f"_{index}" if index > 1 else ""
            name = f"{canonical}_legacy{suffix}"
            if name in historical_coolors_names():
                continue
        target = source.with_name(f"{name}.yml")
        with ExitStack() as locks:
            for path in sorted((source, target)):
                locks.enter_context(file_lock(path))
            if not source.is_file():
                return
            present = target.exists() or target.is_symlink()
            if present and not same_theme_definition(source, target):
                continue
            if aliases.get(source.stem) != name:
                aliases[source.stem] = name
                write_text(alias_path, yaml.safe_dump(aliases, sort_keys=True))
            if present and not (target.is_symlink() and target.resolve() == source.resolve()):
                source.unlink()
            else:
                source.replace(target)
            return


def same_theme_definition(first, second):
    try:
        first_text = first.read_text(encoding="utf-8")
        second_text = second.read_text(encoding="utf-8")
        if first_text == second_text:
            return True
        first_value, _ = parse_yaml(first_text)
        second_value, _ = parse_yaml(second_text)
        return yaml.safe_dump(first_value, sort_keys=False) == yaml.safe_dump(
            second_value, sort_keys=False
        )
    except (ValueError, OSError, UnicodeError, yaml.YAMLError):
        return False
