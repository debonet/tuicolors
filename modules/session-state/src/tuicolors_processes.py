"""Identify process owners without confusing a reused PID for its old owner."""

import ctypes
from datetime import datetime, timedelta, timezone
from functools import cache
import os
from pathlib import Path
import subprocess
import sys
from typing import NamedTuple


class ProcessInfo(NamedTuple):
    app: str
    parent_pid: int
    started: datetime


PROCESS_GONE = object()


# @implements s-k6r9d3
# @implements s-jd38hw
# @tested-by #ut-6h9v2w
# #im-1e708c82
class DarwinBSDInfo(ctypes.Structure):
    _fields_ = [
        ("flags", ctypes.c_uint32),
        ("status", ctypes.c_uint32),
        ("exit_status", ctypes.c_uint32),
        ("pid", ctypes.c_uint32),
        ("parent_pid", ctypes.c_uint32),
        ("uid", ctypes.c_uint32),
        ("gid", ctypes.c_uint32),
        ("real_uid", ctypes.c_uint32),
        ("real_gid", ctypes.c_uint32),
        ("saved_uid", ctypes.c_uint32),
        ("saved_gid", ctypes.c_uint32),
        ("reserved", ctypes.c_uint32),
        ("command", ctypes.c_char * 16),
        ("name", ctypes.c_char * 32),
        ("file_count", ctypes.c_uint32),
        ("group_id", ctypes.c_uint32),
        ("job_control_count", ctypes.c_uint32),
        ("terminal_device", ctypes.c_uint32),
        ("terminal_group", ctypes.c_uint32),
        ("nice", ctypes.c_int32),
        ("started_seconds", ctypes.c_uint64),
        ("started_microseconds", ctypes.c_uint64),
    ]


@cache
def _darwin_process_readers():
    library = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
    info = library.proc_pidinfo
    info.argtypes = (
        ctypes.c_int, ctypes.c_int, ctypes.c_uint64,
        ctypes.c_void_p, ctypes.c_int,
    )
    info.restype = ctypes.c_int
    path = library.proc_pidpath
    path.argtypes = (ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32)
    path.restype = ctypes.c_int
    return info, path


def _darwin_process(pid):
    read_info, read_path = _darwin_process_readers()
    info = DarwinBSDInfo()
    size = ctypes.sizeof(info)
    if read_info(pid, 3, 0, ctypes.byref(info), size) != size:
        return None
    if info.status == 5:
        return PROCESS_GONE
    command = info.name or info.command
    if not command or info.pid != pid or not info.started_seconds:
        return None
    name = _app_name(os.fsdecode(command))
    if len(command) >= 15 or name[:1].isdigit():
        path = ctypes.create_string_buffer(4096)
        if read_path(pid, path, ctypes.sizeof(path)) > 0:
            name = _app_name(os.fsdecode(command), Path(os.fsdecode(path.value)))
    started = datetime.fromtimestamp(info.started_seconds, timezone.utc)
    started += timedelta(microseconds=info.started_microseconds)
    return ProcessInfo(name, info.parent_pid, started)


def _app_name(command, executable=None):
    name = Path(command).name.lstrip("-")
    if executable is not None:
        if executable.parts[-3:-1] == ("claude", "versions"):
            return "claude"
        if executable.name.startswith(name):
            return executable.name
    return name


def _ps_process(pid):
    try:
        result = subprocess.run(
            ("/bin/ps", "-p", str(pid), "-o", "ppid=,lstart=,stat=,comm="),
            capture_output=True, text=True,
            env={**os.environ, "LC_ALL": "C", "TZ": "UTC0"}, timeout=1,
        )
        fields = result.stdout.strip().split(maxsplit=7)
        if len(fields) != 8 or result.returncode:
            return None
        parent, *start, flags, command = fields
        if flags.startswith("Z"):
            return PROCESS_GONE
        started = datetime.strptime(" ".join(start), "%a %b %d %H:%M:%S %Y")
        return ProcessInfo(
            _app_name(command), int(parent), started.replace(tzinfo=timezone.utc),
        )
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def process_info(pid):
    try:
        os.kill(pid, 0)
    except (OverflowError, ProcessLookupError):
        return PROCESS_GONE
    except OSError:
        return None
    if sys.platform == "darwin":
        try:
            return _darwin_process(pid)
        except (AttributeError, OSError):
            pass
    return _ps_process(pid)
