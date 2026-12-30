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
from tuicolors_state import SHELL_APPS, selected_state

POLL = 0.05
REPAINT_GRACE = 0.5
WORKING_DELAY = 0.2
NO_COLOR_WRITE = object()


def runtime_dir():
    return Path(os.environ.get("XDG_RUNTIME_DIR") or Path.home() / ".cache") / "tuicolors"


def shell_context(path, original_directory):
    # @implements s-tc0003
    # #im-ef159d24
    # @tested-by #ut-t6j9cv
    try:
        directory, shell, foreground, *extra, empty = path.read_text(
            encoding="utf-8",
        ).split("\0")
        if empty or len(extra) > 1 or (extra and extra[0] not in SHELL_APPS):
            raise ValueError("invalid shell context")
        os.kill(int(shell), 0)
    except (FileNotFoundError, ProcessLookupError, ValueError):
        return original_directory, None, None
    return (Path(directory).resolve(), shell, foreground, *extra)


def stamp(paths):
    return [file_stamp(path) for path in paths]


def log_error(message):
    try:
        with (runtime_dir() / "errors.log").open("a", encoding="utf-8") as output:
            output.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}\n")
    except OSError:
        print(f"tuicolors: {message}", file=sys.stderr)


class ColorTrack:
    def __init__(self, frames, paint, *, paused=False):
        frames = frames or [(None, None)]
        self.first = frames[0][0]
        self.animated = len(frames) > 1 or frames[0][1] is not None
        self.frames = cycle(frames)
        self.paint = paint
        self.next_frame = self.next_paint = 0.0
        if paused:
            self.freeze()

    def freeze(self):
        if self.animated:
            self.frames = cycle([(self.first, None)])
            self.next_frame = 0.0
            self.animated = False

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


class InputWatch:
    def __init__(self, terminal, fd):
        self.factory = getattr(terminal, "watch_input", None)
        self.fd = fd
        self.watcher = None
        self.armed = False

    def start(self):
        if not self.armed and self.factory is not None:
            self.armed = True
            self.watcher = self.factory(self.fd)

    def observed(self):
        return self.watcher is not None and self.watcher()

    def close(self):
        close = getattr(self.watcher, "close", None)
        self.watcher = None
        self.armed = False
        if close is not None:
            close()


class Repaint:
    # @implements s-tc0005
    # @implements s-tc0006
    # @implements s-tc0007
    # #im-2bc62d0e
    # @tested-by #ut-afrkf5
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
                log_error(f"terminal repaint failed: {error.strip() or f'exit status {status}'}")
                self.start = None
                return
        if self.deadline is not None and now >= self.deadline:
            self.deadline = None
            try:
                self.job = self.start()
            except OSError as exc:
                log_error(f"terminal repaint failed: {exc}")
                self.start = None


def monitor(fd, lock, original_directory, context, terminal):
    if not os.isatty(fd):
        raise RuntimeError("monitor requires an open TTY")
    hangup = select.poll()
    hangup.register(fd, select.POLLHUP | select.POLLERR)
    input_watch = InputWatch(terminal, fd)
    try:
        paint_terminal(fd, lock, original_directory, context, terminal, hangup, input_watch)
    finally:
        input_watch.close()


def paint_terminal(fd, lock, original_directory, context, terminal, hangup, input_watch):
    # @implements s-tc0002
    # @implements s-tc0009
    # @implements s-v5hc8q
    # @implements s-b9s6gf
    # @implements s-n3z8wd
    # @implements s-m8f5qj
    # @implements s-g5v7rn
    # @implements s-k7tc9x
    # @implements s-h2q6wp
    # @implements s-v4z8dt
    # @implements s-v3n8kp
    # @implements s-tc0012
    # @implements s-tc0053
    # @implements s-tc0101
    # @implements s-tc0102
    # @implements s-tc0123
    # @implements s-tc0170
    # #im-a562b0fe
    # @tested-by #ut-k7w4fn
    # @tested-by #ut-m7j9rb
    # @tested-by #ut-g3r8vc
    # @tested-by #ut-d5r8hq
    # @tested-by #ut-m9x6gr
    painters = {"bg": terminal.set_background, "font": terminal.set_foreground}
    start_repaint = getattr(terminal, "start_repaint", None)
    repaint = Repaint(
        (lambda: start_repaint(fd, lock)) if start_repaint is not None else None,
        lambda: os.fstat(fd).st_mtime_ns,
    )
    last_foreground = NO_COLOR_WRITE
    tracks = {}
    config = config_stamp = previous_inputs = plan = previous_error = None
    selection = None
    working_deadline = 0.0
    paused = False
    previous_command = observed_app = None
    next_title = 0.0
    title = None
    while not hangup.poll(0):
        try:
            directory, shell, foreground, *extra = shell_context(context, original_directory)
            shell_app = extra[0] if extra else "zsh"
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
            current_inputs = (command, shell, shell_app, foreground,
                              stamp(sorted(config.state_paths())))
            if current_inputs != previous_inputs:
                if command != previous_command:
                    observed_app = None
                app, state = selected_state(
                    config, shell=shell, shell_app=shell_app,
                    foreground=foreground, observed_app=observed_app,
                )
                if command and app != observed_app:
                    # An app can report completed while its enclosing shell command is still running.
                    observed_app = app if app not in SHELL_APPS and state != "completed" else None
                previous_command = command
                definitions = config.for_app(app)
                frames = {channel: definitions.color(state, channel=channel) or
                          definitions.color("completed", channel=channel) for channel in COLOR_CHANNELS}
                current = (directory, app, state, frames)
                if selection is None or selection[:3] != current[:3]:
                    working = state == "working" or state.startswith("working-")
                    working_deadline = time.monotonic() + WORKING_DELAY if working else 0.0
                selection = current
                previous_inputs = current_inputs
            previous_error = None
        except (OSError, ValueError, OverflowError) as exc:
            if selection != plan:
                selection = plan
                previous_inputs = None
            if str(exc) != previous_error:
                log_error(str(exc))
                previous_error = str(exc)

        now = time.monotonic()
        if input_watch.observed():
            input_watch.close()
            paused = True
            for track in tracks.values():
                track.freeze()

        if selection is not None and selection != plan:
            same_context = plan is not None and selection[:3] == plan[:3]
            if same_context or now >= working_deadline:
                if not same_context:
                    input_watch.close()
                    paused = False
                previous_frames = plan[3] if plan is not None else {}
                frames = selection[3]
                for channel, sequence in frames.items():
                    if same_context and sequence == previous_frames[channel]:
                        continue
                    if sequence is not None or previous_frames.get(channel) is not None:
                        tracks[channel] = ColorTrack(sequence, painters[channel], paused=paused)
                if any(track.animated for track in tracks.values()):
                    input_watch.start()
                else:
                    input_watch.close()
                plan = selection
                uses_title = any(TITLE.search(expression) for sequence in frames.values()
                                 for expression, _ in sequence or [] if expression is not None)
                next_title = 0.0

        pending_deadline = working_deadline if selection != plan else math.inf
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
            next_update = min(now + POLL, pending_deadline)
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
            time.sleep(max(0, min(POLL, pending_deadline - now)))


def start_monitor(executable, directory, adapter_name, terminal):
    # @implements s-tc0001
    # #im-fe90a685
    # @tested-by #ut-r3w8xd
    fd = terminal.open_current_terminal()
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
            launch_monitor(executable, fd, lock_fd, directory, context, adapter_name)
        print("Started tuicolors monitor in this terminal")
    finally:
        os.close(fd)


def launch_monitor(executable, fd, lock_fd, directory, context, adapter_name):
    # @implements s-tc0001
    # #im-de7c0e87
    # @tested-by #ut-f6p2nm
    command = [
        sys.executable, str(executable), "_monitor", f"--adapter={adapter_name}",
        str(fd), str(lock_fd), str(directory), str(context),
    ]
    return subprocess.Popen(
        command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=fd,
        pass_fds=(fd, lock_fd), start_new_session=True,
    )


def running_monitors(runtime):
    if not runtime.is_dir():
        return
    pattern = re.compile(
        rf"^\s*(\d+)\s+.+?/bin/tuicolors _monitor(?: --adapter=(\S+))? "
        rf"(\d+) (\d+) (/.*) ({re.escape(str(runtime))}/[^/]+\.context)$"
    )
    try:
        processes = subprocess.check_output(
            ["/bin/ps", "-ww", "-U", str(os.getuid()), "-o", "pid=,command="], text=True, timeout=5,
        )
    except subprocess.SubprocessError as exc:
        raise RuntimeError("could not list running monitors") from exc
    for line in processes.splitlines():
        if match := pattern.fullmatch(line):
            pid, adapter_name, tty_fd, lock_fd, directory, context = match.groups()
            yield int(pid), tty_fd, lock_fd, Path(directory), Path(context), adapter_name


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


def restart_monitor(executable, pid, old_tty_fd, old_lock_fd, directory, context,
                    adapter_name, terminal):
    # @implements s-tc0134
    # @implements s-tc0135
    # #im-a27ce8f3
    # @tested-by #ut-p5q7gb
    tty = terminal.terminal_path(context.stem)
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
        fd = terminal.open_terminal(tty)
        try:
            if not os.isatty(fd):
                raise RuntimeError("the terminal is no longer available")
            stop_monitor(pid, lock.fileno())
            return launch_monitor(executable, fd, lock.fileno(), directory, context, adapter_name)
        finally:
            os.close(fd)


def restart_monitors(executable, resolve_adapter):
    # @implements s-tc0133
    # @implements s-r9zc5f
    # @implements s-w6vg8m
    # #im-2eac4fc5
    # @tested-by #ut-x6g2vr
    failures = []
    started = {}
    for pid, tty_fd, lock_fd, directory, context, name in list(running_monitors(runtime_dir())):
        try:
            adapter = resolve_adapter(name)
            child = restart_monitor(executable, pid, tty_fd, lock_fd, directory, context, *adapter)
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


def run_monitor(fd, lock, directory, context, terminal):
    try:
        monitor(fd, lock, directory, context, terminal)
    except (OSError, RuntimeError, ValueError) as exc:
        log_error(str(exc))
        return 1
    finally:
        os.close(fd)
        os.close(lock)
    return 0
