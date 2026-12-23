"""Ghostty control sequences and macOS TTY access."""

import os
import select
import subprocess
import termios
import time


REPAINT_SCRIPT = """
on run arguments
    if application "Ghostty" is not running then return
    set targetTTY to item 1 of arguments
    with timeout of 2 seconds
        tell application "Ghostty"
            set matches to every terminal whose tty is targetTTY
            if (count of matches) is 0 then return
            set pane to item 1 of matches
            perform action "increase_font_size:1" on pane
            delay 0.15
            perform action "decrease_font_size:1" on pane
        end tell
    end timeout
end run
"""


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
        device = f"/dev/{name}"

    fd = os.open(device, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        os.tcgetpgrp(fd)
    except OSError:
        os.close(fd)
        raise
    return fd


def _set_color(fd, code, color):
    sequence = f"\033]{code};{color}\033\\" if color else f"\033]{code + 100}\033\\"
    os.write(fd, sequence.encode("ascii"))


def set_background(fd, color):
    _set_color(fd, 11, color)


def set_foreground(fd, color):
    _set_color(fd, 10, color)


def start_repaint(fd, lock):
    # Keep terminal ownership through the font-size restore, including during restart.
    return subprocess.Popen(
        ["/usr/bin/osascript", "-e", REPAINT_SCRIPT, os.ttyname(fd)],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        pass_fds=(lock,), text=True,
    )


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
