import hashlib
import os
from pathlib import Path
import pty
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
INSTALL = ROOT / "homebrew/brew-install-tuicolors"


class HomebrewDistributionTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(workspace.cleanup)
        root = Path(workspace.name)
        self.workspace = root
        keg = root / "test keg"
        (keg / "bin").mkdir(parents=True)
        self.log = root / "log"
        brew = root / "brew"
        brew.write_text(
            '#!/bin/sh\nprintf "%s\\n" "$*" >> "$LOG"\n'
            'if [ "$1" = install ]; then exit "$INSTALL_RESULT"; fi\n'
            'printf "%s\\n" "$KEG"\n',
            encoding="utf-8",
        )
        command = keg / "bin/tuicolors"
        command.write_text(
            '#!/bin/sh\nprintf "%s\\n" "$*" >> "$LOG"\n'
            'if [ -t 0 ] && [ -t 1 ]; then printf "terminal\\n" >> "$LOG"; fi\n',
            encoding="utf-8",
        )
        brew.chmod(0o755)
        command.chmod(0o755)
        self.environ = {
            **os.environ, "HOMEBREW_BREW_FILE": str(brew), "LOG": str(self.log),
            "KEG": str(keg), "INSTALL_RESULT": "0",
        }

    # @proves s-u9x7rk
    # {#it-g8q3fr}
    def test_setup_runs_from_the_installed_keg(self):
        master, terminal = pty.openpty()
        try:
            subprocess.run([INSTALL], env=self.environ, stdin=terminal, stdout=terminal,
                           check=True, timeout=5)
        finally:
            os.close(terminal)
            os.close(master)
        self.assertEqual(self.log.read_text().splitlines(), [
            "install debonet/tap/tuicolors", "--prefix debonet/tap/tuicolors", "setup", "terminal",
        ])

    # {#it-g3q8fr}
    def test_failed_brew_install_stops_before_setup(self):
        result = subprocess.run([INSTALL], env={**self.environ, "INSTALL_RESULT": "3"})
        self.assertEqual(result.returncode, 3)
        self.assertEqual(self.log.read_text().splitlines(), ["install debonet/tap/tuicolors"])

    # {#it-j4x7vq}
    def test_tap_preparation_pins_tag_and_archive_checksum(self):
        tap = self.workspace / "tap"
        subprocess.run(["git", "init", "--quiet", tap], check=True)
        archive = b"fixture archive bytes"
        curl = self.workspace / "curl"
        curl.write_text(
            '#!/bin/sh\nprintf "%s\\n" "$5" >> "$LOG"\nprintf "%s" "$ARCHIVE" > "$7"\n',
            encoding="utf-8",
        )
        curl.chmod(0o755)
        subprocess.run(
            [ROOT / "homebrew/prepare-tap", "v3.1.2", tap],
            env={**self.environ, "ARCHIVE": archive.decode(),
                 "PATH": f"{self.workspace}:{os.environ['PATH']}"},
            check=True,
        )
        source_url = "https://github.com/debonet/tuicolors/archive/refs/tags/v3.1.2.tar.gz"
        self.assertEqual(self.log.read_text().strip(), source_url)
        formula = (tap / "Formula/tuicolors.rb").read_text()
        self.assertIn(f'url "{source_url}"', formula)
        self.assertIn('version "3.1.2"', formula)
        self.assertIn(f'sha256 "{hashlib.sha256(archive).hexdigest()}"', formula)
        self.assertTrue(os.access(tap / "cmd/brew-install-tuicolors", os.X_OK))
