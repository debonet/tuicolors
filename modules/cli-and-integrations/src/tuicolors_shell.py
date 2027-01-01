"""Shell hook installation and the shared terminal context protocol."""

import os
from pathlib import Path
import re
import shlex
import shutil

from tuicolors_colors import add_color_modifiers
from tuicolors_files import update_file, write_text
from tuicolors_monitor import runtime_dir
from tuicolors_state import session_record, set_state


def script_path(app):
    # @implements s-z8m6yk
    # @tested-by #ut-q8c3mf
    # #im-a4f9c627
    return Path(__file__).resolve().parent / "tuicolors_apps" / app / f"setup.{app}"


def color_preset(color, *, channel="bg"):
    # @implements s-tc0171
    # @implements s-tc0172
    # @implements s-tc0173
    # @implements s-tc0174
    # @implements s-tc0175
    # @implements s-tc0176
    # @implements s-tc0177
    # @tested-by #ut-z8c2xv
    # #im-078eb52a
    if channel == "font":
        error = "#ff6b6b"
        return {"working": color, "completed": add_color_modifiers("dark", color),
                "error": error, "blocked": [color, error]}
    completed = f".5*{color}"
    return {"completed": completed, "working": f".25*{color}", "blocked": [completed, ".5*red"]}


def shell_detected(app, paths, environ):
    return (
        Path(environ.get("SHELL", "")).name == app
        or any(path.exists() for path in paths)
        or shutil.which(app, path=environ.get("PATH", "")) is not None
    )


def startup_line(app, binary, marker):
    if app == "fish":
        quoted = "'" + binary.replace("\\", "\\\\").replace("'", "\\'") + "'"
        return (
            f"if test -x {quoted}; "
            f"source ({quoted} _shell-path fish) {quoted}; end{marker}"
        )
    quoted = shlex.quote(binary)
    if app == "tcsh":
        quoted = quoted.replace("!", "\\!")
        return (
            f'if ( $?tcsh && -x {quoted} ) source '
            f'"`{quoted} _shell-path tcsh`" {quoted}{marker}'
        )
    command = f'source "$({quoted} _shell-path {app})" {quoted}'
    condition = f"[ -x {quoted} ]"
    if app == "bash":
        condition = f'[ -n "${{BASH_VERSION-}}" ] && {condition}'
        command += ' "$(trap -p DEBUG)" "$(trap -p EXIT)"'
        command += (
            '; if [ -n "${_tuicolors_bash_debug_trap-}" ]; then '
            'trap "$_tuicolors_bash_debug_trap" DEBUG; fi'
        )
    return f"if {condition}; then {command}; fi{marker}"


def configure_startup(app, executable, *, install, active, known=()):
    # @implements s-h3f6wb
    # @tested-by #ut-s5n6pc
    # #im-1af743c6
    marker = f" # tuicolors {app} integration"
    binary = os.environ.get("TUICOLORS_EXECUTABLE", str(executable))
    line = startup_line(app, binary, marker)
    targets = {path.resolve() for path in active}
    paths = targets | {path.resolve() for path in known if path.is_file()}
    for path in sorted(paths):
        add = install and path in targets
        if not add and not path.is_file():
            continue

        def read(target):
            return target.read_text(encoding="utf-8") if target.exists() else ""

        def edit(text):
            original = "".join(
                row for row in text.splitlines(keepends=True)
                if not row.rstrip("\r\n").endswith(marker)
            )
            if not add:
                return original
            separator = "\n" if original and not original.endswith("\n") else ""
            return original + separator + line + "\n"

        update_file(path, read, edit, str)
    print(f"{'Installed' if install else 'Removed'} tuicolors {app} hooks")


def context_path():
    for fd in (0, 1, 2):
        if os.isatty(fd):
            return runtime_dir() / f"{Path(os.ttyname(fd)).name}.context"
    return None


def command_name(line):
    try:
        words = shlex.split(line)
    except ValueError:
        return ";"
    for word in words:
        if word not in {"command", "builtin", "exec", "time", "--"} and not re.match(
            r"[a-zA-Z_]\w*=", word
        ):
            return Path(word).name or ";"
    return ";"


def pending_command(record):
    state = record.get("state", "")
    if state == "working":
        return ";"
    return state.removeprefix("working-") if state.startswith("working-") else ""


# @implements s-d9v4ny
# @implements s-w7r2vn
# @implements s-z4x8nb
# @implements s-q6m8ya
# @implements s-g8q6dx
# #im-ccb511d4
# @tested-by #ut-f7mz3r
# @tested-by #ut-h3kp6n
def shell_event(app, pid, phase, detail=""):
    code = int(detail) if phase == "after" else 0
    path = context_path()
    if path is None:
        return code
    session = str(pid)
    directory = Path.cwd().resolve()
    try:
        old_directory, old_session, command, old_app, _ = path.read_text(
            encoding="utf-8",
        ).split("\0")
        previous = Path(old_directory) if (old_app, old_session) == (app, session) else None
    except (FileNotFoundError, ValueError):
        previous, command = None, ""
    if phase == "exit":
        if previous is not None:
            set_state(previous, app, session, None)
            path.unlink(missing_ok=True)
        return code
    if phase == "after" and (command or previous is None):
        record = session_record(previous or directory, app, session)
        if previous is None:
            command = pending_command(record)
    if previous is not None and directory != previous and previous.is_dir():
        set_state(previous, app, session, None)
    if phase == "before":
        command = command_name(detail)
        state = "working" if command == ";" else f"working-{command}"
        excerpt = detail[:120]
        reason = excerpt if excerpt.strip() else "Shell command"
        set_state(directory, app, session, state, reason, pid=pid)
    else:
        if phase == "after" and command:
            state = "completed" if code == 0 else "error"
            if command != ";":
                state += f"-{command}"
            reason = record.get("reason") or "Shell command"
            if code:
                reason = f"Exit code {code}: {reason}"
            set_state(directory, app, session, state, reason, pid=pid)
        command = ""
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    write_text(path, "\0".join((str(directory), session, command, app, "")))
    return code
