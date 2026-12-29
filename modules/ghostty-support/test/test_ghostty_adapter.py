from pathlib import Path
import sys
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
    # @proves s-tc0008
    # {#ut-ppomru}
    def test_ghostty_starts_its_repaint_for_the_retained_terminal(self):
        with patch.object(macos_ghostty.os, "ttyname", return_value="/dev/ttys002") as name, \
             patch.object(macos_ghostty.subprocess, "Popen") as start:
            self.assertIs(macos_ghostty.start_repaint(9, 10), start.return_value)
        name.assert_called_once_with(9)
        command = start.call_args.args[0]
        self.assertEqual(command[:2], ["/usr/bin/osascript", "-e"])
        script = command[2]
        self.assertIn('tell application "Ghostty"', script)
        self.assertIn("every terminal whose tty is targetTTY", script)
        zoom = script.index('perform action "increase_font_size:1" on pane')
        pause = script.index("delay 0.15", zoom)
        self.assertGreater(
            script.index('perform action "decrease_font_size:1" on pane', pause),
            pause,
        )
        self.assertEqual(command[-1], "/dev/ttys002")
        self.assertEqual(start.call_args.kwargs["pass_fds"], (10,))
