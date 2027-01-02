"""Watch the current shell directory and paint the monitor's retained terminal."""

from bisect import bisect_right
import fcntl
from itertools import accumulate, cycle
import math
import os
from pathlib import Path
import re
import select
import signal
import subprocess
import sys
import time

from tuicolors_colors import (
    COLOR_CHANNELS, TITLE, ColorWindow, color_expressions, resolve,
)
from tuicolors_config import Config, config_sources
from tuicolors_files import file_stamp
from tuicolors_state import SHELL_APPS, selected_state
from tuicolors_visuals import ANSI_PALETTE_NAMES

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
    # @implements s-k8p4vb
    # @implements s-c2u9mz
    # @implements s-h8k2vq
    # @implements s-b9j3xm
    # @tested-by #ut-c2w7bx
    # @tested-by #ut-z8f6np
    # @tested-by #ut-g7m3zs
    # @tested-by #ut-v5h9mq
    # #im-d62a1fe3
    @staticmethod
    def frame_at(frames, elapsed):
        ends = tuple(accumulate(duration or math.inf for _, duration in frames))
        period = ends[-1]
        if math.isfinite(period):
            elapsed %= period
        start = 0.0
        for (expression, _), end in zip(frames, ends):
            if elapsed < end:
                remaining = end - elapsed
                if isinstance(expression, ColorWindow):
                    expression, child_remaining = ColorTrack.frame_at(
                        expression.frames, elapsed - start,
                    )
                    remaining = min(remaining, child_remaining)
                return expression, remaining
            start = end

    @staticmethod
    def is_animated(frames):
        if not frames:
            return False
        expression, duration = frames[0]
        return isinstance(expression, ColorWindow) or (
            duration != math.inf and (len(frames) > 1 or duration is not None)
        )

    def __init__(self, frames, paint):
        frames = frames or [(None, None)]
        self.window = frames if any(
            isinstance(expression, ColorWindow) for expression, _ in frames
        ) else None
        self.window_started = None
        self.frames = cycle(frames) if self.window is None else None
        self.expression = NO_COLOR_WRITE
        self.paint = paint
        self.next_frame = self.next_paint = 0.0

    def update(self, fd, now, directory, title, *, write_default=True):
        written = NO_COLOR_WRITE
        if now >= self.next_frame:
            if self.window is None:
                self.expression, duration = next(self.frames)
                self.next_paint = 0.0
            else:
                if self.window_started is None:
                    self.window_started = now
                expression, duration = self.frame_at(
                    self.window, now - self.window_started,
                )
                if expression != self.expression:
                    self.expression = expression
                    self.next_paint = 0.0
            self.next_frame = max(
                now + (duration or math.inf), math.nextafter(now, math.inf),
            )
        if now >= self.next_paint:
            color = resolve(self.expression, directory.name, title) if self.expression else None
            if color is None and not write_default:
                self.next_paint = math.inf
                return self.next_frame, written
            try:
                self.paint(fd, color)
            except BlockingIOError:
                self.next_paint = now + POLL
            else:
                written = color
                self.next_paint = now + 0.75 if color is not None else math.inf
        return min(self.next_frame, self.next_paint), written


class StateVisuals:
    # @implements s-tm2m8j
    # @implements s-j7p2kw
    # @implements s-w7a9kx
    # @implements s-c7y2ph
    # @tested-by #ut-v7c4kl
    # @tested-by #ut-j8k6pf
    # @tested-by #ut-p9z3mh
    # #im-b5139f2a
    def __init__(self, terminal, fd):
        self.fd = fd
        self.painters = {
            "cursor.shape": getattr(terminal, "set_cursor_shape", None),
            "wallpaper": getattr(terminal, "set_wallpaper", None),
            "shader": getattr(terminal, "set_shader", None),
        }
        self.supports_cursor_shape = getattr(
            terminal, "supports_cursor_shape", lambda shape: True,
        )
        self.paint_title = getattr(terminal, "set_title", None)
        self.selection = {}
        self.pending = {}
        self.applied = {}
        self.title_override = None
        self.title_error = None

    def select(self, settings):
        for field, paint in self.painters.items():
            value = settings.get(field)
            if value == self.selection.get(field):
                continue
            self.selection[field] = value
            available = paint is not None
            if available and field == "cursor.shape" and value is not None:
                available = self.supports_cursor_shape(value)
            if paint is not None:
                self.pending[field] = value if available else None
            if (field == "cursor.shape" and not available
                    and value is not None):
                log_error(f"{field} is unavailable in this terminal: {value}")

    def update(self, *, retry=True):
        wrote = False
        for field, value in tuple(self.pending.items()):
            if self.applied.get(field) != value:
                try:
                    self.painters[field](self.fd, value)
                except (OSError, RuntimeError) as exc:
                    if retry and isinstance(exc, BlockingIOError):
                        continue
                    log_error(f"could not update {field}: {exc}")
                else:
                    self.applied[field] = value
                    wrote = True
            del self.pending[field]
        return wrote

    # @implements s-tm2m8p
    # @implements s-tm2m8q
    # @tested-by #ut-w9c6vs
    # #im-a92f53f2
    def update_title(self, value):
        if self.paint_title is None or value == self.title_override:
            return
        try:
            applied = self.paint_title(self.fd, value, self.title_override)
        except (OSError, RuntimeError) as exc:
            reason = str(exc)
            if reason != self.title_error:
                log_error(f"could not update title: {reason}")
                self.title_error = reason
        else:
            self.title_error = None
            if applied or value is None:
                self.title_override = value

    # @implements s-p3qx7m
    # @tested-by #ut-c4sz7a
    # #im-3c785adc
    def restore(self, managed_colors):
        for channel, paint in managed_colors.items():
            try:
                paint(self.fd, None)
            except (OSError, RuntimeError) as exc:
                log_error(f"could not restore {channel}: {exc}")
        self.pending = dict.fromkeys(self.applied)
        self.update(retry=False)
        self.update_title(None)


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


def monitor(fd, lock, original_directory, context, terminal, *,
            stop_requested=lambda: False):
    if not os.isatty(fd):
        raise RuntimeError("monitor requires an open TTY")
    hangup = select.poll()
    hangup.register(fd, select.POLLHUP | select.POLLERR)
    input_watch = InputWatch(terminal, fd)
    try:
        paint_terminal(fd, lock, original_directory, context, terminal,
                       hangup, input_watch, stop_requested=stop_requested)
    finally:
        input_watch.close()


def activity_state(idle_anchor, idle_timeouts, last_activity, now):
    deadlines = tuple(last_activity + seconds for seconds in idle_timeouts)
    levels_elapsed = bisect_right(deadlines, now)
    if levels_elapsed:
        index = levels_elapsed - 1
        suffix = f"idle-{index}" if index else "idle"
        state = f"{idle_anchor}-{suffix}"
    else:
        state = idle_anchor
    deadline = (deadlines[levels_elapsed]
                if levels_elapsed < len(deadlines) else math.inf)
    return state, deadline


def paint_terminal(fd, lock, original_directory, context, terminal, hangup,
                   input_watch, *, stop_requested=lambda: False):
    # @implements s-tc0002
    # @implements s-tc0009
    # @implements s-y4r6nh
    # @implements s-v5hc8q
    # @implements s-p5j9kh
    # @implements s-h4g9vf
    # @implements s-t8q2nc
    # @implements s-g7k2vn
    # @implements s-z4x7wk
    # @implements s-v8r9jw
    # @implements s-n5p9ks
    # @implements s-r9d6bc
    # @implements s-b7t2pm
    # @implements s-w9q4ga
    # @implements s-m8j7kz
    # @implements s-e3w9tx
    # @implements s-a1g9jr
    # @implements s-d2b7cz
    # @implements s-n7x8qj
    # @implements s-z5n7gf
    # @implements s-m8f5qj
    # @implements s-c8q3yr
    # @implements s-k7tc9x
    # @implements s-t3q8rk
    # @implements s-v4z8dt
    # @implements s-v3n8kp
    # @implements s-tc0012
    # @implements s-tc0053
    # @implements s-tc0101
    # @implements s-tc0102
    # @implements s-h2v8pw
    # @implements s-k9f2wa
    # @implements s-n4j7vm
    # @implements s-w6c3td
    # @implements s-tc0123
    # @implements s-e5v7kw
    # @implements s-t7w3vx
    # @implements s-t4a5jz
    # @implements s-h8y2zc
    # @implements s-y2h8kd
    # @implements s-rq73cv
    # @implements s-mb82nf
    # @implements s-ff63zd
    # @implements s-jt95ek
    # @implements s-yj97pf
    # @implements s-tk24dz
    # @implements s-hm56qw
    # @implements s-wm39gt
    # @implements s-p7k9qa
    # @implements s-w8r3cf
    # @implements s-n2j8tx
    # @implements s-m6x2sk
    # @implements s-y3z7mc
    # @implements s-q5r8ny
    # @implements s-tm2m8j
    # @implements s-v3y9wk
    # @implements s-tm2m8n
    # @implements s-tm2m8q
    # @implements s-n6z4cp
    # @implements s-c7k2ws
    # @implements s-k7n3vw
    # @implements s-p6x9hj
    # #im-a562b0fe
    # @tested-by #ut-k7w4fn
    # @tested-by #ut-m7j9rb
    # @tested-by #ut-g3r8vc
    # @tested-by #ut-d5r8hq
    # @tested-by #ut-m9x6gr
    # @tested-by #ut-5rg7yc
    # @tested-by #ut-r8x6yz
    # @tested-by #ut-k7r5ht
    # @tested-by #ut-c4b6nm
    # @tested-by #ut-s6n2hp
    # @tested-by #ut-a4cm6d
    # @tested-by #ut-h6b2pq
    # @tested-by #ut-u8z5df
    # @tested-by #ut-r7p6zc
    # @tested-by #ut-b4q8kt
    # @tested-by #ut-j6b9fz
    # @tested-by #ut-h4d8xj
    # @tested-by #ut-v9c4kp
    # @tested-by #ut-g3s7kx
    # @tested-by #ut-z6x4pf
    # @tested-by #ut-r9x3km
    # @tested-by #ut-k4rx2q
    # @tested-by #ut-w6vq8z
    painters = {"bg": terminal.set_background, "font": terminal.set_foreground}
    optional_painters = {
        channel: paint
        for channel, method in (
            ("cursor.colors.bg", "set_cursor_color"),
            ("cursor.colors.font", "set_cursor_font"),
            ("selection.colors.bg", "set_selection_background"),
            ("selection.colors.font", "set_selection_foreground"),
        )
        if (paint := getattr(terminal, method, None)) is not None
    }
    set_palette_color = getattr(terminal, "set_palette_color", None)
    palette_painters = {}
    if set_palette_color is not None:
        palette_painters = {
            f"palette.{name}": lambda fd, color, index=index: set_palette_color(
                fd, index, color,
            )
            for index, name in enumerate(ANSI_PALETTE_NAMES)
        }
    optional_painters.update(palette_painters)
    painters.update(optional_painters)
    visuals = StateVisuals(terminal, fd)
    start_repaint = getattr(terminal, "start_repaint", None)
    repaint = Repaint(
        (lambda: start_repaint(fd, lock)) if start_repaint is not None else None,
        lambda: os.fstat(fd).st_mtime_ns,
    )
    last_foreground = NO_COLOR_WRITE
    managed_colors = {}
    tracks = {}
    config = config_stamp = previous_inputs = plan = previous_error = None
    selection = None
    base_context = None
    working_deadline = 0.0
    last_activity = 0.0
    interacted = False
    previous_command = observed_app = None
    previous_state_stamp = None
    next_title = 0.0
    title = None
    title_rule = None
    while not stop_requested() and not hangup.poll(0):
        now = time.monotonic()
        idle_deadline = math.inf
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
            context_stamp = stamp([context])[0] if shell and foreground else None
            command = (
                (directory, shell, foreground, context_stamp)
                if context_stamp is not None else None
            )
            state_stamp = stamp(sorted(config.state_paths()))
            current_inputs = (command, shell, shell_app, foreground, state_stamp)
            refresh = current_inputs != previous_inputs
            if refresh:
                if command != previous_command:
                    observed_app = None
                app, state = selected_state(
                    config, shell=shell, shell_app=shell_app,
                    foreground=foreground, observed_app=observed_app,
                    foreground_since_ns=(
                        context_stamp[-1] if context_stamp is not None else None
                    ),
                    prune=state_stamp != previous_state_stamp,
                )
                previous_state_stamp = state_stamp
                if command and app != observed_app:
                    # An app can report completed while its enclosing shell command is still running.
                    observed_app = (
                        app if app not in SHELL_APPS
                        and state not in {"completed", "launched"} else None
                    )
                previous_command = command
                current_base = (directory, app, state)
                if current_base != base_context:
                    if base_context is not None:
                        input_watch.close()
                    input_watch.start()
                    base_context = current_base
                    last_activity = now
                    interacted = False
                    working = state == "working" or state.startswith("working-")
                    working_deadline = now + WORKING_DELAY if working else 0.0

            observed = input_watch.observed()
            first_input = observed and not interacted
            if observed:
                last_activity = now
                interacted = True
            idle_anchor = f"{state}-interacted" if interacted else state
            if refresh or first_input:
                idle_definitions = config.for_app(app, state=idle_anchor)
                idle_timeouts = idle_definitions.idle_timeouts_for(
                    idle_anchor, fallback=not interacted,
                )
            effective, idle_deadline = activity_state(
                idle_anchor, idle_timeouts, last_activity, now,
            )
            if refresh or selection is None or effective != selection[5]:
                definitions = (
                    idle_definitions if effective == idle_anchor
                    else config.for_app(app, state=effective)
                )
                fallback = effective == state
                frames = {
                    channel: definitions.color(
                        effective, channel=channel, fallback=fallback,
                    ) or (definitions.color("completed", channel=channel)
                          if fallback else None)
                    for channel in COLOR_CHANNELS
                }
                read_visuals = getattr(definitions, "visuals", None)
                settings = (
                    read_visuals(effective, fallback=fallback)
                    if read_visuals else {}
                )
                for channel in optional_painters:
                    if channel in palette_painters:
                        frames[channel] = (settings.get(f"{channel}.font")
                                           or settings.get(f"{channel}.bg"))
                    else:
                        frames[channel] = settings.get(channel)
                selection = (*base_context, frames, settings, effective)
                previous_inputs = current_inputs
            previous_error = None
        except (OSError, ValueError, OverflowError) as exc:
            selection = plan
            previous_inputs = None
            idle_deadline = math.inf
            if str(exc) != previous_error:
                log_error(str(exc))
                previous_error = str(exc)

        if selection is not None and selection != plan:
            same_context = plan is not None and selection[:3] == plan[:3]
            if same_context or now >= working_deadline:
                previous_frames = plan[3] if plan is not None else {}
                frames = selection[3]
                same_state = same_context and selection[5] == plan[5]
                reset_animations = same_state and any(
                    sequence != previous_frames[channel]
                    and (ColorTrack.is_animated(sequence) or
                         ColorTrack.is_animated(previous_frames[channel]))
                    for channel, sequence in frames.items()
                )
                for channel, sequence in frames.items():
                    if (same_context and sequence == previous_frames[channel]
                            and not (reset_animations
                                     and ColorTrack.is_animated(sequence))):
                        continue
                    managed = channel in managed_colors
                    if (channel in optional_painters and sequence is None
                            and not managed):
                        tracks.pop(channel, None)
                        continue
                    if (sequence is not None or managed
                            or previous_frames.get(channel) is not None):
                        tracks[channel] = ColorTrack(sequence, painters[channel])
                update_visuals = not same_context or selection[3:5] != plan[3:5]
                plan = selection
                if update_visuals:
                    visuals.select(plan[4])
                    title_rule = (plan[4].get("title")
                                  if visuals.paint_title is not None else None)
                    if title_rule is None:
                        visuals.update_title(None)
                    uses_title = title_rule is not None or any(
                        TITLE.search(expression) for sequence in frames.values()
                        for expression in color_expressions(sequence or ())
                        if expression is not None
                    )
                    next_title = 0.0

        pending_deadline = min(
            idle_deadline, working_deadline if selection != plan else math.inf,
        )
        if plan is not None:
            repaint.observe_output()
            wrote = visuals.update()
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
                if title_rule is not None and title is not None:
                    new_title = title_rule.apply(
                        title, app=plan[1], directory=str(plan[0].absolute()),
                    )
                    visuals.update_title((new_title or None)
                                         if new_title != title else None)
                next_title = now + 2
                now = time.monotonic()
            next_update = min(now + POLL, pending_deadline)
            foreground_changed = False
            for channel, track in tracks.items():
                write_default = (channel not in palette_painters
                                 or channel in managed_colors)
                next_track, written = track.update(
                    fd, now, plan[0], title, write_default=write_default,
                )
                next_update = min(next_update, next_track)
                if written is not NO_COLOR_WRITE:
                    wrote = True
                    if channel in optional_painters:
                        if written is None:
                            managed_colors.pop(channel, None)
                        else:
                            managed_colors[channel] = painters[channel]
                    if channel == "font" and written != last_foreground:
                        last_foreground = written
                        foreground_changed = True
            repaint.update(now, changed=foreground_changed, wrote=wrote)
            time.sleep(max(0, next_update - now))
        else:
            time.sleep(max(0, min(POLL, pending_deadline - now)))
    if stop_requested():
        visuals.restore(managed_colors)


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
    # @implements s-p3qx7m
    # @tested-by #ut-p4t9sm
    # #im-18a5a701
    stopping = False

    def request_stop(signum, frame):
        nonlocal stopping
        stopping = True

    previous_handler = signal.signal(signal.SIGTERM, request_stop)
    try:
        monitor(fd, lock, directory, context, terminal,
                stop_requested=lambda: stopping)
    except (OSError, RuntimeError, ValueError) as exc:
        log_error(str(exc))
        return 1
    finally:
        os.close(fd)
        os.close(lock)
        signal.signal(signal.SIGTERM, previous_handler)
    return 0
