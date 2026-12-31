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

    # @proves s-d9x2kb
    # @proves s-a8m4fw
    # {#ut-j4f8qs}
    def test_ansi_palette_colors_set_and_restore_individual_indexes(self):
        for index in range(8):
            with self.subTest(index=index), patch.object(
                macos_ghostty.os, "write"
            ) as write:
                macos_ghostty.set_palette_color(9, index, "#203050")
                write.assert_called_once_with(
                    9, f"\x1b]4;{index};#203050\x1b\\".encode("ascii")
                )
                write.reset_mock()

                macos_ghostty.set_palette_color(9, index, None)
                write.assert_called_once_with(
                    9, f"\x1b]104;{index}\x1b\\".encode("ascii")
                )

    # @proves s-e7yn9b
    # @proves s-k5z4jc
    # @proves s-r4b7mw
    # {#ut-n7k4ms}
    def test_cursor_shape_uses_each_terminal_style_and_reset(self):
        for shape, sequence in (
            ("block", b"\x1b[2 q"),
            ("bar", b"\x1b[6 q"),
            ("underline", b"\x1b[4 q"),
            ("blinking block", b"\x1b[1 q"),
            ("blinking bar", b"\x1b[5 q"),
            ("blinking underline", b"\x1b[3 q"),
            (None, b"\x1b[0 q"),
        ):
            with self.subTest(shape=shape), patch.object(
                macos_ghostty.os, "write"
            ) as write:
                self.assertTrue(macos_ghostty.supports_cursor_shape(shape))
                macos_ghostty.set_cursor_shape(9, shape)
                write.assert_called_once_with(9, sequence)

    # @proves s-r4b7mw
    # @proves s-u5k3wh
    # {#ut-y9t3xf}
    def test_hollow_cursor_requests_do_not_write_a_sequence(self):
        with patch.object(macos_ghostty.os, "write") as write:
            for shape in ("box", "blinking box"):
                with self.subTest(shape=shape):
                    self.assertFalse(macos_ghostty.supports_cursor_shape(shape))
                    macos_ghostty.set_cursor_shape(9, shape)
            write.assert_not_called()

    # @proves s-fw6v2n
    # @proves s-q8tr6c
    # @proves s-bv26py
    # @proves s-kd35qz
    # {#ut-d3r9kv}
    def test_cursor_color_has_its_own_osc_set_and_reset(self):
        with patch.object(macos_ghostty.os, "write") as write:
            macos_ghostty.set_cursor_color(9, "#ea904a")
            write.assert_called_once_with(9, b"\x1b]12;#ea904a\x1b\\")
            write.reset_mock()
            macos_ghostty.set_cursor_color(9, None)
            write.assert_called_once_with(9, b"\x1b]112\x1b\\")
        self.assertFalse(hasattr(macos_ghostty, "set_cursor_font"))
        self.assertFalse(hasattr(macos_ghostty, "set_selection_background"))
        self.assertFalse(hasattr(macos_ghostty, "set_selection_foreground"))

    # @proves s-q3kd7n
    # @proves s-r6wb7a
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
            write_terminal(peer, b"\x1b]lApp Original Title\x1b\\")
            return len(query)

        with patch.object(macos_ghostty.os, "write", side_effect=respond) as write:
            self.assertEqual(macos_ghostty.get_title(terminal), "App Original Title")
        write.assert_called_once()
        restored_mode = termios.tcgetattr(terminal)
        # macOS sets PENDIN when the terminal returns to canonical mode.
        pending_input = getattr(termios, "PENDIN", 0)
        saved_mode[3] &= ~pending_input
        restored_mode[3] &= ~pending_input
        self.assertEqual(restored_mode, saved_mode)
