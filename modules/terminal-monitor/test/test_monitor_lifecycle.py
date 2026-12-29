from contextlib import redirect_stdout
import fcntl
from io import StringIO
import os
from pathlib import Path
import pty
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


ROOT = next(
    parent for parent in Path(__file__).resolve().parents
    if (parent / "bin" / "tuicolors_bootstrap.py").is_file()
)
sys.path.insert(0, str(ROOT / "bin"))

from tuicolors_bootstrap import add_module_paths

add_module_paths()

import tuicolors_monitor as monitor


class MonitorLifecycleTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(workspace.cleanup)
        self.directory = Path(workspace.name).resolve()
        self.executable = self.directory / "current installation/bin/tuicolors"

    def terminal(self):
        master, fd = pty.openpty()
        self.addCleanup(os.close, fd)
        self.addCleanup(os.close, master)
        return fd

    # @proves s-tc0003
    # {#ut-t6j9cv}
    def test_shell_context_uses_the_directory_of_the_live_shell(self):
        context = self.directory / "terminal.context"
        context.write_text(f"{self.directory}\0{os.getpid()}\0ls\0fish\0")
        self.assertEqual(monitor.shell_context(context, ROOT), (
            self.directory, str(os.getpid()), "ls", "fish",
        ))
        with patch.object(monitor.os, "kill", side_effect=ProcessLookupError):
            self.assertEqual(monitor.shell_context(context, ROOT), (ROOT, None, None))

    # @proves s-tc0001
    # {#ut-r3w8xd}
    def test_start_uses_the_terminal_lock_and_skips_a_second_monitor(self):
        fd = self.terminal()
        tty = Path(os.ttyname(fd)).name
        context = self.directory / f"{tty}.context"
        terminal = SimpleNamespace(open_current_terminal=lambda: os.dup(fd))
        lock_path = context.with_suffix(".lock")

        def launch(executable, child_fd, lock_fd, directory, path, adapter):
            self.assertEqual(os.ttyname(child_fd), os.ttyname(fd))
            self.assertEqual((executable, directory, path, adapter),
                             (self.executable, ROOT, context, "test"))
            self.assertEqual(os.fstat(lock_fd).st_ino, lock_path.stat().st_ino)
            with lock_path.open("rb") as contender:
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(contender, fcntl.LOCK_EX | fcntl.LOCK_NB)

        with (
            patch.object(monitor, "runtime_dir", return_value=self.directory),
            patch.object(monitor, "launch_monitor", side_effect=launch) as launched,
            redirect_stdout(StringIO()),
        ):
            monitor.start_monitor(self.executable, ROOT, "test", terminal)
            with lock_path.open("rb") as running:
                fcntl.flock(running, fcntl.LOCK_EX)
                monitor.start_monitor(self.executable, ROOT, "test", terminal)
        self.assertEqual(launched.call_count, 1)

    # @proves s-tc0001
    # {#ut-f6p2nm}
    def test_launch_detaches_and_passes_the_terminal_and_lock(self):
        context = self.directory / "terminal.context"
        with patch.object(monitor.subprocess, "Popen") as process:
            result = monitor.launch_monitor(self.executable, 10, 11, ROOT, context, "test")
        self.assertIs(result, process.return_value)
        process.assert_called_once_with(
            [sys.executable, str(self.executable), "_monitor", "--adapter=test",
             "10", "11", str(ROOT), str(context)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=10,
            pass_fds=(10, 11), start_new_session=True,
        )

    # @proves s-tc0134
    # @proves s-tc0135
    # {#ut-p5q7gb}
    def test_restart_checks_ownership_before_reusing_the_terminal_and_context(self):
        fd = self.terminal()
        tty = Path(os.ttyname(fd))
        context = self.directory / f"{tty.name}.context"
        lock_path = context.with_suffix(".lock")
        terminal = SimpleNamespace(
            terminal_path=lambda name: tty,
            open_terminal=Mock(side_effect=lambda path: os.dup(fd)),
        )
        launch = Mock()
        stop = Mock()
        args = (self.executable, 127, "5", "6", ROOT, context, "test", terminal)
        with (
            lock_path.open("a+b") as lock,
            patch.object(monitor, "monitor_has_files", side_effect=[False, True]) as owns,
            patch.object(monitor, "launch_monitor", launch),
            patch.object(monitor, "stop_monitor", stop),
        ):
            self.assertIsNone(monitor.restart_monitor(*args))
            owns.assert_not_called()
            fcntl.flock(lock, fcntl.LOCK_EX)
            with self.assertRaisesRegex(RuntimeError, "expected terminal and lock"):
                monitor.restart_monitor(*args)
            stop.assert_not_called()
            terminal.open_terminal.assert_not_called()
            self.assertIs(monitor.restart_monitor(*args), launch.return_value)

        for call in owns.call_args_list:
            self.assertEqual(call.args, (127, "5", "6", tty, lock_path))
        terminal.open_terminal.assert_called_once_with(tty)
        self.assertEqual(stop.call_args.args[0], 127)
        self.assertEqual(launch.call_args.args[0], self.executable)
        self.assertEqual(launch.call_args.args[2], stop.call_args.args[1])
        self.assertEqual(launch.call_args.args[3:], (ROOT, context, "test"))

    # @proves s-tc0133
    # @proves s-r9zc5f
    # @proves s-w6vg8m
    # {#ut-x6g2vr}
    def test_restart_resolves_each_adapter_and_replaces_monitors_from_current_installation(self):
        legacy = self.directory / "ttys001.context"
        other = self.directory / "ttys002.context"
        processes = (
            f"101 /usr/bin/python /old/bin/tuicolors _monitor 3 4 {ROOT} {legacy}\n"
            f"102 /usr/bin/python /old/bin/tuicolors _monitor --adapter=other 5 6 {ROOT} {other}\n"
        )
        ghostty, alternate = Mock(), Mock()
        resolve = Mock(side_effect=lambda name: ("ghostty", ghostty) if name is None
                       else ("other", alternate))
        child = Mock(pid=109, **{"wait.side_effect": subprocess.TimeoutExpired("monitor", 0.15)})
        output = StringIO()
        with (
            patch.object(monitor, "runtime_dir", return_value=self.directory),
            patch.object(monitor.subprocess, "check_output", return_value=processes),
            patch.object(monitor, "restart_monitor", return_value=child) as replace,
            redirect_stdout(output),
        ):
            monitor.restart_monitors(self.executable, resolve)

        self.assertEqual([call.args for call in resolve.call_args_list], [(None,), ("other",)])
        self.assertEqual([call.args for call in replace.call_args_list], [
            (self.executable, 101, "3", "4", ROOT, legacy, "ghostty", ghostty),
            (self.executable, 102, "5", "6", ROOT, other, "other", alternate),
        ])
        self.assertIn("Restarted tuicolors monitor on ttys001", output.getvalue())
        self.assertIn("Restarted tuicolors monitor on ttys002", output.getvalue())
