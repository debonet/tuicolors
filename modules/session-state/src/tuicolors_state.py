"""The shared state file is separate from the rules that locate and color it."""

from datetime import datetime, timezone
import os
import re

from tuicolors_config import SHELL_APPS, Config, state_family
from tuicolors_files import (
    VERSION, ignore_project_state, read_versioned, update_versioned,
)
from tuicolors_processes import PROCESS_GONE, ProcessInfo as ProcessInfo
from tuicolors_processes import process_info as _process_info


PRIORITY = {"completed": 0, "active": 1, "working": 2, "error": 4, "blocked": 5}
APP_SELECTOR = re.compile(r"app\(([^()]+)\)")
EMPTY_STATE = {"version": VERSION, "states": {}}


# @implements s-c9v4fk
# @tested-by #ut-r9m5x4
# #im-244d6a81
def _reset_legacy_states(_document):
    return {"version": "5.0.0", "states": {}}


STATE_MIGRATIONS = {0: _reset_legacy_states, 4: _reset_legacy_states}


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _positive_pid(value):
    return type(value) is int and value > 0


def _timestamp(value):
    if isinstance(value, str):
        if value.endswith("Z"):
            value = value.removesuffix("Z") + "+00:00"
        value = datetime.fromisoformat(value)
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("session state timestamps must include a time zone")
    return value.astimezone(timezone.utc)


def _stamp(value):
    return _timestamp(value).isoformat().replace("+00:00", "Z")


# @implements s-f8d3w1
# @implements s-r3h7w8
# @implements s-q4fx6v
# @tested-by #ut-d6f3w8
# #im-9f78a410
def read_states(document):
    states = document.get("states", {})
    if not isinstance(states, dict):
        raise ValueError("states must be a mapping of app selectors to sessions")
    apps = {}
    for selector, sessions in states.items():
        match = (APP_SELECTOR.fullmatch(selector)
                 if isinstance(selector, str) else None)
        if match is None or not _text(match[1]) or not isinstance(sessions, dict):
            raise ValueError("states must map app(NAME) selectors to session mappings")
        records = apps.setdefault(match[1], {})
        for session, record in sessions.items():
            if not _text(session) or not isinstance(record, dict):
                raise ValueError("session IDs must be nonempty and map to records")
            if not _text(record.get("state")) or not _text(record.get("reason")):
                raise ValueError("session records require a nonempty state and reason")
            if not _positive_pid(record.get("pid")):
                raise ValueError("session records require a positive integer PID")
            records[session] = {
                **record, "timestamp": _stamp(record.get("timestamp")),
            }
    return apps


def _state_document(document, states):
    return {**document, "states": {
        f"app({app})": sessions for app, sessions in states.items() if sessions
    }}


def _owner_validity(app, record, process):
    if process is None:
        return None
    return (process is not PROCESS_GONE and process.app == app
            and process.started <= _timestamp(record["timestamp"]))


# @implements s-cz72k8
# @implements s-k6r9d3
# @implements s-jd38hw
# @tested-by #ut-h7b9d2
# @tested-by #ut-x8m2v6
# #im-5abc0754
def _prune_states(document):
    states = read_states(document)
    processes = {}
    changed = False
    for app, sessions in states.items():
        for session, record in list(sessions.items()):
            pid = record["pid"]
            if pid not in processes:
                processes[pid] = _process_info(pid)
            if _owner_validity(app, record, processes[pid]) is False:
                del sessions[session]
                changed = True
    return _state_document(document, states) if changed else document


# @implements s-h9r5dw
# @implements s-x4v6jp
# @implements s-g6f2ra
# @implements s-d7qw4r
# @implements s-h7w8jk
# @implements s-q4fx6v
# @tested-by #ut-f3g4v8
# @tested-by #ut-w3h8b5
# #im-eada0276
def read_state_file(path, *, prune=False):
    if prune and path.exists():
        document = update_versioned(
            path, STATE_MIGRATIONS, _prune_states, default=EMPTY_STATE,
        )
    else:
        document = read_versioned(path, STATE_MIGRATIONS, default=EMPTY_STATE)
    return read_states(document)


def session_record(directory, app, session):
    path = Config(directory).for_app(app).path
    return read_state_file(path).get(app, {}).get(session, {})


# @implements s-j5h9ar
# @tested-by #ut-v2k7q6
# #im-a4c12b83
def _resolve_owner_pid(app, record):
    if record and _owner_validity(app, record, _process_info(record["pid"])):
        return record["pid"]
    pid = os.getppid()
    visited = set()
    while pid > 0 and pid not in visited:
        visited.add(pid)
        process = _process_info(pid)
        if process is None or process is PROCESS_GONE:
            break
        if process.app == app:
            return pid
        pid = process.parent_pid
    raise ValueError(f"could not determine the owning PID for {app}; supply --pid")


def set_state(directory, app, session, state, reason=None, *, pid=None,
              keep_blocked=False):
    # @implements s-tc0116
    # @implements s-tc0117
    # @implements s-tc0118
    # @implements s-f8d3w1
    # @implements s-r3h7w8
    # @implements s-tc0120
    # @implements s-tc0159
    # @implements s-v2f9gt
    # @implements s-a5v8ph
    # @implements s-w2v9f3
    # @implements s-c9f5zd
    # @implements s-b8w3px
    # @implements s-x8c3kb
    # @implements s-n7h2kv
    # #im-2ef04b91
    # @tested-by #ut-q6m8dk
    # @tested-by #ut-j7z3pa
    # @tested-by #ut-r6c3mv
    # @tested-by #ut-p7x4k9
    if (not _text(app) or "(" in app or ")" in app or not _text(session)
            or (state is not None and not _text(state))):
        raise ValueError("app, session ID and state must be nonempty and valid")
    if state is not None:
        if not _text(reason):
            raise ValueError("setting a state requires a nonempty reason")
        if pid is not None and not _positive_pid(pid):
            raise ValueError("state owner PID must be a positive integer")
    path = Config(directory).for_app(app).path

    def edit(document):
        states = read_states(document)
        sessions = states.setdefault(app, {})
        previous = sessions.get(session)
        if state is None:
            if previous is None:
                return document
            del sessions[session]
        elif (keep_blocked and previous is not None
              and previous["state"] == "blocked"):
            return document
        else:
            owner = pid if pid is not None else _resolve_owner_pid(app, previous)
            sessions[session] = {
                "state": state, "pid": owner,
                "timestamp": _stamp(datetime.now(timezone.utc)), "reason": reason,
            }
        return _state_document(document, states)

    ignore_project_state(path)
    update_versioned(path, STATE_MIGRATIONS, edit, default=EMPTY_STATE)


def process_app(pid):
    process = _process_info(pid)
    if process is None or process is PROCESS_GONE:
        raise ValueError(f"could not determine application for parent process {pid}")
    return process.app


def selected_state(config, *, shell=None, shell_app="zsh", foreground=None,
                   observed_app=None, prune=True):
    # @implements s-j4f9qx
    # @implements s-w3r9xs
    # @implements s-tc0124
    # @implements s-tc0125
    # @implements s-m4v7hw
    # @implements s-tc0126
    # #im-b75d04a8
    # @tested-by #ut-v8g3sr
    # @tested-by #ut-m4x2tg
    candidates = []
    for path in sorted(config.state_paths()):
        for app, sessions in read_state_file(path, prune=prune).items():
            if config.for_app(app).path != path:
                continue
            for session, record in sessions.items():
                if (shell and app in SHELL_APPS
                        and (app != shell_app or session != shell)):
                    continue
                candidates.append((app, record, len(candidates)))
    if not candidates:
        return foreground or (shell_app if shell else ""), "completed"

    def score(row):
        app, record, index = row
        family = state_family(app, record["state"])
        if app in SHELL_APPS and family == "working":
            family = "active"
        return (
            app == foreground, app == observed_app, PRIORITY.get(family, 3),
            _timestamp(record["timestamp"]), index,
        )

    app, record, _ = max(candidates, key=score)
    return app, record["state"]
