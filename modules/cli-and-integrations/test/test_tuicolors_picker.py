import fcntl
import os
from pathlib import Path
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
            ("zeta", "alpha"), columns=72, rows=12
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

    # @proves s-b6xq7m
    # {#ut-j3f9k2}
    def test_narrow_picker_scrolls_and_stacks_both_previews(self):
        names = tuple(f"theme_{index}" for index in range(10))
        job, peer, _, _ = self.start(names, columns=28, rows=8)
        output = self.read_until(peer, b"Darker")
        self.assertLess(output.index(b"> theme_0"), output.index(b"Lighter"))
        self.assertLess(output.index(b"Lighter"), output.index(b"Darker"))
        os.write(peer, b"\x1bOB" * 15)
        self.read_until(peer, b"> theme_9")
        os.write(peer, b"\x1b")
        output = self.read_until(peer, b"PICK:None")
        self.assertIn(b"\x1b[?1049l", output)
        self.assertEqual(job.wait(timeout=5), 0)
        self.assertFalse(self.history.exists())
        self.assertFalse((self.workspace / ".tuicolors").exists())

    # @proves s-s7c5nk
    # @proves s-xp4f8r
    # {#ut-b6h3kv}
    def test_picker_draws_all_foreground_and_background_palette_pairs(self):
        roles = ("black", "red", "green", "yellow", "blue", "purple", "cyan", "white")
        variants = {}
        pairs = []
        for variant, green in (("lighter", 40), ("darker", 80)):
            palette = {}
            for red, role in enumerate(roles, start=1):
                palette[role] = {"bg": f"#{red:02x}{green:02x}20",
                                 "font": f"#{red:02x}{green:02x}f0"}
                pairs.append(f"\x1b[48;2;{red};{green};32m\x1b[38;2;{red};{green};240m".encode())
            variants[variant] = {"colors": {"bg": "black", "font": "white"},
                                 "palette": palette}
        (self.themes / "full_palette").write_text(yaml.safe_dump({"theme": variants}))
        for columns, rows, label in ((80, 18, b"purple"), (28, 8, b"Pu")):
            with self.subTest(columns=columns, rows=rows):
                job, peer, _, _ = self.start(("full_palette",), columns=columns, rows=rows)
                output = self.read_until(peer, pairs[-1])
                for pair in pairs:
                    self.assertIn(pair, output)
                self.assertEqual(output.count(label), 2)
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
