import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))

from tuicolors_bootstrap import ROOT, add_module_paths

add_module_paths()

from tuicolors_themes import ThemeResolver


CLI = ROOT / "bin" / "tuicolors"


def palette(color):
    return f"- state(working): {{colors: {{bg: {color}}}}}\n"


class ThemePackTests(unittest.TestCase):
    def setUp(self):
        (ROOT / "tmp").mkdir(exist_ok=True)
        workspace = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(workspace.cleanup)
        self.workspace = Path(workspace.name).resolve()
        self.pack = self.workspace / "local themes"
        self.pack.mkdir()
        config_home = self.workspace / "config"
        self.installed = config_home / "tuicolors" / "themes"
        self.env = os.environ | {"XDG_CONFIG_HOME": str(config_home)}
        self.bundled = set(self.cli("theme", "list").stdout.splitlines())

    def cli(self, *arguments, ok=True):
        result = subprocess.run(
            [sys.executable, "-B", CLI, *arguments],
            cwd=self.workspace, env=self.env, capture_output=True,
            text=True, timeout=10,
        )
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return result

    def put_theme(self, file, content):
        source = self.pack / file
        source.write_text(content, encoding="utf-8")
        return source

    def listed(self):
        names = self.cli("theme", "list").stdout.splitlines()
        self.assertTrue(self.bundled <= set(names))
        return [name for name in names if name not in self.bundled]

    # @proves s-h5xy9z
    # @proves s-f8nd6q
    # @proves s-c9qy2h
    # {#it-p7k5x2}
    def test_install_update_and_resolve_pack_themes_by_name(self):
        self.put_theme("ocean.yaml", "include: reef\n")
        reef = self.put_theme("reef.yml", palette("teal"))
        self.put_theme("README.md", "These two themes are one pack.")
        self.cli("theme", "install", str(reef))
        self.assertEqual(self.listed(), ["reef"])
        description = self.cli("describe", "theme", "reef").stdout
        self.cli("theme", "install", "--replace", str(self.pack))
        self.assertEqual(self.listed(), ["ocean", "reef"])
        self.assertEqual(self.cli("describe", "theme", "reef").stdout, description)

        config = self.workspace / ".tuicolors"
        config.write_text("include: ocean\n", encoding="utf-8")
        reef.write_text(palette("orange"), encoding="utf-8")
        self.cli("theme", "install", "--replace", str(self.pack))
        self.assertEqual(config.read_text(encoding="utf-8"), "include: ocean\n")
        with patch.dict(os.environ, self.env):
            rule, reef_theme, ocean_theme = ThemeResolver().expand({"include": "ocean"}, config)
        self.assertEqual(rule.key, "state(working)")
        self.assertEqual(rule.value, {"colors": {"bg": "orange"}})
        self.assertEqual((reef_theme.value, ocean_theme.value),
                         ({"name": "reef"}, {"name": "ocean"}))

        description = self.cli("describe", "theme", "reef").stdout
        self.cli("theme", "uninstall", "reef")
        self.cli("theme", "install", str(reef))
        self.assertEqual(self.cli("describe", "theme", "reef").stdout, description)

    # @proves s-h5xy9z
    # {#it-h2j6v4}
    def test_preflight_duplicate_source_names_before_install(self):
        self.put_theme("reef.yml", palette("teal"))
        self.put_theme("reef.yaml", palette("orange"))
        error = self.cli("theme", "install", str(self.pack), ok=False).stderr
        for phrase in ("duplicate", "reef.yml", "reef.yaml"):
            self.assertIn(phrase, error)
        self.assertEqual(self.listed(), [])

    # @proves s-h5xy9z
    # {#it-m1r8n7}
    def test_preflight_invalid_yaml_and_existing_names_before_install(self):
        reef = self.put_theme("reef.yml", palette("teal"))
        self.cli("theme", "install", str(reef))
        self.put_theme("ocean.yml", "include: reef\n")
        reef.write_text(palette("orange"), encoding="utf-8")
        error = self.cli("theme", "install", str(self.pack), ok=False).stderr
        self.assertIn("theme 'reef' is already installed; use --replace", error)
        self.assertEqual(self.listed(), ["reef"])

        invalid = self.put_theme("surf.yml", "theme: [\n")
        error = self.cli(
            "theme", "install", "--replace", str(self.pack), ok=False
        ).stderr
        self.assertIn(str(invalid), error)
        self.assertEqual(self.listed(), ["reef"])
        self.assertEqual((self.installed / "reef").read_text(), palette("teal"))

    # @proves s-h5xy9z
    # {#it-d9w3c5}
    def test_empty_pack_reports_no_yaml_files(self):
        self.put_theme("README.md", "Add a YAML theme here.")
        error = self.cli("theme", "install", str(self.pack), ok=False).stderr
        self.assertIn("no named theme files", error)
        self.assertEqual(self.listed(), [])
