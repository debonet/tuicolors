"""Translate Codex lifecycle events to ordinary tuicolors app states."""

import json
import os
from pathlib import Path
import shlex
from shutil import which
import sys

from tuicolors_colors import add_color_modifiers
from tuicolors_config import compact_scope_rows, edit_document_sections, ordered_rows
from tuicolors_files import update_file
from tuicolors_state import session_record, set_state

EVENTS = ("SessionStart", "UserPromptSubmit", "Stop", "Interrupt", "SessionEnd")
DISPLAY_NAME = "Codex"
BLOCKED = ("$state(completed)", "$state(working)")
PREVIOUS_BLOCKED = ("$state(working)", "$state(completed)")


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
    blocked = [f"{reference}.colors.{channel}" for reference in BLOCKED]
    if channel == "font":
        return {"working": color, "completed": add_color_modifiers("dark", color), "blocked": blocked}
    working = f".1*{color}"
    completed = f".2*{color}"
    return {"working": working, "completed": completed, "blocked": blocked}


def remove_blocked_defaults(scope):
    # @implements s-q5p4zk
    # @tested-by #ut-c7q3eu
    # #im-e2cb79af
    old = {
        channel: [f"{reference}.colors.{channel}" for reference in PREVIOUS_BLOCKED]
        for channel in ("bg", "font")
    }
    generated = ({"state(blocked)": list(BLOCKED)},
                 {"state(blocked)": list(PREVIOUS_BLOCKED)},
                 {"state(blocked)": {"colors": old}})
    separate = [{"state(blocked)": {"colors": {channel: frames}}}
                for channel, frames in old.items()]
    rows = ordered_rows(scope)
    migrated = []
    index = 0
    while index < len(rows):
        pair = rows[index:index + 2]
        if pair == separate or pair == separate[::-1]:
            index += 1
        elif rows[index] not in generated:
            migrated.append(rows[index])
        index += 1
    if migrated == rows:
        return scope
    if not migrated:
        return None
    return compact_scope_rows(migrated) if isinstance(scope, dict) else migrated


def migrate_defaults(document):
    def migrate(scope):
        return edit_document_sections(scope, "app(codex)", remove_blocked_defaults)

    def migrate_directory(scope):
        updated = migrate(scope)
        return updated if updated or updated == scope else None

    return edit_document_sections(migrate(document), "dir(*)", migrate_directory)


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


def is_installed():
    hooks = read_hooks(hooks_path()).get("hooks", {})
    return any(owned(entry) for event in EVENTS for group in hooks.get(event, ())
               for entry in group.get("hooks", ()))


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

    update_file(path, read_hooks, edit, lambda doc: json.dumps(doc, indent=2) + "\n")
    print(f"{'Installed' if install else 'Removed'} tuicolors Codex hooks")


def hook():
    # @implements s-tc0178
    # @implements s-k2m7fv
    # @implements s-tc0180
    # @implements s-tc0181
    # @implements s-tc0182
    # @implements s-c2j9pn
    # @implements s-x9h4nr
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
        block = shlex.join(("tuicolors", "state", "--app", "codex", "--session",
                            session, "blocked", "REASON"))
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": name,
            "additionalContext": (
                f"When waiting for user input, run `{block}` before ending the "
                "turn. Replace REASON with a quoted explanation of what you "
                "are waiting for."
            ),
        }}))
        return
    directory = Path(event.get("cwd") or Path.cwd()).resolve()
    if name == "SessionEnd":
        set_state(directory, "codex", session, None)
    elif name == "UserPromptSubmit":
        prompt = event.get("prompt")
        excerpt = prompt[:120] if isinstance(prompt, str) else ""
        reason = excerpt if excerpt.strip() else "Prompt submitted"
        set_state(directory, "codex", session, "working", reason,
                  keep_blocked=False)
    else:
        record = session_record(directory, "codex", session)
        fallback = "Turn interrupted" if name == "Interrupt" else "Turn completed"
        set_state(directory, "codex", session, "completed",
                  record.get("reason") or fallback, keep_blocked=True)
