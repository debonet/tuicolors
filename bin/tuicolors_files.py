"""Read and atomically update tuicolors YAML and integration files."""

import fcntl
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

import yaml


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


def read_yaml(path, *, with_node=False):
    try:
        data, node = parse_yaml(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        data, node = None, None
    except (ValueError, yaml.YAMLError) as exc:
        raise ValueError(f"{path}: {exc}") from exc
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a YAML mapping")
    return (data, node) if with_node else data


def file_stamp(path):
    try:
        info = path.stat()
        return path, info.st_ino, info.st_size, info.st_mtime_ns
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


def update_file(path, read, edit, serialize):
    with file_lock(path):
        current = read(path)
        updated = edit(current)
        if updated != current:
            write_text(path, serialize(updated))


def update_yaml(path, edit):
    update_file(path, read_yaml, edit, lambda doc: yaml.safe_dump(doc, sort_keys=False, allow_unicode=True))


def ignore_project_config(path, *, allow_in_git):
    directory = path.parent
    repo = next((parent for parent in (directory, *directory.parents) if (parent / ".git").exists()), None)
    if repo is None:
        return
    relative = path.relative_to(repo).as_posix()
    if allow_in_git and ("\n" in relative or "\r" in relative):
        raise ValueError("Git ignore rules cannot name a path containing a newline")
    escaped = "".join(f"\\{char}" if char in "\\*?[]" else char for char in relative)
    exception = (b"# tuicolors allow-in-git", os.fsencode(f"!/{escaped}"))
    patterns = (os.fsencode(path.name), os.fsencode(f"{path.name}.lock"))
    gitignore = repo / ".gitignore"
    while True:
        with gitignore.open("a+b") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            # Another writer may have replaced the file while we waited.
            if not os.path.samestat(os.fstat(stream.fileno()), gitignore.stat()):
                continue
            stream.seek(0)
            previous = stream.read()
            updated = gitignore_rules(previous, patterns, exception, allow_in_git)
            if updated != previous:
                write_bytes(gitignore, updated)
            return


def gitignore_rules(previous, patterns, exception, allow_in_git):
    lines = previous.splitlines(keepends=True)
    rules = previous.splitlines()
    missing = [pattern for pattern in patterns if pattern not in rules]
    for index, pair in enumerate(zip(rules, rules[1:])):
        if pair == exception:
            if allow_in_git and not missing:
                return previous
            del lines[index:index + 2]
            break
    if allow_in_git:
        missing.extend(exception)
    if missing:
        newline = b"\r\n" if b"\r\n" in previous else b"\n"
        if lines and not lines[-1].endswith(b"\n"):
            lines.append(newline)
        lines.extend(rule + newline for rule in missing)
    return b"".join(lines)
