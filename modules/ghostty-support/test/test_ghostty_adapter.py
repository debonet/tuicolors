from pathlib import Path
import platform
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch


bootstrap_dir = next(
    parent / "bin" for parent in Path(__file__).resolve().parents
    if (parent / "bin" / "tuicolors_bootstrap.py").is_file()
)
sys.path.insert(0, str(bootstrap_dir))

from tuicolors_bootstrap import add_module_paths

add_module_paths()

from tuicolors_platforms import macos_ghostty


class GhosttyAdapterTests(unittest.TestCase):
    # @proves s-q3kd7n
    # {#ut-dbsib8}
    def test_ghostty_recognizes_only_ghostty_on_macos(self):
        self.assertTrue(macos_ghostty.supports_current_terminal(
            "darwin", {"TERM_PROGRAM": "Ghostty"}
        ))
        self.assertFalse(macos_ghostty.supports_current_terminal(
            "linux", {"TERM_PROGRAM": "ghostty"}
        ))
        self.assertFalse(macos_ghostty.supports_current_terminal(
            "darwin", {"TERM_PROGRAM": "other"}
        ))
        self.assertFalse(macos_ghostty.supports_current_terminal("darwin", {}))

        with patch.object(macos_ghostty.os, "tcgetpgrp", return_value=42), \
             patch.object(macos_ghostty.os, "ttyname", return_value="/dev/ttys009"), \
             patch.object(macos_ghostty, "open_terminal", return_value=9) as open_device:
            self.assertEqual(macos_ghostty.open_current_terminal(), 9)
        open_device.assert_called_once_with("/dev/ttys009")

    # @proves s-q3kd7n
    # {#ut-j9w5pm}
    def test_terminal_access_uses_controlling_device_when_streams_are_redirected(self):
        with patch.object(macos_ghostty.os, "tcgetpgrp", side_effect=[
            OSError(), OSError(), OSError(), 42,
        ]), patch.object(
            macos_ghostty.subprocess, "check_output", return_value=" ttys009\n",
        ) as lookup, patch.object(
            macos_ghostty, "open_terminal", return_value=9,
        ) as open_device:
            self.assertEqual(macos_ghostty.open_current_terminal(), 9)
        self.assertEqual(lookup.call_args.args[0][:3], ["/bin/ps", "-o", "tty="])
        open_device.assert_called_once_with(Path("/dev/ttys009"))

    # @proves s-x5sb4p
    # @proves s-y9c3xm
    # {#ut-ppomru}
    def test_ghostty_repaints_each_foreground_frame_in_the_color_write(self):
        redraw = b"\x1b[?5s\x1b[?5r"
        for color, escape in (
            ("#123456", b"\x1b]10;#123456\x1b\\"),
            ("#abcdef", b"\x1b]10;#abcdef\x1b\\"),
            (None, b"\x1b]110\x1b\\"),
        ):
            with self.subTest(color=color), patch.object(macos_ghostty.os, "write") as write:
                macos_ghostty.set_foreground(9, color)
                write.assert_called_once_with(9, escape + redraw)

    # @proves s-n5jx2q
    # @proves s-b5cp9f
    # {#ut-w8z5qd}
    def test_title_override_targets_its_tty_and_checks_previous_value(self):
        with (
            patch.object(platform, "mac_ver", return_value=("26.5.1", (), "arm64")),
            patch.object(
                macos_ghostty.os, "ttyname", return_value="/dev/ttys031",
            ) as tty,
            patch.object(
                macos_ghostty.subprocess, "run",
                return_value=SimpleNamespace(stdout="true\n"),
            ) as run,
        ):
            title = '-pending "initial review"'
            self.assertTrue(macos_ghostty.set_title(9, title, None))
            tty.assert_called_once_with(9)
            args, = run.call_args.args
            self.assertEqual(args[:2], ["/usr/bin/osascript", "-e"])
            script = args[2]
            self.assertIn("every terminal whose tty is targetTTY", script)
            self.assertLess(
                script.index("name override of targetPane is not previousTitle"),
                script.index("set name override of targetPane to newTitle"),
            )
            self.assertEqual(args[3:], ["--", "/dev/ttys031", "", title])
            self.assertNotIn(title, script)
            self.assertLessEqual(run.call_args.kwargs["timeout"], 1)

            run.return_value = SimpleNamespace(stdout="false\n")
            self.assertFalse(macos_ghostty.set_title(9, None, title))
            self.assertEqual(run.call_args.args[0][-2:], [title, ""])

            run.return_value = SimpleNamespace(stdout="true\n")
            self.assertTrue(macos_ghostty.set_title(9, None, title))
            self.assertEqual(run.call_args.args[0][-2:], [title, ""])

            run.side_effect = subprocess.TimeoutExpired("osascript", 0.5)
            with self.assertRaisesRegex(RuntimeError, "Ghostty.*title"):
                macos_ghostty.set_title(9, title, None)

            run.side_effect = subprocess.CalledProcessError(1, "osascript")
            with self.assertRaisesRegex(RuntimeError, "Ghostty.*title"):
                macos_ghostty.set_title(9, title, None)

    # @proves s-j7h5fw
    # {#ut-w7h2qd}
    def test_macos_26_5_2_skips_apple_events_for_setting_and_clearing_titles(self):
        with (
            patch.object(platform, "mac_ver", return_value=("26.5.2", (), "arm64")),
            patch.object(macos_ghostty.subprocess, "run") as run,
        ):
            self.assertFalse(macos_ghostty.set_title(9, "Working", None))
            self.assertFalse(macos_ghostty.set_title(9, None, "Working"))
        run.assert_not_called()
