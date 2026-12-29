"""The shared state file is separate from the rules that locate and color it."""

from pathlib import Path
import subprocess

from tuicolors_config import SHELL_APPS, Config, entries, state_family
from tuicolors_files import ignore_project_state, read_yaml, update_yaml

PRIORITY = {"completed": 0, "active": 1, "working": 2, "error": 4, "blocked": 5}


def read_states(document):
    values = {}
    apps = document.get("states", [])
    app_entries = apps.items() if isinstance(apps, dict) else entries(apps, "states")
    for app, sessions in app_entries:
        if not isinstance(app, str) or not app.strip():
            raise ValueError("state app names must be non-empty strings")
        session_entries = sessions.items() if isinstance(sessions, dict) else entries(sessions, app)
        target = values.setdefault(app, {})
        for session, state in session_entries:
            if not isinstance(session, str) or not session.strip() or not isinstance(state, str) or not state.strip():
                raise ValueError("state session IDs and states must be non-empty strings")
            target[session] = state
    return values


def set_state(directory, app, session, state, *, keep_blocked=False):
    # @implements s-tc0116
    # @implements s-tc0117
    # @implements s-tc0118
    # @implements s-tc0119
    # @implements s-tc0120
    # @implements s-tc0156
    # @implements s-tc0159
    # @implements s-tc0194
    # @implements s-a5v8ph
    # #im-2ef04b91
    # @tested-by #ut-q6m8dk
    # @tested-by #ut-j7z3pa
    # @tested-by #ut-r6c3mv
    if not app.strip() or not session.strip() or (state is not None and not state.strip()):
        raise ValueError("app, session ID and state must be non-empty")
    path = Config(directory).for_app(app).path

    def edit(document):
        states = read_states(document)
        sessions = states.get(app, {})
        if state is None:
            if session not in sessions:
                return document
            del sessions[session]
        elif keep_blocked and sessions.get(session) == "blocked":
            return document
        else:
            if sessions.get(session) == state:
                return document
            sessions.pop(session, None)
            sessions[session] = state
        states.pop(app, None)
        if sessions:
            states[app] = sessions
        return {**document, "states": [
            {name: [{key: value} for key, value in members.items()]}
            for name, members in states.items()
        ]}

    ignore_project_state(path)
    update_yaml(path, edit)


def process_app(pid):
    try:
        command = subprocess.check_output(["ps", "-p", str(pid), "-o", "comm="], text=True).strip()
    except subprocess.CalledProcessError as exc:
        raise ValueError(f"could not determine application for parent process {pid}") from exc
    if not command:
        raise ValueError(f"could not determine application for parent process {pid}")
    return Path(command).name.lstrip("-")


def selected_state(config, *, shell=None, shell_app="zsh", foreground=None,
                   observed_app=None):
    # @implements s-j4f9qx
    # @implements s-tc0121
    # @implements s-tc0124
    # @implements s-tc0125
    # @implements s-tc0126
    # #im-b75d04a8
    # @tested-by #ut-v8g3sr
    # @tested-by #ut-m4x2tg
    candidates = []
    for path in sorted(config.state_paths()):
        try:
            modified = path.stat().st_mtime_ns
        except FileNotFoundError:
            continue
        for app, sessions in read_states(read_yaml(path)).items():
            if config.for_app(app).path != path:
                continue
            for session, state in sessions.items():
                if shell and app in SHELL_APPS and (app != shell_app or session != shell):
                    continue
                candidates.append((app, state, modified, len(candidates)))
    if not candidates:
        return foreground or (shell_app if shell else ""), "completed"
    def score(row):
        app, state, modified, index = row
        family = state_family(app, state)
        # Shell activity is a fallback while a program reports its own state.
        if app in SHELL_APPS and family == "working":
            family = "active"
        return app == foreground, app == observed_app, PRIORITY.get(family, 3), modified, index

    app, state, _, _ = max(candidates, key=score)
    return app, state
