import fcntl
import os
from pathlib import Path
import re
import select
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time
import unittest

import yaml


bootstrap_dir = next(
    parent / "bin" for parent in Path(__file__).resolve().parents
    if (parent / "bin" / "tuicolors_bootstrap.py").is_file()
)
sys.path.insert(0, str(bootstrap_dir))

from tuicolors_bootstrap import ROOT


RUN_PICKER = """
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
from tuicolors_bootstrap import add_module_paths
add_module_paths()
from tuicolors_picker import pick_theme
try:
    selected = pick_theme(sys.argv[2:], Path.cwd())
except KeyboardInterrupt:
    print("PICK:interrupted")
else:
    print(f"PICK:{selected}")
"""


class ThemePickerTests(unittest.TestCase):
    def setUp(self):
        (ROOT / "tmp").mkdir(exist_ok=True)
        workspace = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(workspace.cleanup)
        self.workspace = Path(workspace.name).resolve()
        registry = self.workspace / "config"
        self.themes = registry / "tuicolors" / "themes"
        self.themes.mkdir(parents=True)
        self.history = self.workspace / "state"
        self.env = os.environ | {
            "XDG_CONFIG_HOME": str(registry),
            "XDG_STATE_HOME": str(self.history),
        }
        (self.themes / "zeta.yml").write_text(
            "theme:\n"
            "  lighter: {colors: {bg: '#112233', font: '#ddeeff'}}\n"
            "  darker: {colors: {bg: '#010203', font: '#c0ffee'}}\n",
            encoding="utf-8",
        )
        (self.themes / "alpha.yml").write_text("theme: [\n", encoding="utf-8")

    def start(self, names, *, columns, rows):
        peer, tty = os.openpty()
        self.addCleanup(os.close, peer)
        self.addCleanup(os.close, tty)
        fcntl.ioctl(tty, termios.TIOCSWINSZ, struct.pack("HHHH", rows, columns, 0, 0))
        before = self.input_mode(tty)
        job = subprocess.Popen(
            [sys.executable, "-B", "-c", RUN_PICKER, str(ROOT / "bin"), *names],
            cwd=self.workspace, env=self.env, stdin=tty, stdout=tty, stderr=tty,
        )
        self.addCleanup(self.stop, job)
        return job, peer, tty, before

    def stop(self, job):
        if job.poll() is None:
            job.kill()
        job.wait(timeout=5)

    def input_mode(self, fd):
        settings = termios.tcgetattr(fd)
        settings[3] &= ~getattr(termios, "PENDIN", 0)
        return settings

    def read_until(self, fd, marker):
        deadline = time.monotonic() + 5
        output = bytearray()
        while marker not in output:
            remaining = max(0, deadline - time.monotonic())
            if not select.select([fd], [], [], remaining)[0]:
                self.fail(f"did not receive {marker!r}: {bytes(output)!r}")
            output.extend(os.read(fd, 65536))
        return bytes(output)

    def install_paired_palette(self, *, missing=()):
        roles = (
            "black", "red", "green", "yellow", "blue", "purple", "cyan",
            "white",
        )
        variants = {}
        panel_backgrounds = {}
        pairs = {}
        for variant, green in (("lighter", 40), ("darker", 80)):
            panel_backgrounds[variant] = (150, green, 150)
            colors = {"bg": f"#96{green:02x}96", "font": "white"}
            variants[variant] = {"colors": colors, "palette": {}}
            pairs[variant] = []
            for red, role in enumerate(roles, start=1):
                colors = {
                    "bg": f"#{red:02x}{green:02x}20",
                    "font": f"#{red:02x}{green:02x}f0",
                }
                for channel in ("bg", "font"):
                    if (role, channel) in missing:
                        del colors[channel]
                variants[variant]["palette"][role] = colors
                bg = (red, green, 32) if "bg" in colors else 39 + red
                fg = (red, green, 240) if "font" in colors else 29 + red
                pairs[variant].append((role, bg, fg))
        (self.themes / "full_palette").write_text(
            yaml.safe_dump({"theme": variants}), encoding="utf-8",
        )
        return panel_backgrounds, pairs

    def terminal_cells(self, output):
        cells = {}
        row = column = 1
        background = foreground = None
        for token in re.split(r"(\x1b\[[\d;?]*[A-Za-z])", output.decode()):
            if token.startswith("\x1b["):
                if token.endswith("H"):
                    row, column = map(int, token[2:-1].split(";"))
                elif token.endswith("m"):
                    codes = tuple(map(int, token[2:-1].split(";")))
                    if codes == (0,):
                        background = foreground = None
                    elif codes[:2] == (48, 2):
                        background = codes[2:]
                    elif codes[:2] == (38, 2):
                        foreground = codes[2:]
                    elif 40 <= codes[0] <= 47:
                        background = codes[0]
                    elif 30 <= codes[0] <= 37:
                        foreground = codes[0]
            else:
                for char in token:
                    cells[row, column] = (char, background, foreground)
                    column += 1
        return cells

    # @proves s-m8b5yr
    # {#ut-k6f9q7}
    def test_picker_rejects_redirected_streams_without_drawing(self):
        result = subprocess.run(
            [sys.executable, "-B", "-c", RUN_PICKER, str(ROOT / "bin"), "zeta"],
            cwd=self.workspace, env=self.env, stdin=subprocess.DEVNULL,
            capture_output=True, timeout=5,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"requires an interactive terminal", result.stderr)
        self.assertEqual(result.stdout, b"")

    # @proves s-p8kc5r
    # @proves s-c4tb8w
    # @proves s-k5r9vz
    # @proves s-x8tw4k
    # {#ut-v8y7j4}
    def test_arrow_keys_update_selection_and_draw_real_variant_colors(self):
        job, peer, tty, before = self.start(
            ("zeta", "alpha"), columns=173, rows=50
        )
        output = self.read_until(peer, b"Darker")
        self.assertIn(b"\x1b[?1049h", output)
        self.assertLess(output.index(b"> zeta"), output.index(b"alpha"))
        for index in range(8):
            self.assertIn(f"\x1b[{40 + index}m ".encode(), output)
        for sgr in (
            b"\x1b[38;2;221;238;255m", b"\x1b[48;2;17;34;51m",
            b"\x1b[38;2;192;255;238m", b"\x1b[48;2;1;2;3m",
        ):
            self.assertIn(sgr, output)

        os.write(peer, b"\x1b[B")
        output = self.read_until(peer, b"Preview unavailable")
        self.assertIn(b"> alpha", output)
        os.write(peer, b"\x1bOA")
        self.read_until(peer, b"> zeta")
        os.write(peer, b"\r")
        output = self.read_until(peer, b"PICK:zeta")
        self.assertIn(b"\x1b[?1049l", output)
        self.assertEqual(job.wait(timeout=5), 0)
        self.assertEqual(self.input_mode(tty), before)

    # @proves s-h2t8mv
    # @proves s-q6m4ht
    # {#ut-j3f9k2}
    def test_narrow_picker_uses_the_full_width_and_up_down_to_choose(self):
        names = tuple(f"theme_{index}" for index in range(10))
        for cancel_key in (b"\x1b", b"q"):
            with self.subTest(cancel_key=cancel_key):
                job, peer, tty, before = self.start(names, columns=28, rows=8)
                output = self.read_until(peer, b"Darker")
                self.assertIn(b"Lighter  > theme_0", output)
                self.assertNotIn(b"theme_1", output)
                os.write(peer, b"\x1bOB" * 15)
                self.read_until(peer, b"Lighter  > theme_9")
                os.write(peer, cancel_key)
                output = self.read_until(peer, b"PICK:None")
                self.assertIn(b"\x1b[?1049l", output)
                self.assertEqual(job.wait(timeout=5), 0)
                self.assertEqual(self.input_mode(tty), before)
                self.assertFalse(self.history.exists())
                self.assertFalse((self.workspace / ".tuicolors").exists())

    # @proves s-s7c5nk
    # @proves s-k5r9vz
    # {#ut-b6h3kv}
    def test_picker_draws_all_foreground_and_background_palette_pairs(self):
        backgrounds, pairs = self.install_paired_palette(
            missing=(("black", "bg"), ("red", "font")),
        )
        job, peer, _, _ = self.start(("full_palette",), columns=173, rows=50)
        self.check_page(peer, 50, 173, backgrounds, pairs, slice(None))
        os.write(peer, b"\x1b")
        self.read_until(peer, b"PICK:None")
        self.assertEqual(job.wait(timeout=5), 0)

    def assert_swatch_grid(self, cells, background, colors, bounds):
        top, bottom, left, right = bounds
        panel_rows = {row for (row, _), (_, color, _) in cells.items()
                      if color == background}
        self.assertEqual(panel_rows, set(range(top, bottom + 1)))
        starts = {}
        for label, bg, fg in colors:
            tile = {position for position, (_, bg_cell, fg_cell) in cells.items()
                    if (bg_cell, fg_cell) == (bg, fg)}
            self.assertTrue(tile, label)
            y = min(row for row, _ in tile)
            x = min(column for _, column in tile)
            expected = {(row, column) for row in range(y, y + 5)
                        for column in range(x, x + 30)}
            self.assertEqual(tile, expected)
            for row in range(y, y + 5):
                text = "".join(cells[row, column][0]
                               for column in range(x, x + 30))
                self.assertEqual(text, label.center(30) if row == y + 2
                                 else " " * 30)
            starts.setdefault(y, []).append(x)
            for row in range(y - 2, y + 7):
                for column in range(x - 2, x + 32):
                    if (row, column) not in tile:
                        self.assertEqual(cells[row, column][:2],
                                         (" ", background))
        self.assert_even_gaps(sorted(starts), top + 1, bottom, 5)
        for columns in starts.values():
            self.assert_even_gaps(sorted(columns), left, right, 30)

    def assert_even_gaps(self, starts, first, last, size):
        between = [after - before - size for before, after in
                   zip(starts, starts[1:])]
        gaps = [starts[0] - first, *between, last + 1 - starts[-1] - size]
        self.assertLessEqual(max(gaps) - min(gaps), 1)

    def check_page(self, peer, rows, columns, backgrounds, pairs, items,
                   *, preview_left=33):
        cursor = (f"\x1b[2;{preview_left - 2}H" if preview_left > 1
                  else f"\x1b[1;{columns}H").encode()
        output = self.read_until(peer, cursor)
        cells = self.terminal_cells(output)
        self.assertLess(max(column for _, column in cells), columns)
        split = 1 + (rows + 1) // 2
        bounds = {"lighter": (1, split - 1), "darker": (split, rows)}
        for variant, (top, bottom) in bounds.items():
            ordered = pairs[variant]
            shown = ordered[items]
            self.assert_swatch_grid(cells, backgrounds[variant], shown,
                                    (top, bottom, preview_left, columns - 1))
            for _, bg, fg in set(ordered) - set(shown):
                self.assertFalse(any((bg_cell, fg_cell) == (bg, fg)
                                     for _, bg_cell, fg_cell in cells.values()))
        return output

    # @proves s-g4n7xq
    # @proves s-r6k9qn
    # @proves s-t5v8fb
    # @proves s-v8j3bw
    # {#ut-g3p9zd}
    def test_palette_with_space_fills_both_halves_with_full_size_swatches(self):
        backgrounds, pairs = self.install_paired_palette()
        for rows in (49, 50):
            with self.subTest(rows=rows):
                job, peer, _, _ = self.start(
                    ("full_palette",), columns=173, rows=rows,
                )
                self.check_page(peer, rows, 173, backgrounds, pairs, slice(None))
                os.write(peer, b"\x1b")
                self.read_until(peer, b"PICK:None")
                self.assertEqual(job.wait(timeout=5), 0)

    # @proves s-c8v4nh
    # {#ut-w7c3vm}
    def test_palette_pages_share_full_size_swatches_across_both_previews(self):
        backgrounds, pairs = self.install_paired_palette()
        job, peer, _, _ = self.start(("full_palette",), columns=132, rows=42)
        output = self.check_page(peer, 42, 132, backgrounds, pairs, slice(0, 6))
        self.assertEqual(output.count(b"1/2"), 2)
        os.write(peer, b"\x1b[C")
        output = self.check_page(peer, 42, 132, backgrounds, pairs, slice(6, 8))
        self.assertEqual(output.count(b"2/2"), 2)
        os.write(peer, b"\x1bOD")
        self.check_page(peer, 42, 132, backgrounds, pairs, slice(0, 6))
        os.write(peer, b"\r")
        self.read_until(peer, b"PICK:full_palette")
        self.assertEqual(job.wait(timeout=5), 0)

    # @proves s-g4n7xq
    # @proves s-c8v4nh
    # {#ut-h6n8ps}
    def test_narrow_palette_fills_both_halves_and_pages_without_a_sidebar(self):
        backgrounds, pairs = self.install_paired_palette()
        for columns, preview_left in ((40, 1), (45, 11)):
            with self.subTest(columns=columns):
                job, peer, _, _ = self.start(
                    ("full_palette",), columns=columns, rows=31,
                )
                output = self.check_page(
                    peer, 31, columns, backgrounds, pairs, slice(0, 1),
                    preview_left=preview_left,
                )
                if preview_left == 1:
                    self.assertIn(b"Lighter  > full_palette", output)
                os.write(peer, b"\x1b[C")
                self.check_page(peer, 31, columns, backgrounds, pairs,
                                slice(1, 2), preview_left=preview_left)
                os.write(peer, b"\x1b")
                self.read_until(peer, b"PICK:None")
                self.assertEqual(job.wait(timeout=5), 0)

    # @proves s-y5p7dg
    # {#ut-t4d6kv}
    def test_palette_shows_a_resize_hint_when_a_full_swatch_cannot_fit(self):
        _, pairs = self.install_paired_palette()
        job, peer, _, _ = self.start(("full_palette",), columns=28, rows=20)
        output = self.read_until(peer, b"\x1b[1;28H")
        self.assertEqual(output.count(b"Resize for swatches"), 2)
        cells = self.terminal_cells(output)
        for variant_pairs in pairs.values():
            for _, bg, fg in variant_pairs:
                self.assertFalse(any((bg_cell, fg_cell) == (bg, fg)
                                     for _, bg_cell, fg_cell in cells.values()))
        os.write(peer, b"\x1b")
        self.read_until(peer, b"PICK:None")
        self.assertEqual(job.wait(timeout=5), 0)

    # @proves s-x8tw4k
    # {#ut-c7h4b5}
    def test_terminal_is_restored_after_interruption(self):
        job, peer, tty, before = self.start(("zeta",), columns=40, rows=8)
        self.read_until(peer, b"Darker")
        job.send_signal(signal.SIGINT)
        output = self.read_until(peer, b"PICK:interrupted")
        self.assertIn(b"\x1b[?1049l", output)
        self.assertEqual(job.wait(timeout=5), 0)
        self.assertEqual(self.input_mode(tty), before)
