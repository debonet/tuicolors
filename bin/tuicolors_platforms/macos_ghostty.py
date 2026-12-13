"""Ghostty terminal discovery through its macOS AppleScript interface."""

import os
import re
import subprocess


name = "Ghostty"
_TTY_NAME = re.compile(r"^ttys[0-9]+$")


def get_terminal_records():
    script = "\n".join(
        [
            'tell application "Ghostty"',
            'set outputText to ""',
            'repeat with terminalItem in every terminal',
            'set outputText to outputText & (tty of terminalItem) & (ASCII character 9) & (working directory of terminalItem) & (ASCII character 9) & (name of terminalItem) & linefeed',
            'end repeat',
            'return outputText',
            'end tell',
        ]
    )
    try:
        result = subprocess.run(["osascript", "-e", script], text=True, capture_output=True)
    except OSError as exc:
        raise RuntimeError(f"could not start Ghostty AppleScript query: {exc}") from exc
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "Ghostty AppleScript query failed")

    terminals = []
    for line in result.stdout.splitlines():
        fields = line.split("\t", 2)
        if len(fields) != 3:
            continue
        tty, directory, title = fields
        if tty.startswith("/dev/") and directory:
            terminals.append(
                {
                    "tty": tty,
                    "directory": os.path.realpath(os.path.expanduser(directory)),
                    "title": title,
                }
            )
    return terminals


def get_focused_terminal():
    script = "\n".join(
        [
            'tell application "Ghostty"',
            'set terminalItem to focused terminal of selected tab of front window',
            'return (tty of terminalItem) & (ASCII character 9) & (working directory of terminalItem) & (ASCII character 9) & (name of terminalItem)',
            'end tell',
        ]
    )
    try:
        result = subprocess.run(["osascript", "-e", script], text=True, capture_output=True)
    except OSError as exc:
        raise RuntimeError(f"could not start Ghostty focused-terminal query: {exc}") from exc
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "could not read Ghostty's focused terminal")
    fields = result.stdout.rstrip("\n").split("\t", 2)
    if len(fields) != 3:
        raise RuntimeError("Ghostty returned an invalid focused-terminal record")
    tty, directory, title = fields
    return {
        "tty": tty,
        "directory": os.path.realpath(os.path.expanduser(directory)),
        "title": title,
    }


def nearest_tty(expected_directory=None):
    expected_directory = (
        os.path.realpath(expected_directory) if expected_directory else None
    )

    # Codex hooks may run under a process supervisor whose TTY belongs to the
    # supervisor, not the Ghostty surface that received the prompt. At
    # SessionStart, UserPromptSubmit, and Stop, the originating surface is the
    # focused terminal. Require its directory to match before using it.
    focused_error = None
    try:
        terminal = get_focused_terminal()
        if not expected_directory or terminal["directory"] == expected_directory:
            return terminal["tty"]
        focused_error = RuntimeError(
            "the focused Ghostty terminal is in a different directory"
        )
    except RuntimeError as exc:
        focused_error = exc

    # Some hook runners preserve a controlling TTY even when the focused
    # terminal AppleScript query is unavailable.
    try:
        fd = os.open("/dev/tty", os.O_RDONLY)
        try:
            tty = os.ttyname(fd)
        finally:
            os.close(fd)
        if tty.startswith("/dev/") and _TTY_NAME.fullmatch(tty.removeprefix("/dev/")):
            return tty
    except OSError:
        pass

    pid = os.getppid()
    for _ in range(32):
        if pid <= 1:
            break
        try:
            result = subprocess.run(["ps", "-p", str(pid), "-o", "tty="], text=True, capture_output=True)
        except OSError:
            break
        tty = result.stdout.strip()
        if _TTY_NAME.fullmatch(tty):
            return f"/dev/{tty}"
        try:
            result = subprocess.run(["ps", "-p", str(pid), "-o", "ppid="], text=True, capture_output=True)
        except OSError:
            break
        try:
            pid = int(result.stdout.strip())
        except ValueError:
            break
    raise RuntimeError(
        "could not identify the matching Ghostty TTY through the focused terminal, "
        f"/dev/tty, or process ancestry: {focused_error or 'TTY lookup failed'}"
    )


def write_color(terminal, color):
    tty = terminal["tty"]
    if not re.fullmatch(r"/dev/ttys[0-9]+", tty):
        raise RuntimeError(f"refusing to write to an unexpected macOS terminal device: {tty}")
    with open(tty, "w") as terminal:
        terminal.write(f"\033]11;{color}\033\\")
