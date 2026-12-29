import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bin"))

from tuicolors_bootstrap import add_module_paths

add_module_paths()

from tuicolors_config import Config
from tuicolors_monitor import shell_context
from tuicolors_state import selected_state, set_state


class SupportedShellStateTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(workspace.cleanup)
        self.workspace = Path(workspace.name)

    # @proves s-j4f9qx
    # {#it-f5d8mv}
    def test_current_shell_context_filters_other_shell_sessions(self):
        pid = os.getpid()
        context = self.workspace / "tty.context"
        context.write_text(f"{self.workspace}\0{pid}\0\0fish\0")
        directory, shell, foreground, shell_app = shell_context(context, ROOT)
        config = Config(directory)
        set_state(directory, "bash", str(pid), "error")
        set_state(directory, "fish", str(pid + 1), "blocked")
        set_state(directory, "fish", str(pid), "completed-cd")
        set_state(directory, "zsh", str(pid), "error")
        self.assertEqual(
            selected_state(config, shell=shell, shell_app=shell_app, foreground=foreground),
            ("fish", "completed-cd"),
        )
        set_state(directory, "codex", "example", "completed")
        self.assertEqual(
            selected_state(config, shell=shell, shell_app=shell_app, foreground="codex"),
            ("codex", "completed"),
        )
        context.write_text(f"{self.workspace}\0{pid}\0ls\0")
        self.assertEqual(shell_context(context, ROOT), (directory, str(pid), "ls"))
