"""Ghostty control sequences and macOS TTY access."""

import ctypes
from functools import cache
import os
from pathlib import Path
import platform
import select
import subprocess
import sys
import termios
from threading import Thread
import time


FOCUS_PROBE_SCRIPT = """
on run arguments
    if application "Ghostty" is not running then error number -128
    set targetTTY to item 1 of arguments
    with timeout of 1 second
        tell application "Ghostty"
            if not frontmost then error number -128
            set activePane to focused terminal of selected tab of front window
            if (tty of activePane) is not targetTTY then error number -128
        end tell
    end timeout
end run
"""

FOCUS_PROBE_TIMEOUT = 0.5
KEY_DOWN_WINDOW = 0.2
CG_COMBINED_SESSION_STATE = 0
CG_KEY_DOWN = 10


# @implements s-q3kd7n
# @tested-by #ut-dbsib8
# @tested-by #ut-j9w5pm
# @tested-by #ut-2167eh
# #im-49ea203f
def supports_platform(platform):
    return platform == "darwin"


def supports_current_terminal(platform, env):
    return supports_platform(platform) and env.get("TERM_PROGRAM", "").lower() == "ghostty"


def terminal_path(name):
    return Path("/dev") / name


def open_terminal(device):
    return os.open(device, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)


def open_current_terminal():
    # Open the actual device. /dev/tty is a process-relative alias and does
    # not identify a particular window after the monitor detaches.
    for stream in (0, 1, 2):
        try:
            os.tcgetpgrp(stream)
            device = os.ttyname(stream)
        except OSError:
            continue
        if device != "/dev/tty":
            break
    else:
        # All standard streams may be redirected. Ask for this process's
        # controlling terminal without walking the process tree.
        name = subprocess.check_output(
            ["/bin/ps", "-o", "tty=", "-p", str(os.getpid())], text=True
        ).strip()
        if not name or name in {"?", "??", "-"}:
            raise RuntimeError("tuicolors run requires an interactive terminal")
        device = terminal_path(name)

    fd = open_terminal(device)
    try:
        os.tcgetpgrp(fd)
    except OSError:
        os.close(fd)
        raise
    return fd


def _set_color(fd, code, color, *, index=None, suffix=b""):
    selector = f";{index}" if index is not None else ""
    if color:
        sequence = f"\033]{code}{selector};{color}\033\\"
    else:
        sequence = f"\033]{code + 100}{selector}\033\\"
    os.write(fd, sequence.encode("ascii") + suffix)


def set_background(fd, color):
    _set_color(fd, 11, color)


# @implements s-d9x2kb
# @implements s-a8m4fw
# @tested-by #ut-j4f8qs
# #im-b4812e7c
def set_palette_color(fd, index, color):
    _set_color(fd, 4, color, index=index)


# @implements s-e7yn9b
# @implements s-k5z4jc
# @implements s-r4b7mw
# @implements s-u5k3wh
# @tested-by #ut-n7k4ms
# @tested-by #ut-y9t3xf
# #im-7c18d349
CURSOR_SHAPES = {
    None: 0,
    "block": 2,
    "bar": 6,
    "underline": 4,
    "blinking block": 1,
    "blinking bar": 5,
    "blinking underline": 3,
}


def supports_cursor_shape(shape):
    return shape in CURSOR_SHAPES


def set_cursor_shape(fd, shape):
    if supports_cursor_shape(shape):
        os.write(fd, f"\033[{CURSOR_SHAPES[shape]} q".encode("ascii"))


# @implements s-fw6v2n
# @implements s-q8tr6c
# @implements s-bv26py
# @implements s-kd35qz
# @tested-by #ut-d3r9kv
# #im-6b09a372
def set_cursor_color(fd, color):
    _set_color(fd, 12, color)


# @implements s-q3kd7n
# @implements s-r6wb7a
# @tested-by #ut-t7h2vm
# #im-1f74e893
def title_from_response(response):
    start = response.find(b"\033]l")
    if start < 0:
        return None
    body = response[start + 3:]
    ends = [position for end in (b"\007", b"\033\\") if (position := body.find(end)) >= 0]
    if not ends:
        return None
    title = body[:min(ends)].decode("utf-8", "replace")
    return "".join(char for char in title if char.isprintable())[:256]


def get_title(fd):
    """Read Ghostty's OSC l response to CSI 21 t on the monitor's own TTY."""
    if select.select([fd], [], [], 0)[0]:
        raise RuntimeError("terminal input is pending; skipped the title query")
    original = termios.tcgetattr(fd)
    mode = original.copy()
    mode[3] &= ~(termios.ICANON | termios.ECHO | termios.ECHONL)
    query_mode = None
    try:
        if mode != original:
            mode[6] = original[6].copy()
            mode[6][termios.VMIN] = 1
            mode[6][termios.VTIME] = 0
            termios.tcsetattr(fd, termios.TCSANOW, mode)
            query_mode = termios.tcgetattr(fd)
        os.write(fd, b"\033[21t")
        deadline = time.monotonic() + 0.25
        response = bytearray()
        while len(response) < 2048:
            timeout = max(0, deadline - time.monotonic())
            if not timeout or not select.select([fd], [], [], timeout)[0]:
                break
            try:
                data = os.read(fd, 1)
            except BlockingIOError:
                continue
            if not data:
                break
            response.extend(data)
            title = title_from_response(response)
            if title is not None:
                return title
        raise RuntimeError("Ghostty did not report its title; set title-report = true")
    finally:
        if query_mode is not None and termios.tcgetattr(fd) == query_mode:
            termios.tcsetattr(fd, termios.TCSANOW, original)


# @implements s-n5jx2q
# @implements s-b5cp9f
# @implements s-j7h5fw
# @tested-by #ut-w8z5qd
# @tested-by #ut-w7h2qd
# #im-0ef61bd4
TITLE_OVERRIDE_SCRIPT = """
on run arguments
    if application "Ghostty" is not running then return false
    set targetTTY to item 1 of arguments
    set previousTitle to item 2 of arguments
    set newTitle to item 3 of arguments
    tell application "Ghostty"
        considering case
            set matchingPanes to every terminal whose tty is targetTTY
            if (count of matchingPanes) is not 1 then return false
            set targetPane to item 1 of matchingPanes
            if name override of targetPane is not previousTitle then return false
            set name override of targetPane to newTitle
            return true
        end considering
    end tell
end run
"""


def apple_events_available():
    # This release can crash Ghostty in _AppleEventsLookupApplicationPort.
    return platform.mac_ver()[0] != "26.5.2"


def set_title(fd, value, previous):
    if not apple_events_available():
        return False
    arguments = [
        "/usr/bin/osascript", "-e", TITLE_OVERRIDE_SCRIPT, "--",
        os.ttyname(fd), previous or "", value or "",
    ]
    try:
        result = subprocess.run(
            arguments, stdin=subprocess.DEVNULL, capture_output=True,
            check=True, text=True, timeout=1.0,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("Ghostty title override timed out") from None
    except subprocess.CalledProcessError:
        raise RuntimeError("Ghostty did not accept the title override") from None
    return result.stdout.strip() == "true"


# @implements s-x5sb4p
# @implements s-y9c3xm
# @tested-by #ut-ppomru
# #im-492bfd26
def set_foreground(fd, color):
    # Ghostty rebuilds its text cells when restoring reverse video, even if
    # the mode is unchanged. The save takes over the mode's saved value.
    _set_color(fd, 10, color, suffix=b"\033[?5s\033[?5r")


# @implements s-f5nd9t
# @implements s-j9x4wp
# @implements s-x6r2fh
# @tested-by #ut-v6c5t7
# @tested-by #ut-f4t7xk
# #im-c8b4e7f3
def watch_input(fd):
    if not supports_platform(sys.platform):
        return None
    try:
        count = key_down_counter()
        if apple_events_available():
            return InputWatch(os.ttyname(fd), count)
        return PtyInputWatch(fd, count)
    except (AttributeError, OSError):
        return None


# @implements s-w6pd4m
# @tested-by #ut-p3y7b4
# #im-a309c7b4
@cache
def key_down_counter():
    core_graphics = ctypes.CDLL(
        "/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics"
    )
    count = core_graphics.CGEventSourceCounterForEventType
    count.argtypes = (ctypes.c_int32, ctypes.c_uint32)
    count.restype = ctypes.c_uint32
    return lambda: count(CG_COMBINED_SESSION_STATE, CG_KEY_DOWN)


# @implements s-c5x2vn
# @implements s-w6pd4m
# @implements s-4n8v6c
# @implements s-t5n8zk
# @implements s-b9j4pc
# @implements s-v6c2nh
# @implements s-h8rz3k
# @tested-by #ut-q7w3j9
# @tested-by #ut-r5n8v2
# @tested-by #ut-h8n5q3
# @tested-by #ut-h3k6g8
# @tested-by #ut-n4p5d2
# #im-ac4b9d03
class InputWatch:
    def __init__(self, device, count):
        self.device = device
        self.count = count
        self.previous = count()
        self.job = None
        self.deadline = 0
        self.expired = False
        self.pending = False

    def __call__(self):
        if self.count is None:
            return False
        count = self.count()
        changed = count != self.previous
        self.previous = count
        if self.job is not None:
            status = self.job.poll()
            if status is None:
                self.pending |= changed
                if not self.expired and time.monotonic() >= self.deadline:
                    self.expired = True
                    self.kill_probe()
                return False
            self.job = None
            pending, self.pending = self.pending, False
            if status == 0 and not self.expired:
                return True
            changed |= pending and not self.expired
        if changed:
            self.start_probe()
        return False

    def start_probe(self):
        try:
            self.job = subprocess.Popen(
                ["/usr/bin/osascript", "-e", FOCUS_PROBE_SCRIPT, self.device],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError:
            self.count = None
            return
        self.deadline = time.monotonic() + FOCUS_PROBE_TIMEOUT
        self.expired = False

    def kill_probe(self):
        try:
            self.job.kill()
        except OSError:
            pass

    def close(self):
        self.count = None
        if self.job is not None:
            if self.job.poll() is None:
                self.kill_probe()
                try:
                    self.job.wait(timeout=0)
                except subprocess.TimeoutExpired:
                    Thread(target=self.job.wait, daemon=True).start()
                except OSError:
                    pass
            self.job = None


# @implements s-j9x4wp
# @tested-by #ut-c3y8vw
# #im-54bc87a1
class PtyInputWatch:
    def __init__(self, fd, count):
        self.fd = fd
        self.count = count
        self.previous = count()
        self.last_read, self.was_readable = self.terminal_activity()
        self.key_deadline = None

    def terminal_activity(self):
        readable = bool(select.select([self.fd], [], [], 0)[0])
        # devfs updates the slave's read timestamp even when the foreground
        # app drains its input queue before the monitor next polls it.
        return os.fstat(self.fd).st_atime_ns, readable

    def __call__(self):
        try:
            last_read, readable = self.terminal_activity()
        except OSError:
            return False

        count = self.count()
        now = time.monotonic()
        if count != self.previous:
            self.key_deadline = now + KEY_DOWN_WINDOW
        self.previous = count

        activity = last_read != self.last_read or (readable and not self.was_readable)
        self.last_read, self.was_readable = last_read, readable
        if self.key_deadline is None:
            return False
        if now > self.key_deadline:
            self.key_deadline = None
            return False
        if activity:
            self.key_deadline = None
        return activity
