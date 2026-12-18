"""Watch the current shell directory and paint the monitor's retained terminal."""

import fcntl
from itertools import cycle
import math
import os
from pathlib import Path
import select
import subprocess
import sys
import time

from tuicolors_colors import TITLE, resolve
from tuicolors_config import Config, config_sources
from tuicolors_state import selected_state

POLL = 0.05


def adapter():
    if sys.platform != "darwin" or os.environ.get("TERM_PROGRAM", "").lower() != "ghostty":
        raise RuntimeError("only Ghostty on macOS is currently supported")
    from tuicolors_platforms import macos_ghostty
    return macos_ghostty


def runtime_dir():
    return Path(os.environ.get("XDG_RUNTIME_DIR") or Path.home() / ".cache") / "tuicolors"


def shell_context(path, original_directory):
    try:
        directory, shell, foreground, _ = path.read_text(encoding="utf-8").split("\0")
        os.kill(int(shell), 0)
    except (FileNotFoundError, ProcessLookupError, ValueError):
        return original_directory, None, None
    return Path(directory).resolve(), shell, foreground


def stamp(paths):
    result = []
    for path in paths:
        try:
            info = path.stat()
            result.append((path, info.st_ino, info.st_size, info.st_mtime_ns))
        except FileNotFoundError:
            result.append((path, None))
    return result


def log_error(message):
    try:
        with (runtime_dir() / "errors.log").open("a", encoding="utf-8") as output:
            output.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}\n")
    except OSError:
        print(f"tuicolors: {message}", file=sys.stderr)


def monitor(fd, original_directory, context):
    terminal = adapter()
    if not os.isatty(fd):
        raise RuntimeError("monitor requires an open TTY")
    hangup = select.poll()
    hangup.register(fd, select.POLLHUP | select.POLLERR)
    config = config_stamp = previous_inputs = plan = previous_error = None
    previous_command = observed_app = None
    next_frame = next_paint = next_title = 0.0
    title = None
    while not hangup.poll(0):
        try:
            directory, shell, foreground = shell_context(context, original_directory)
            sources = config.sources if config and directory == config.directory else config_sources(directory)
            current_stamp = stamp(sources)
            if current_stamp != config_stamp:
                config = Config(directory)
                config_stamp = current_stamp
                previous_inputs = None
            command = (directory, shell, foreground, stamp([context])) if shell and foreground else None
            current_inputs = (command, shell, foreground, stamp(sorted(config.state_paths())))
            if current_inputs != previous_inputs:
                if command != previous_command:
                    observed_app = None
                app, state = selected_state(config, shell=shell, foreground=foreground, observed_app=observed_app)
                if command and app != observed_app:
                    # An app can report completed while its enclosing shell command is still running.
                    observed_app = app if app != "zsh" and state != "completed" else None
                previous_command = command
                definitions = config.for_app(app)
                frames = definitions.color(state) or definitions.color("completed")
                current = (directory, app, state, frames)
                if plan != current:
                    plan = current
                    animation = cycle(frames or [(None, None)])
                    uses_title = any(TITLE.search(expression) for expression, _ in frames or [])
                    next_frame = next_title = 0.0
                previous_inputs = current_inputs
            previous_error = None
        except (OSError, ValueError, OverflowError) as exc:
            if str(exc) != previous_error:
                log_error(str(exc))
                previous_error = str(exc)

        now = time.monotonic()
        if plan is not None:
            if uses_title and now >= next_title:
                try:
                    reported = terminal.get_title(fd)
                except (OSError, RuntimeError) as exc:
                    if next_title == 0 or title:
                        log_error(str(exc))
                    reported = None
                if reported != title:
                    title, next_paint = reported, 0.0
                next_title = now + 2
                now = time.monotonic()
            if now >= next_frame:
                expression, duration = next(animation)
                next_frame = now + (duration or math.inf)
                next_paint = 0.0
            if now >= next_paint:
                color = resolve(expression, plan[0].name, title) if expression else None
                try:
                    terminal.set_background(fd, color)
                except BlockingIOError:
                    next_paint = now + POLL
                else:
                    next_paint = now + 0.75
            time.sleep(max(0, min(POLL, next_frame - now, next_paint - now)))
        else:
            time.sleep(POLL)


def start_monitor(executable, directory):
    fd = adapter().open_current_terminal()
    try:
        runtime = runtime_dir()
        runtime.mkdir(mode=0o700, parents=True, exist_ok=True)
        tty = Path(os.ttyname(fd)).name
        context = runtime / f"{tty}.context"
        with (runtime / f"{tty}.lock").open("a") as lock:
            lock_fd = lock.fileno()
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                print("tuicolors monitor already running in this terminal")
                return
            command = [sys.executable, str(executable), "_monitor", str(fd), str(lock_fd), str(directory), str(context)]
            subprocess.Popen(
                command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=fd,
                pass_fds=(fd, lock_fd), start_new_session=True,
            )
        print("Started tuicolors monitor in this terminal")
    finally:
        os.close(fd)


def run_monitor(fd, lock, directory, context):
    try:
        monitor(fd, directory, context)
    except (OSError, RuntimeError, ValueError) as exc:
        log_error(str(exc))
        return 1
    finally:
        os.close(fd)
        os.close(lock)
    return 0
