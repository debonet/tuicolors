"""Report Claude Code lifecycle events without changing agent decisions."""

import json
import os
from pathlib import Path
import shlex
from shutil import which
import sys

from tuicolors_colors import add_color_modifiers
from tuicolors_files import update_file
from tuicolors_state import session_record, set_state


DISPLAY_NAME = "Claude Code"
EVENT_STATES = {
    "UserPromptSubmit": "working",
    "PermissionRequest": "blocked",
    "PostToolUse": "working",
    "PostToolUseFailure": "working",
    "Stop": "completed",
    "SessionEnd": None,
}
EVENT_REASONS = {
    "UserPromptSubmit": "Prompt submitted",
    "PermissionRequest": "Permission requested",
    "PostToolUse": "Tool use completed",
    "PostToolUseFailure": "Tool use failed",
    "Stop": "Turn completed",
}


def in_session():
    return bool(os.environ.get("CLAUDECODE"))


def config_directory(home, environ):
    return Path(environ.get("CLAUDE_CONFIG_DIR") or home / ".claude").expanduser()


def detected(home, environ):
    return (config_directory(home, environ).is_dir()
            or (home / ".claude.json").is_file()
            or bool(environ.get("CLAUDECODE"))
            or which("claude", path=environ.get("PATH", "")) is not None)


def color_preset(color, *, channel="bg"):
    if channel == "font":
        completed = add_color_modifiers("dark", color)
        working = color
    else:
        completed = f".2*{color}"
        working = f".1*{color}"
    return {"completed": completed, "working": working,
            "blocked": [completed, working]}


def read_settings(path):
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    if not isinstance(document, dict):
        raise ValueError(f"{path}: expected a JSON object")
    return document


def owned(handler):
    command = handler.get("command")
    if handler.get("type") != "command" or not isinstance(command, str):
        return False
    try:
        parts = shlex.split(command)
    except ValueError:
        return False
    return (parts[1:] == ["hook", "claude"]
            and Path(parts[0]).name in {"tuicolors", "tuicolor", "tuicolors-npm"})


def configure(executable, *, install, home=None):
    # @implements s-h3f6wb
    # @tested-by #ut-k2m8tx
    # #im-b6403a4d
    directory = (home if home is not None
                 else config_directory(Path.home(), os.environ))
    path = (directory / "settings.json").resolve()
    if not install and not path.exists():
        return
    binary = os.environ.get("TUICOLORS_EXECUTABLE", str(executable))
    command = shlex.join((binary, "hook", "claude"))

    def edit(document):
        hooks = document.get("hooks", {})
        if not isinstance(hooks, dict):
            raise ValueError(f"{path}: hooks must be a JSON object")
        hooks = dict(hooks)
        for event in EVENT_STATES:
            groups = []
            existing = hooks.get(event, [])
            if not isinstance(existing, list):
                raise ValueError(f"{path}: {event} must be a list of hook groups")
            for group in existing:
                handlers = group.get("hooks", []) if isinstance(group, dict) else None
                if not isinstance(handlers, list) or not all(
                    isinstance(entry, dict) for entry in handlers
                ):
                    raise ValueError(f"{path}: {event} has an invalid hook group")
                entries = [entry for entry in handlers if not owned(entry)]
                if entries or not handlers:
                    groups.append({**group, "hooks": entries} if entries else group)
            if install:
                groups.append({"hooks": [{
                    "type": "command", "command": command, "timeout": 5,
                }]})
            if groups:
                hooks[event] = groups
            else:
                hooks.pop(event, None)
        return {**document, "hooks": hooks} if hooks or "hooks" in document else document

    update_file(path, read_settings, edit,
                lambda document: json.dumps(document, indent=2) + "\n")
    print(f"{'Installed' if install else 'Removed'} tuicolors Claude Code hooks")


def hook_reason(event, name, previous):
    # @implements s-g5f8jt
    # @implements s-w8b4ad
    # @tested-by #ut-d8q4mf
    # #im-f7a835d0
    fallback = EVENT_REASONS[name]
    if name == "UserPromptSubmit":
        prompt = event.get("prompt")
        excerpt = prompt[:120] if isinstance(prompt, str) else ""
        return excerpt if excerpt.strip() else fallback
    reason = previous.get("reason") or ""
    if previous.get("state") == "blocked":
        summary, _, excerpt = reason.partition("\n")
        prefix = EVENT_REASONS["PermissionRequest"]
        matches = summary == prefix or summary.startswith(prefix + " for ")
        reason = excerpt if matches else ""
    if name == "PermissionRequest":
        tool = event.get("tool_name")
        if isinstance(tool, str) and tool.strip():
            fallback += f" for {' '.join(tool.split())}"
        return f"{fallback}\n{reason}" if reason else fallback
    return reason or fallback


def hook():
    # @implements s-x8c6jm
    # @implements s-x4y9cw
    # @implements s-v7q3fp
    # @tested-by #ut-r8n5qb
    # #im-a23d9ec0
    event = json.load(sys.stdin)
    if not isinstance(event, dict):
        raise ValueError("Claude Code hook input must be a JSON object")
    name = event.get("hook_event_name")
    if not isinstance(name, str) or name not in EVENT_STATES:
        return
    session = event.get("session_id")
    directory = event.get("cwd")
    if not isinstance(session, str) or not session.strip():
        raise ValueError("Claude Code hook requires a session ID")
    if not isinstance(directory, str) or not directory.strip():
        raise ValueError("Claude Code hook requires a working directory")
    directory = Path(directory).resolve()
    state = EVENT_STATES[name]
    if state is None:
        set_state(directory, "claude", session, None)
        return
    previous = ({} if name == "UserPromptSubmit"
                else session_record(directory, "claude", session))
    set_state(directory, "claude", session, state,
              hook_reason(event, name, previous))
