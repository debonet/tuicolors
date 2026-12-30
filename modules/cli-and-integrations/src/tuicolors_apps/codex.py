"""Translate Codex lifecycle events to ordinary tuicolors app states."""

import json
import os
from pathlib import Path
import shlex
from shutil import which
import sys

from tuicolors_colors import add_color_modifiers
from tuicolors_config import document_entry, ordered_rows, set_document_entry, status_sequence, update_config
from tuicolors_files import update_file
from tuicolors_state import set_state

EVENTS = ("SessionStart", "UserPromptSubmit", "Stop", "Interrupt", "SessionEnd")
DISPLAY_NAME = "Codex"
BLOCKED = ("$status(completed)", "$status(working)")
PREVIOUS_BLOCKED = ("$status(working)", "$status(completed)")


def in_session():
    return bool(os.environ.get("CODEX_SESSION_ID"))


def detected(home, environ):
    directory = Path(environ.get("CODEX_HOME") or home / ".codex").expanduser()
    return (directory.is_dir() or bool(environ.get("CODEX_SESSION_ID"))
            or which("codex", path=environ.get("PATH", "")) is not None)


def color_preset(color, *, channel="bg"):
    # @implements s-tc0186
    # @implements s-tc0187
    # @implements s-g6m4xz
    # @implements s-tc0189
    # @implements s-tc0190
    # @implements s-s8v5kp
    # @tested-by #ut-c8p2fg
    # #im-c7d9fc32
    blocked = [f"{status}.colors.{channel}" for status in BLOCKED]
    if channel == "font":
        return {"working": color, "completed": add_color_modifiers("dark", color), "blocked": blocked}
    working = f".1*{color}"
    completed = f".2*{color}"
    return {"working": working, "completed": completed, "blocked": blocked}


def migrate_blocked_defaults(rows, default):
    # @implements s-tc0184
    # @implements s-zp8fx3
    # @tested-by #ut-c7q3eu
    # #im-e2cb79af
    old = {
        channel: [f"{status}.colors.{channel}" for status in PREVIOUS_BLOCKED]
        for channel in ("bg", "font")
    }
    previous = {"status(blocked)": list(PREVIOUS_BLOCKED)}
    combined = {"status(blocked)": {"colors": old}}
    separate = [{"status(blocked)": {"colors": {channel: frames}}} for channel, frames in old.items()]
    migrated = []
    index = 0
    while index < len(rows):
        pair = rows[index:index + 2]
        if rows[index] in (previous, combined):
            migrated.append(default)
        elif pair == separate or pair == separate[::-1]:
            migrated.append(default)
            index += 1
        else:
            migrated.append(rows[index])
        index += 1
    return migrated


def add_defaults(document):
    # @implements s-n7wq4m
    # @implements s-tc0185
    # @tested-by #ut-c3q8ah
    # #im-ce2144ac
    app_key = "app(codex)"
    directory_key = "dir(*)"

    def update_scope(scope, rows):
        original = ordered_rows(rows)
        default = {"status(blocked)": list(BLOCKED)}
        defaults = migrate_blocked_defaults(original, default)
        if not any(status_sequence(row.get("status(blocked)")) for row in defaults):
            defaults.insert(0, default)
        return scope if defaults == original else set_document_entry(scope, app_key, defaults)

    if (previous := document_entry(document, app_key, None)) is not None:
        return update_scope(document, previous)

    rows = ordered_rows(document)
    directory_index = None
    for index in reversed(range(len(rows))):
        scope = rows[index].get(directory_key)
        if scope is None:
            continue
        directory_index = index
        if (previous := document_entry(scope, app_key, None)) is None:
            continue
        updated = update_scope(scope, previous)
        return document if updated is scope else (
            {**document, directory_key: updated} if isinstance(document, dict)
            else [*rows[:index], {directory_key: updated}, *rows[index + 1:]]
        )

    default_app = update_scope({}, [])
    if directory_index is None:
        defaults = {directory_key: default_app}
        return {**defaults, **document} if isinstance(document, dict) else [defaults, *rows]
    existing = rows[directory_index][directory_key]
    updated = {**default_app, **existing} if isinstance(existing, dict) else [default_app, *existing]
    if isinstance(document, dict):
        return {**document, directory_key: updated}
    rows[directory_index] = {directory_key: updated}
    return rows


def install_defaults():
    update_config(Path.home().resolve(), add_defaults)


def hooks_path(home=None):
    directory = home if home is not None else Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
    return (directory / "hooks.json").resolve()


def read_hooks(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def owned(entry):
    try:
        parts = shlex.split(entry.get("command", ""))
    except ValueError:
        return False
    if not parts:
        return False
    program = Path(parts[0]).name
    return (
        program in {"tuicolor", "tuicolors", "tuicolors-npm"} and parts[1:] in (["hook"], ["hook", "codex"])
        or program in {"codex-tuicolors-hook", "codex-ghostty-title-color-hook", "set-bg-color-like-title"}
    )


def restore_defaults(document):
    hooks = read_hooks(hooks_path()).get("hooks", {})
    if any(owned(entry) for event in EVENTS for group in hooks.get(event, ())
           for entry in group.get("hooks", ())):
        return add_defaults(document)
    return document


def configure(executable, *, install, home=None):
    # @implements s-h3f6wb
    # @tested-by #ut-c6r5fa
    # #im-b93db28e
    path = hooks_path(home)
    if not install and not path.exists():
        return
    binary = os.environ.get("TUICOLORS_EXECUTABLE", str(executable))
    # The legacy command delegates to this module. Keeping it preserves the
    # review status of unchanged hooks when upgrading the installed CLI.
    command = shlex.join((binary, "hook"))

    def edit(document):
        hooks = {}
        for event, groups in document.get("hooks", {}).items():
            for group in groups:
                entries = [entry for entry in group.get("hooks", []) if not owned(entry)]
                if entries or not group.get("hooks"):
                    hooks.setdefault(event, []).append({**group, "hooks": entries})
        if install:
            for event in EVENTS:
                timeout = 3 if event in {"Interrupt", "SessionEnd"} else 5
                action = {"type": "command", "command": command, "timeout": timeout, "statusMessage": "tuicolor"}
                hooks.setdefault(event, []).append({"hooks": [action]})
        return {**document, "hooks": hooks}

    if install:
        install_defaults()
    update_file(path, read_hooks, edit, lambda doc: json.dumps(doc, indent=2) + "\n")
    print(f"{'Installed' if install else 'Removed'} tuicolors Codex hooks")


def hook():
    # @implements s-tc0178
    # @implements s-tc0179
    # @implements s-tc0180
    # @implements s-tc0181
    # @implements s-tc0182
    # @tested-by #ut-c9w7bs
    # #im-f412b3c6
    event = json.load(sys.stdin)
    if not isinstance(event, dict):
        raise ValueError("Codex hook input must be a JSON object")
    name = event.get("hook_event_name", event.get("event"))
    session = event.get("session_id") or os.environ.get("CODEX_SESSION_ID")
    if name not in EVENTS:
        return
    if not isinstance(session, str) or not session.strip():
        raise ValueError("Codex hook requires a session ID")
    if name == "SessionStart":
        block = shlex.join(("tuicolors", "state", "--app", "codex", "--session", session, "blocked"))
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": name,
            "additionalContext": f"When waiting for user input, run `{block}` before ending the turn.",
        }}))
        return
    state = {"UserPromptSubmit": "working", "Stop": "completed", "Interrupt": "completed", "SessionEnd": None}[name]
    directory = Path(event.get("cwd") or Path.cwd()).resolve()
    set_state(directory, "codex", session, state, keep_blocked=name in {"Stop", "Interrupt"})
