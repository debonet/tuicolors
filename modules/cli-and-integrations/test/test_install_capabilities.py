from contextlib import redirect_stderr
import io
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


bootstrap = next(
    parent / "bin" for parent in Path(__file__).resolve().parents
    if (parent / "bin" / "tuicolors_bootstrap.py").is_file()
)
sys.path.insert(0, str(bootstrap))

from tuicolors_bootstrap import ROOT, add_module_paths

add_module_paths()

import tuicolors_cli as cli
from tuicolors_install_warnings import (
    installed_theme_effects, warn_install_effects,
)


class InstallCapabilityTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(workspace.cleanup)
        self.home = Path(workspace.name)
        self.pack = self.home / "pack"
        self.pack.mkdir()
        self.registry = self.home / "config/tuicolors"
        environment = patch.dict(os.environ, {
            "HOME": str(self.home),
            "TERM_PROGRAM": "Ghostty",
            "XDG_CONFIG_HOME": str(self.home / "config"),
            "XDG_STATE_HOME": str(self.home / "state"),
        }, clear=True)
        environment.start()
        self.addCleanup(environment.stop)

    def write(self, directory, name, content):
        path = directory / name
        path.write_text(content, encoding="utf-8")
        return path

    def invoke(self, *args, adapter=("ghostty", SimpleNamespace())):
        errors = io.StringIO()
        with patch.object(cli, "current_terminal_adapter", return_value=adapter):
            with redirect_stderr(errors):
                status = cli.main(list(map(str, args)))
        return status, errors.getvalue()

    # @proves s-p7t4j2
    # {#ut-b7q4fw}
    def test_pack_warns_for_effects_once_even_with_repeated_includes(self):
        self.write(
            self.pack, "art.yml",
            "- include: missing\n"
            "- theme:\n    lighter: {wallpaper: image.png}\n"
            "- include: nested\n",
        )
        self.write(self.pack, "nested.yml", "include: art\n")
        self.write(self.pack, "mixed.yml", "dir(*):\n  app(codex):\n"
                   "    status(blocked): {shader: soft_glow}\n"
                   "    include: nested\n")
        status, errors = self.invoke("theme", "install", self.pack)
        self.assertEqual(status, 0)
        self.assertEqual(len(errors.splitlines()), 2)
        self.assertRegex(errors, r"(?i)warning:.*ghostty.*wallpaper|"
                         r"warning:.*wallpaper.*ghostty")
        self.assertRegex(errors, r"(?i)warning:.*ghostty.*shader|"
                         r"warning:.*shader.*ghostty")
        self.assertTrue((self.registry / "themes/mixed.yml").is_file())
        self.assertTrue(any((self.home / "state/tuicolors").iterdir()))
        self.assertEqual(self.invoke("theme", "install", "--replace", self.pack),
                         (0, ""))
        shader = self.write(self.pack, "soft_glow.glsl", "void main() {}\n")
        self.assertEqual(self.invoke("shader", "install", shader), (0, ""))

    # @proves s-p7t4j2
    # {#ut-gf7n4q}
    def test_single_theme_warns_for_an_installed_constituent(self):
        inner = self.write(self.pack, "inner.yml",
                           "status(working): {shader: soft_glow}\n")
        outer = self.write(self.pack, "outer.yaml",
                           "app(codex):\n  theme: inner\n")
        with patch.dict(os.environ, {"TERM_PROGRAM": ""}):
            self.assertEqual(self.invoke("theme", "install", inner, adapter=None),
                             (0, ""))
        status, errors = self.invoke("theme", "install", outer)
        self.assertEqual(status, 0)
        self.assertIn("shader", errors)

    # @proves s-y6h9v2
    # {#ut-x5n7px}
    def test_successful_shader_install_warns_once_per_terminal_kind(self):
        del os.environ["XDG_STATE_HOME"]
        shader = self.write(self.pack, "soft_glow.glsl", "void main() {}\n")
        failed, errors = self.invoke("shader", "install", self.pack / "no.glsl")
        self.assertEqual(failed, 1)
        self.assertNotIn("warning", errors)
        status, errors = self.invoke("shader", "install", shader)
        self.assertEqual(status, 0)
        self.assertIn("ghostty", errors.lower())
        self.assertIn("shader", errors)
        self.assertTrue(any((self.home / ".local/state/tuicolors").iterdir()))
        self.assertEqual(self.invoke("shader", "install", "--replace", shader),
                         (0, ""))
        with patch.dict(os.environ, {"TERM_PROGRAM": "iTerm.app"}):
            status, errors = self.invoke("shader", "install", "--replace",
                                         shader, adapter=None)
        self.assertEqual(status, 0)
        self.assertIn("iterm.app", errors.lower())
        self.assertIn("shader", errors)

    # @proves s-p7t4j2
    # {#ut-f6q7nv}
    def test_effect_collection_follows_resolvable_constituents(self):
        themes = self.registry / "themes"
        themes.mkdir(parents=True)
        self.write(themes, "outer.yml", "app(codex):\n"
                   "  - include: missing\n  - include: inner\n")
        self.write(themes, "inner.yml", "- include: outer\n"
                   "- theme: {darker: {wallpaper: art.png}}\n"
                   "- status(blocked): {shader: glow}\n")
        self.assertEqual(set(installed_theme_effects(["outer"])),
                         {"wallpaper", "shader"})

    # @proves s-t5y4c8
    # @proves s-r6j4x9
    # {#ut-n4a9rx}
    def test_warning_state_distinguishes_terminal_kinds_and_effects(self):
        terminal = ("ghostty", SimpleNamespace())
        errors = io.StringIO()
        with redirect_stderr(errors):
            warn_install_effects(terminal, ("wallpaper",))
            warn_install_effects(terminal, ("wallpaper", "shader"))
            warn_install_effects(("other", None), ("wallpaper",))
        self.assertEqual(errors.getvalue().splitlines(), [
            "tuicolors: warning: live wallpaper changes are unavailable in "
            "ghostty",
            "tuicolors: warning: live shader changes are unavailable in "
            "ghostty",
            "tuicolors: warning: live wallpaper changes are unavailable in "
            "other",
        ])
        self.assertTrue(any((self.home / "state/tuicolors").iterdir()))

    # @proves s-m9n4x7
    # {#ut-s7p3br}
    def test_unknown_and_capable_terminals_install_silently(self):
        theme = self.write(self.pack, "art.yml",
                           "status(blocked): {wallpaper: image.png}\n")
        shader = self.write(self.pack, "soft_glow.glsl", "void main() {}\n")
        capable = ("capable", SimpleNamespace(
            set_wallpaper=lambda fd, image: None,
            set_shader=lambda fd, name: None,
        ))
        self.assertEqual(self.invoke("theme", "install", theme, adapter=capable),
                         (0, ""))
        self.assertEqual(self.invoke("shader", "install", shader, adapter=capable),
                         (0, ""))
        del os.environ["TERM_PROGRAM"]
        self.assertEqual(self.invoke("theme", "install", "--replace", theme,
                                     adapter=None), (0, ""))
        self.assertEqual(self.invoke("shader", "install", "--replace", shader,
                                     adapter=None), (0, ""))
        self.assertFalse((self.home / "state").exists())
