"""Watch the current shell directory and paint the monitor's retained terminal."""

import fcntl
from itertools import cycle
import math
import os
from pathlib import Path
import re
import select
import signal
import subprocess
import sys
import time

from tuicolors_colors import COLOR_CHANNELS, TITLE, resolve
from tuicolors_config import Config, config_sources
from tuicolors_files import file_stamp
from tuicolors_state import selected_state

POLL = 0.05
REPAINT_GRACE = 0.5
NO_COLOR_WRITE = object()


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
    return [file_stamp(path) for path in paths]


def log_error(message):
    try:
        with (runtime_dir() / "errors.log").open("a", encoding="utf-8") as output:
            output.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}\n")
    except OSError:
        print(f"tuicolors: {message}", file=sys.stderr)


class ColorTrack:
    def __init__(self, frames, paint):
        self.frames = cycle(frames or [(None, None)])
        self.paint = paint
        self.next_frame = self.next_paint = 0.0

    def update(self, fd, now, directory, title):
        written = NO_COLOR_WRITE
        if now >= self.next_frame:
            self.expression, duration = next(self.frames)
            self.next_frame = now + (duration or math.inf)
            self.next_paint = 0.0
        if now >= self.next_paint:
            color = resolve(self.expression, directory.name, title) if self.expression else None
            try:
                self.paint(fd, color)
            except BlockingIOError:
                self.next_paint = now + POLL
            else:
                written = color
                self.next_paint = now + 0.75 if color is not None else math.inf
        return min(self.next_frame, self.next_paint), written


class Repaint:
    def __init__(self, start, output_stamp):
        self.start = start
        self.output_stamp = output_stamp
        self.deadline = None
        self.last_output = None
        self.job = None

    def observe_output(self):
        if self.deadline is not None and self.output_stamp() != self.last_output:
            self.deadline = None

    def update(self, now, *, changed, wrote):
        if self.start is None:
            return
        if changed and self.deadline is None:
            self.deadline = now + REPAINT_GRACE
        if self.deadline is not None and wrote:
            self.last_output = self.output_stamp()
        if self.job is not None:
            status = self.job.poll()
            if status is None:
                return
            _, error = self.job.communicate()
            self.job = None
            if status:
                log_error(f"Ghostty repaint failed: {error.strip() or f'exit status {status}'}")
                self.start = None
                return
        if self.deadline is not None and now >= self.deadline:
            self.deadline = None
            try:
                self.job = self.start()
            except OSError as exc:
                log_error(f"Ghostty repaint failed: {exc}")
                self.start = None


def monitor(fd, lock, original_directory, context):
    terminal = adapter()
    if not os.isatty(fd):
        raise RuntimeError("monitor requires an open TTY")
    hangup = select.poll()
    hangup.register(fd, select.POLLHUP | select.POLLERR)
    painters = {"bg": terminal.set_background, "font": terminal.set_foreground}
    repaint = Repaint(lambda: terminal.start_repaint(fd, lock), lambda: os.fstat(fd).st_mtime_ns)
    last_foreground = NO_COLOR_WRITE
    tracks = {}
    config = config_stamp = previous_inputs = plan = previous_error = None
    previous_command = observed_app = None
    next_title = 0.0
    title = None
    while not hangup.poll(0):
        try:
            directory, shell, foreground = shell_context(context, original_directory)
            same_directory = config is not None and directory == config.directory
            source_stamp = stamp(config.sources if same_directory else config_sources(directory))
            current_stamp = source_stamp + (stamp(sorted(config.themes.stamps)) if same_directory else [])
            if current_stamp != config_stamp:
                updated = Config(directory)
                updated.state_paths()
                config = updated
                config_stamp = source_stamp + sorted(config.themes.stamps.values())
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
                frames = {channel: definitions.color(state, channel=channel) or
                          definitions.color("completed", channel=channel) for channel in COLOR_CHANNELS}
                current = (directory, app, state, frames)
                if plan != current:
                    previous_frames = plan[3] if plan else {}
                    same_state = plan is not None and plan[:3] == current[:3]
                    for channel, sequence in frames.items():
                        if same_state and sequence == previous_frames[channel]:
                            continue
                        if sequence is not None or previous_frames.get(channel) is not None:
                            tracks[channel] = ColorTrack(sequence, painters[channel])
                    plan = current
                    uses_title = any(TITLE.search(expression) for sequence in frames.values()
                                     for expression, _ in sequence or [] if expression is not None)
                    next_title = 0.0
                previous_inputs = current_inputs
            previous_error = None
        except (OSError, ValueError, OverflowError) as exc:
            if str(exc) != previous_error:
                log_error(str(exc))
                previous_error = str(exc)

        now = time.monotonic()
        if plan is not None:
            repaint.observe_output()
            wrote = False
            if uses_title and now >= next_title:
                wrote = True
                try:
                    reported = terminal.get_title(fd)
                except (OSError, RuntimeError) as exc:
                    if next_title == 0 or title:
                        log_error(str(exc))
                    reported = None
                if reported != title:
                    title = reported
                    for track in tracks.values():
                        track.next_paint = 0.0
                next_title = now + 2
                now = time.monotonic()
            next_update = now + POLL
            foreground_changed = False
            for channel, track in tracks.items():
                next_track, written = track.update(fd, now, plan[0], title)
                next_update = min(next_update, next_track)
                if written is not NO_COLOR_WRITE:
                    wrote = True
                    if channel == "font" and written != last_foreground:
                        last_foreground = written
                        foreground_changed = True
            repaint.update(now, changed=foreground_changed, wrote=wrote)
            time.sleep(max(0, next_update - now))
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
            launch_monitor(executable, fd, lock_fd, directory, context)
        print("Started tuicolors monitor in this terminal")
    finally:
        os.close(fd)


def launch_monitor(executable, fd, lock_fd, directory, context):
    command = [sys.executable, str(executable), "_monitor", str(fd), str(lock_fd), str(directory), str(context)]
    return subprocess.Popen(
        command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=fd,
        pass_fds=(fd, lock_fd), start_new_session=True, env={**os.environ, "TERM_PROGRAM": "ghostty"},
    )


def running_monitors(runtime):
    if not runtime.is_dir():
        return
    pattern = re.compile(
        rf"^\s*(\d+)\s+.+?/bin/tuicolors _monitor (\d+) (\d+) (/.*) "
        rf"({re.escape(str(runtime))}/tty[A-Za-z0-9]+\.context)$"
    )
    try:
        processes = subprocess.check_output(
            ["/bin/ps", "-ww", "-U", str(os.getuid()), "-o", "pid=,command="], text=True, timeout=5,
        )
    except subprocess.SubprocessError as exc:
        raise RuntimeError("could not list running monitors") from exc
    for line in processes.splitlines():
        if match := pattern.fullmatch(line):
            pid, tty_fd, lock_fd, directory, context = match.groups()
            yield int(pid), tty_fd, lock_fd, Path(directory), Path(context)


def monitor_has_files(pid, tty_fd, lock_fd, tty, lock):
    result = subprocess.run(
        ["/usr/sbin/lsof", "-a", "-p", str(pid), "-d", f"{tty_fd},{lock_fd}", "-Ffn"],
        capture_output=True, text=True, timeout=3,
    )
    files = {}
    descriptor = None
    for line in result.stdout.splitlines():
        if line.startswith("f"):
            descriptor = line[1:]
        elif line.startswith("n") and descriptor is not None:
            files[descriptor] = Path(line[1:]).resolve()
    return result.returncode == 0 and files.get(tty_fd) == tty.resolve() and files.get(lock_fd) == lock.resolve()


def stop_monitor(pid, lock_fd):
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    deadline = time.monotonic() + 3
    while True:
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return
        except BlockingIOError:
            if time.monotonic() >= deadline:
                raise RuntimeError("the old monitor did not release its lock")
            time.sleep(POLL)


def restart_monitor(executable, pid, old_tty_fd, old_lock_fd, directory, context):
    tty = Path("/dev") / context.stem
    lock_path = context.with_suffix(".lock")
    with lock_path.open("rb") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            pass
        else:
            return None
        if not monitor_has_files(pid, old_tty_fd, old_lock_fd, tty, lock_path):
            raise RuntimeError("the monitor no longer has the expected terminal and lock open")
        fd = os.open(tty, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        try:
            if not os.isatty(fd):
                raise RuntimeError("the terminal is no longer available")
            stop_monitor(pid, lock.fileno())
            return launch_monitor(executable, fd, lock.fileno(), directory, context)
        finally:
            os.close(fd)


def restart_monitors(executable):
    if sys.platform != "darwin":
        raise RuntimeError("monitor restart is only supported on macOS")
    failures = []
    started = {}
    for pid, tty_fd, lock_fd, directory, context in list(running_monitors(runtime_dir())):
        try:
            child = restart_monitor(executable, pid, tty_fd, lock_fd, directory, context)
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            failures.append(f"{context.stem}: {exc}")
            continue
        if child is not None:
            started[context.stem] = child
    for tty, child in started.items():
        try:
            code = child.wait(timeout=0.15)
        except subprocess.TimeoutExpired:
            print(f"Restarted tuicolors monitor on {tty} (PID {child.pid})")
        else:
            failures.append(f"{tty}: the new monitor exited with status {code}")
    if failures:
        raise RuntimeError("\n".join(failures))
    if not started:
        print("No tuicolors monitors running")


def run_monitor(fd, lock, directory, context):
    try:
        monitor(fd, lock, directory, context)
    except (OSError, RuntimeError, ValueError) as exc:
        log_error(str(exc))
        return 1
    finally:
        os.close(fd)
        os.close(lock)
    return 0
