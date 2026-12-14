"""Ghostty OSC adapter for the wrapper's inherited macOS terminal handle."""

import os
import select
import termios
import time
import tty


name = "Ghostty on macOS"


def set_background(fd, color):
    """Send OSC 11 to set a color or OSC 111 to reset the terminal background."""
    sequence = f"\033]11;{color}\033\\" if color else "\033]111\033\\"
    try:
        os.write(fd, sequence.encode("ascii"))
    except OSError as exc:
        raise RuntimeError(f"could not write Ghostty background sequence: {exc}") from exc


def _title_from_response(response):
    start = response.find(b"\033]l")
    if start < 0:
        return None
    payload = response[start + 3 :]
    bel = payload.find(b"\007")
    st = payload.find(b"\033\\")
    endings = [position for position in (bel, st) if position >= 0]
    if not endings:
        return None
    raw_title = payload[: min(endings)].decode("utf-8", errors="replace")
    return "".join(char for char in raw_title if ord(char) >= 32 and ord(char) != 127)[:256]


def get_title(timeout=0.25):
    """Query the active Ghostty title. Ghostty requires title-report=true."""
    try:
        fd = os.open("/dev/tty", os.O_RDWR | os.O_NOCTTY)
    except OSError as exc:
        raise RuntimeError(f"cannot open the controlling terminal to read its title: {exc}") from exc
    original = None
    try:
        original = termios.tcgetattr(fd)
        pending, _, _ = select.select([fd], [], [], 0)
        if pending:
            raise RuntimeError("terminal input is pending; skipped the title query to avoid consuming user input")
        tty.setraw(fd, termios.TCSANOW)
        os.write(fd, b"\033[21t")
        response = bytearray()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline and len(response) < 2048:
            readable, _, _ = select.select([fd], [], [], max(0, deadline - time.monotonic()))
            if not readable:
                break
            response.extend(os.read(fd, 1))
            title = _title_from_response(response)
            if title is not None:
                return title
        raise RuntimeError(
            "Ghostty did not report the terminal title; enable `title-report = true` in Ghostty's config"
        )
    except OSError as exc:
        raise RuntimeError(f"could not query the Ghostty terminal title: {exc}") from exc
    finally:
        if original is not None:
            try:
                termios.tcsetattr(fd, termios.TCSANOW, original)
            except OSError:
                pass
        os.close(fd)
