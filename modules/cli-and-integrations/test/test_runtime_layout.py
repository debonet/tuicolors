from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[3]
APP_SOURCE = ROOT / "modules/cli-and-integrations/src"


class RuntimeLayoutTests(unittest.TestCase):
    def run_python(self, code, directory, *args):
        subprocess.run([sys.executable, "-B", "-c", code, *map(str, args)],
                       cwd=directory, check=True, capture_output=True, timeout=10)

    # @proves s-j9v2zn
    # {#ut-h6w9mr}
    def test_bootstrap_adds_runtime_paths_relative_to_installation(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "tmp") as directory:
            self.run_python(
                """
import importlib.util
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import tuicolors_bootstrap as bootstrap
bootstrap.add_module_paths()
bootstrap.add_module_paths()
expected = bootstrap.ROOT / "modules/configuration-and-color-rules/src"
actual = Path(importlib.util.find_spec("tuicolors_config").origin)
assert actual.parent == expected
assert expected.parent.parent.parent != Path.cwd()
assert sys.path.count(str(expected)) == 1
""",
                directory, ROOT / "bin",
            )

    # @proves s-q6k3rv
    # {#ut-r8m4hq}
    def test_app_package_discovers_an_independent_integration(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "tmp") as directory:
            package = Path(directory) / "tuicolors_apps"
            shutil.copytree(APP_SOURCE / "tuicolors_apps", package,
                            ignore=shutil.ignore_patterns("__pycache__"))
            (package / "trial_app.py").write_text(
                'def configure(executable, *, install):\n    return executable, install\n',
                encoding="utf-8",
            )
            self.run_python(
                """
import sys
sys.path.insert(0, sys.argv[1])
from tuicolors_bootstrap import add_module_paths
add_module_paths()
sys.path.insert(0, sys.argv[2])
from tuicolors_apps import APP_NAMES, app_module
assert {"codex", "trial_app"} <= set(APP_NAMES)
assert app_module("codex").__name__ == "tuicolors_apps.codex"
assert app_module("trial_app").configure("tuicolors", install=True) == ("tuicolors", True)
""",
                directory, ROOT / "bin", directory,
            )

    # @proves s-q6k3rv
    # {#ut-n6v3by}
    def test_codex_package_exposes_its_installer(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "tmp") as directory:
            self.run_python(
                """
import sys
sys.path.insert(0, sys.argv[1])
from tuicolors_bootstrap import add_module_paths
add_module_paths()
from tuicolors_apps import codex
from tuicolors_apps.codex import install
assert codex.configure is install.configure
assert codex.hook is install.hook
""",
                directory, ROOT / "bin",
            )
