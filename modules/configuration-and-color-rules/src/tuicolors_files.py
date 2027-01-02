"""Read and atomically update tuicolors YAML and integration files."""

import fcntl
import os
import re
import tempfile
from contextlib import contextmanager
from pathlib import Path

import yaml

VERSION = "5.0.2"
DEFAULT_STATE_FILE = ".tuicolors-state"
STATE_IGNORE_RULES = (os.fsencode(DEFAULT_STATE_FILE), os.fsencode(f"{DEFAULT_STATE_FILE}.lock"))
CONFIG_POLICY_MARKER = b"# tuicolors allow-in-git"


class UniqueKeys(yaml.SafeLoader):
    def __init__(self, stream):
        super().__init__(stream)
        self.checked = set()

    def flatten_mapping(self, node):
        if node not in self.checked:
            keys = set()
            for key, _ in node.value:
                if isinstance(key, yaml.ScalarNode):
                    identity = key.tag, key.value
                    if identity in keys:
                        raise ValueError(f"duplicate YAML key {key.value!r} at line {key.start_mark.line + 1}")
                    keys.add(identity)
            self.checked.add(node)
        super().flatten_mapping(node)


def parse_yaml(text):
    loader = UniqueKeys(text)
    try:
        node = loader.get_single_node()
        return (loader.construct_document(node), node) if node is not None else (None, None)
    finally:
        loader.dispose()


def read_yaml(path, *, with_node=False, allow_sequence=False):
    # @implements s-tc0010
    # @tested-by #ut-f4d7xm
    # #im-4d80ea2c
    try:
        data, node = parse_yaml(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        data, node = None, None
    except (ValueError, yaml.YAMLError) as exc:
        raise ValueError(f"{path}: {exc}") from exc
    if data is None:
        data = {}
    if not isinstance(data, dict) and not (allow_sequence and isinstance(data, list)):
        expected = "a YAML mapping or sequence" if allow_sequence else "a YAML mapping"
        raise ValueError(f"{path}: expected {expected}")
    return (data, node) if with_node else data


def file_stamp(path):
    try:
        info = path.stat()
        return path, info.st_ino, info.st_size, info.st_mode, info.st_mtime_ns
    except FileNotFoundError:
        return path, None


def write_text(path, text):
    write_bytes(path, text.encode("utf-8"))


def write_bytes(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("wb", dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            if path.exists():
                temporary.chmod(path.stat().st_mode & 0o777)
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


@contextmanager
def file_lock(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_name(path.name + ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def migrate_yaml_filename(path):
    legacy = path.with_name(path.name + ".yml")
    if not legacy.is_file():
        return
    with file_lock(path):
        if not path.exists() and not path.is_symlink() and legacy.is_file():
            legacy.rename(path)


def update_file(path, read, edit, serialize):
    with file_lock(path):
        current = read(path)
        updated = edit(current)
        if updated != current:
            write_text(path, serialize(updated))


def update_yaml(path, edit, *, allow_sequence=False):
    update_file(path, lambda target: read_yaml(target, allow_sequence=allow_sequence), edit,
                lambda doc: yaml.safe_dump(doc, sort_keys=False, allow_unicode=True))


def version_major(version):
    match = re.fullmatch(r"(\d+)\.\d+\.\d+(?:[-+][\w.+-]+)?", str(version))
    return int(match[1]) if match is not None else None


def migrate_version(path, document, migrations, *, versioned, compatible=None):
    # @implements s-5c0068
    # @tested-by #ut-k9x5jc
    # #im-52f67ace
    current = version_major(VERSION)
    while True:
        has_header = versioned(document)
        version = document.get("version") if has_header else None
        major = version_major(version) if has_header else 0
        if major == current:
            return compatible(path, document) if compatible is not None else document
        if major not in migrations or major >= current:
            name = version if has_header else "unversioned"
            raise ValueError(f"{path}: unsupported version {name!r}")
        updated = migrations[major](document)
        next_major = version_major(updated.get("version"))
        if next_major is None or not major < next_major <= current:
            raise ValueError(f"{path}: migration did not advance version {version!r}")
        document = updated


def has_version(document):
    return isinstance(document, dict) and "version" in document


def versioned_yaml(path, default):
    document, node = read_yaml(path, with_node=True, allow_sequence=True)
    return (default, None) if node is None and not path.exists() else (document, node)


def serialize_versioned(document):
    return yaml.safe_dump(document, sort_keys=False, allow_unicode=True)


def running_version(document):
    return {"version": VERSION, **{key: value for key, value in document.items()
                                    if key != "version"}}


def read_versioned(path, migrations, *, default, with_node=False,
                   persist=True, versioned=has_version, compatible=None):
    # @implements s-5c0069
    # @tested-by #ut-r6p2ws
    # #im-8e4f3cb2
    previous, node = versioned_yaml(path, default)
    document = migrate_version(path, previous, migrations, versioned=versioned,
                               compatible=compatible)
    if document is previous:
        return (document, node) if with_node else document
    if persist:
        with file_lock(path):
            previous, node = versioned_yaml(path, default)
            document = migrate_version(path, previous, migrations, versioned=versioned,
                                       compatible=compatible)
            if document is not previous:
                document = running_version(document)
                write_text(path, serialize_versioned(document))
    if with_node and document is not previous:
        _, node = parse_yaml(serialize_versioned(document))
    return (document, node) if with_node else document


def update_versioned(path, migrations, edit, *, default, versioned=has_version,
                     compatible=None):
    # @implements s-5c0061
    # @implements s-5c0070
    # @tested-by #ut-g2d7rh
    # #im-9c7d4a52
    with file_lock(path):
        previous, _ = versioned_yaml(path, default)
        document = migrate_version(path, previous, migrations, versioned=versioned,
                                   compatible=compatible)
        updated = edit(document)
        if updated != previous:
            updated = running_version(updated)
            write_text(path, serialize_versioned(updated))
        return updated


def repository_root(path):
    directory = path.parent
    return next((parent for parent in (directory, *directory.parents) if (parent / ".git").exists()), None)


def literal_gitignore_path(path, repo):
    relative = path.relative_to(repo).as_posix()
    if "\n" in relative or "\r" in relative:
        raise ValueError("Git ignore rules cannot name a path containing a newline")
    escaped = "".join(f"\\{char}" if char in "\\*?[]" else char for char in relative)
    stripped = escaped.rstrip(" ")
    return os.fsencode(f"/{stripped}" + r"\ " * (len(escaped) - len(stripped)))


def ignore_project_config(path, *, allow_in_git, home_allow_in_git):
    # @implements s-tc0030
    # @implements s-tc0032
    # @implements s-tc0035
    # @tested-by #ut-q7c4vd
    # #im-c611e003
    repo = repository_root(path)
    if repo is None:
        return
    patterns = (os.fsencode(f"{path.name}.lock"), *STATE_IGNORE_RULES)
    if not home_allow_in_git:
        patterns = (os.fsencode(path.name), *patterns)
    relative = path.relative_to(repo).as_posix()
    config_path = None
    if allow_in_git or home_allow_in_git or ("\n" not in relative and "\r" not in relative):
        config_path = literal_gitignore_path(path, repo)
    config_rule = None
    if allow_in_git:
        config_rule = b"!" + config_path
    elif home_allow_in_git:
        config_rule = config_path
    update_gitignore(repo, patterns, config_path=config_path, config_rule=config_rule)


def ignore_project_state(path):
    # @implements s-tc0030
    # @implements s-tc0031
    # @tested-by #ut-z6w8hr
    # #im-a65df01b
    repo = repository_root(path)
    if repo is None:
        return
    patterns = STATE_IGNORE_RULES
    if path.name != DEFAULT_STATE_FILE:
        state_rule = literal_gitignore_path(path, repo)
        patterns = (*patterns, state_rule, state_rule + b".lock")
    update_gitignore(repo, patterns)


def update_gitignore(repo, patterns, *, config_path=None, config_rule=None):
    gitignore = repo / ".gitignore"
    while True:
        with gitignore.open("a+b") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            # Another writer may have replaced the file while we waited.
            if not os.path.samestat(os.fstat(stream.fileno()), gitignore.stat()):
                continue
            stream.seek(0)
            previous = stream.read()
            updated = gitignore_rules(previous, patterns, config_path=config_path, config_rule=config_rule)
            if updated != previous:
                write_bytes(gitignore, updated)
            return


def gitignore_rules(previous, patterns, *, config_path=None, config_rule=None):
    lines = previous.splitlines(keepends=True)
    rules = previous.splitlines()
    missing = [pattern for pattern in patterns if pattern not in rules]
    if config_path is not None:
        own_rules = {config_path, b"!" + config_path}
        for index, (marker, rule) in enumerate(zip(rules, rules[1:])):
            if marker == CONFIG_POLICY_MARKER and rule in own_rules:
                if rule == config_rule and not missing:
                    return previous
                del lines[index:index + 2]
                break
        if config_rule is not None:
            missing.extend((CONFIG_POLICY_MARKER, config_rule))
    if missing:
        newline = b"\r\n" if b"\r\n" in previous else b"\n"
        if lines and not lines[-1].endswith(b"\n"):
            lines.append(newline)
        lines.extend(rule + newline for rule in missing)
    return b"".join(lines)
