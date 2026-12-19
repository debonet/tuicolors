"""Translate Codex lifecycle events to ordinary tuicolors app states."""

import json
import os
from pathlib import Path
import shlex
import sys

from tuicolors_config import entry_matches, ordered_rows, update_config
from tuicolors_files import update_file
from tuicolors_state import set_state

EVENTS = ("SessionStart", "UserPromptSubmit", "Stop", "Interrupt", "SessionEnd")
BLOCKED_BG = ("$bg-color-working", "$bg-color-completed")
BLOCKED_FONT = ("$font-color-working", "$font-color-completed")


def in_session():
    return bool(os.environ.get("CODEX_SESSION_ID"))


def color_preset(color, *, channel="bg"):
    if channel == "font":
        return {"working": color, "completed": f"dark {color}", "blocked": list(BLOCKED_FONT)}
    working = f".1*{color}"
    completed = f".2*{color}"
    return {"working": working, "completed": completed, "blocked": list(BLOCKED_BG)}


def install_defaults():
    app_key = "app(codex)"

    def edit(document):
        rows = ordered_rows(document.get(app_key, []))
        missing = [
            {key: list(colors)}
            for key, colors in (("bg-color-blocked", BLOCKED_BG), ("font-color-blocked", BLOCKED_FONT))
            if not any(entry_matches(row, key) for row in rows)
        ]
        if not missing:
            return document
        defaults = [*missing, *rows]
        if app_key in document:
            return {**document, app_key: defaults}
        return {app_key: defaults, **document}

    update_config(Path.home().resolve(), edit)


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


def configure(executable, *, install, home=None):
    directory = home if home is not None else Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
    path = (directory / "hooks.json").resolve()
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
