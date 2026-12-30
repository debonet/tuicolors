import os
from pathlib import Path
import sys
import termios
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


class GhosttyOscTests(unittest.TestCase):
    # @proves s-q3kd7n
    # {#ut-2167eh}
    def test_osc_colors_and_restore(self):
        read_fd, write_fd = os.pipe()
        try:
            macos_ghostty.set_background(write_fd, "#203050")
            macos_ghostty.set_background(write_fd, None)
            macos_ghostty.set_foreground(write_fd, "#abcdef")
            macos_ghostty.set_foreground(write_fd, None)
            expected = (
                b"\x1b]11;#203050\x1b\\\x1b]111\x1b\\"
                b"\x1b]10;#abcdef\x1b\\\x1b[?5s\x1b[?5r"
                b"\x1b]110\x1b\\\x1b[?5s\x1b[?5r"
            )
            self.assertEqual(os.read(read_fd, 128), expected)
        finally:
            os.close(read_fd)
            os.close(write_fd)

    # @proves s-q3kd7n
    # {#ut-t7h2vm}
    def test_title_query_uses_the_retained_tty_and_restores_its_mode(self):
        peer, terminal = os.openpty()
        self.addCleanup(os.close, peer)
        self.addCleanup(os.close, terminal)
        saved_mode = termios.tcgetattr(terminal)
        write_terminal = os.write

        def respond(fd, query):
            self.assertEqual(fd, terminal)
            self.assertEqual(query, b"\x1b[21t")
            write_terminal(peer, b"\x1b]lGhostty Window\x1b\\")
            return len(query)

        with patch.object(macos_ghostty.os, "write", side_effect=respond) as write:
            self.assertEqual(macos_ghostty.get_title(terminal), "Ghostty Window")
        write.assert_called_once()
        restored_mode = termios.tcgetattr(terminal)
        # macOS sets PENDIN when the terminal returns to canonical mode.
        pending_input = getattr(termios, "PENDIN", 0)
        saved_mode[3] &= ~pending_input
        restored_mode[3] &= ~pending_input
        self.assertEqual(restored_mode, saved_mode)
