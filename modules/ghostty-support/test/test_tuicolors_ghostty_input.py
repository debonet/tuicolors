import os
from pathlib import Path
import platform
import subprocess
import sys
import tty
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

bootstrap_dir = next(
    parent / "bin" for parent in Path(__file__).resolve().parents
    if (parent / "bin" / "tuicolors_bootstrap.py").is_file()
)
sys.path.insert(0, str(bootstrap_dir))

from tuicolors_bootstrap import ROOT, add_module_paths

add_module_paths()

from tuicolors_platforms import macos_ghostty


class GhosttyInputTests(unittest.TestCase):
    def watch(self, fd):
        counter = Mock(return_value=10)
        start = Mock()
        clock = Mock(return_value=100)
        patches = (
            patch.object(macos_ghostty, "supports_platform", return_value=True),
            patch.object(platform, "mac_ver", return_value=("26.5.1", (), "arm64")),
            patch.object(
                macos_ghostty, "key_down_counter", return_value=counter,
            ),
            patch.object(macos_ghostty.subprocess, "Popen", start),
            patch.object(macos_ghostty.time, "monotonic", clock),
        )
        for setup in patches:
            setup.start()
            self.addCleanup(setup.stop)
        watcher = macos_ghostty.watch_input(fd)
        self.addCleanup(watcher.close)
        return watcher, counter, start, clock

    def pty(self):
        peer, tty = os.openpty()
        for fd in (peer, tty):
            self.addCleanup(os.close, fd)
        return peer, tty

    # @proves s-4n8v6c
    # {#ut-r5n8v2}
    def test_terminal_output_and_terminal_responses_do_not_start_a_focus_probe(self):
        peer, tty = self.pty()
        watch, _, start, _ = self.watch(tty)

        os.write(tty, b"regular application output\n")
        os.write(peer, b"\033]lWindow title\007\n")
        self.assertFalse(watch())
        start.assert_not_called()

    # @proves s-t5n8zk
    # {#ut-h8n5q3}
    def test_ghostty_input_needs_a_matching_focused_terminal(self):
        _, tty = self.pty()
        watch, counter, start, _ = self.watch(tty)
        job = start.return_value
        job.poll.return_value = None

        counter.return_value += 1
        self.assertFalse(watch())
        self.assertFalse(watch())
        job.poll.return_value = 1
        self.assertFalse(watch())
        self.assertFalse(watch())
        start.assert_called_once()

        counter.return_value += 1
        job.poll.return_value = 0
        self.assertFalse(watch())
        self.assertTrue(watch())
        self.assertEqual(start.call_count, 2)
        command = start.call_args.args[0]
        self.assertIn("if not frontmost then error", command[2])
        self.assertIn("focused terminal of selected tab of front window", command[2])
        self.assertIn("(tty of activePane) is not targetTTY", command[2])
        self.assertEqual(command[-1], os.ttyname(tty))

    # @proves s-b9j4pc
    # @proves s-v6c2nh
    # {#ut-h3k6g8}
    def test_focus_probe_timeout_and_close_stop_owned_processes(self):
        _, tty = self.pty()
        watch, counter, start, clock = self.watch(tty)
        job = start.return_value
        job.poll.return_value = None

        counter.return_value += 1
        self.assertFalse(watch())
        clock.return_value += 3
        self.assertFalse(watch())
        job.kill.assert_called_once()
        job.poll.return_value = 0
        self.assertFalse(watch())

        counter.return_value += 1
        job.poll.return_value = None
        self.assertFalse(watch())
        watch.close()
        self.assertEqual(job.kill.call_count, 2)
        job.wait.assert_called_once_with(timeout=0)
        self.assertFalse(watch())

    # @proves s-h8rz3k
    # {#ut-n4p5d2}
    def test_closing_a_slow_focus_probe_reaps_it_outside_the_monitor_loop(self):
        _, tty = self.pty()
        watch, counter, start, _ = self.watch(tty)
        job = start.return_value
        job.poll.return_value = None
        job.wait.side_effect = subprocess.TimeoutExpired("osascript", 0)
        counter.return_value += 1
        self.assertFalse(watch())

        with patch.object(macos_ghostty, "Thread") as thread:
            watch.close()

        job.kill.assert_called_once()
        job.wait.assert_called_once_with(timeout=0)
        thread.assert_called_once_with(target=job.wait, daemon=True)
        thread.return_value.start.assert_called_once()

    # @proves s-f5nd9t
    # {#ut-v6c5t7}
    def test_ghostty_input_watch_is_unavailable_without_core_graphics(self):
        _, tty = self.pty()
        with patch.object(macos_ghostty, "supports_platform", return_value=True), \
             patch.object(platform, "mac_ver", return_value=("26.5.1", (), "arm64")), \
             patch.object(
                 macos_ghostty, "key_down_counter",
                 side_effect=OSError("CoreGraphics unavailable"),
             ):
            self.assertIsNone(macos_ghostty.watch_input(tty))

    # @proves s-j9x4wp
    # @proves s-x6r2fh
    # {#ut-f4t7xk}
    def test_macos_26_5_2_watches_only_the_retained_pty_without_consuming_input(self):
        peer, terminal = self.pty()
        other_peer, other_terminal = self.pty()
        tty.setraw(terminal)
        tty.setraw(other_terminal)
        os.set_blocking(terminal, False)
        os.set_blocking(other_terminal, False)
        count = Mock(return_value=10)
        with (
            patch.object(macos_ghostty, "supports_platform", return_value=True),
            patch.object(platform, "mac_ver", return_value=("26.5.2", (), "arm64")),
            patch.object(macos_ghostty, "key_down_counter", return_value=count),
            patch.object(macos_ghostty.subprocess, "Popen") as start,
        ):
            watch = macos_ghostty.watch_input(terminal)
            other_watch = macos_ghostty.watch_input(other_terminal)
            self.assertIsNotNone(watch)
            self.assertIsNotNone(other_watch)
            os.write(terminal, b"output")
            os.write(other_peer, b"\x1b[I")
            self.assertFalse(watch())
            self.assertFalse(other_watch())
            self.assertEqual(os.read(other_terminal, 16), b"\x1b[I")
            self.assertFalse(other_watch())

            count.return_value += 1
            os.write(peer, b"a")
            with patch.object(macos_ghostty.os, "read") as read:
                self.assertTrue(watch())
                self.assertFalse(other_watch())
                self.assertFalse(watch())
            read.assert_not_called()
            self.assertEqual(os.read(terminal, 1), b"a")
        start.assert_not_called()

    # @proves s-j9x4wp
    # {#ut-c3y8vw}
    def test_pty_watch_pairs_consumed_input_with_a_recent_key_down(self):
        count = Mock(return_value=10)
        clock = Mock(return_value=10.0)
        device = SimpleNamespace(st_atime_ns=100)
        with (
            patch.object(macos_ghostty.os, "fstat", return_value=device),
            patch.object(macos_ghostty.select, "select", return_value=([], [], [])),
            patch.object(macos_ghostty.time, "monotonic", clock),
        ):
            watch = macos_ghostty.PtyInputWatch(9, count)
            device.st_atime_ns += 1
            self.assertFalse(watch())
            count.return_value += 1
            self.assertFalse(watch())
            clock.return_value += 0.1
            device.st_atime_ns += 1
            self.assertTrue(watch())
            device.st_atime_ns += 1
            self.assertFalse(watch())

            count.return_value += 1
            self.assertFalse(watch())
            clock.return_value += 0.21
            device.st_atime_ns += 1
            self.assertFalse(watch())

    # @proves s-w6pd4m
    # {#ut-p3y7b4}
    @unittest.skipUnless(sys.platform == "darwin", "CoreGraphics requires macOS")
    def test_real_core_graphics_binding_returns_a_nonnegative_key_count(self):
        with patch.object(macos_ghostty.ctypes, "CDLL") as load:
            count = load.return_value.CGEventSourceCounterForEventType
            count.return_value = 17
            macos_ghostty.key_down_counter.cache_clear()
            self.addCleanup(macos_ghostty.key_down_counter.cache_clear)
            self.assertEqual(macos_ghostty.key_down_counter()(), 17)
        count.assert_called_once_with(0, 10)
        result = subprocess.run(
            [
                sys.executable, "-B", "-c",
                "import sys\n"
                "sys.path.insert(0, sys.argv[1])\n"
                "from tuicolors_bootstrap import add_module_paths\n"
                "add_module_paths()\n"
                "from tuicolors_platforms import macos_ghostty\n"
                "print(macos_ghostty.key_down_counter()())\n",
                str(ROOT / "bin"),
            ],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertGreaterEqual(int(result.stdout), 0)

    # @proves s-c5x2vn
    # @proves s-w6pd4m
    # {#ut-q7w3j9}
    def test_ghostty_input_leaves_the_keystroke_for_the_recipient(self):
        peer, tty = self.pty()
        os.set_blocking(tty, False)
        watch, counter, start, _ = self.watch(tty)
        start.return_value.poll.return_value = 0

        os.write(peer, b"hello\n")
        counter.return_value += 1
        with patch.object(macos_ghostty.os, "read") as read_input:
            self.assertFalse(watch())
            self.assertTrue(watch())
            self.assertFalse(watch())
        read_input.assert_not_called()
        self.assertEqual(os.read(tty, 10), b"hello\n")
        command = start.call_args.args[0]
        self.assertEqual(command[0], "/usr/bin/osascript")
        self.assertEqual(command[-1], os.ttyname(tty))
        start.assert_called_once()
