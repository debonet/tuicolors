from datetime import datetime, timezone
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bin"))

from tuicolors_bootstrap import add_module_paths

add_module_paths()

from tuicolors_config import Config, serialize_config
from tuicolors_monitor import shell_context
from tuicolors_state import ProcessInfo, selected_state, set_state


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
        config_path = self.workspace / ".tuicolors"
        config_path.write_text(serialize_config({"state-file": ".tuicolors-state"}))
        owners = {"bash": 70001, "fish": 70002, "zsh": 70003, "codex": 70004}
        started = datetime(2000, 1, 1, tzinfo=timezone.utc)
        processes = {
            process: ProcessInfo(app, 1, started) for app, process in owners.items()
        }
        with (
            patch("tuicolors_config.config_sources", return_value=[config_path]),
            patch("tuicolors_state._process_info", side_effect=processes.__getitem__),
        ):
            config = Config(directory)
            set_state(directory, "bash", str(pid), "error", "Build failed",
                      pid=owners["bash"])
            set_state(directory, "fish", str(pid + 1), "blocked", "Waiting for input",
                      pid=owners["fish"])
            set_state(directory, "fish", str(pid), "completed-cd", "cd example",
                      pid=owners["fish"])
            set_state(directory, "zsh", str(pid), "error", "Build failed",
                      pid=owners["zsh"])
            self.assertEqual(selected_state(
                config, shell=shell, shell_app=shell_app, foreground=foreground,
            ), ("fish", "completed-cd"))
            set_state(directory, "codex", "example", "completed", "Explain the code",
                      pid=owners["codex"])
            self.assertEqual(selected_state(
                config, shell=shell, shell_app=shell_app, foreground="codex",
            ), ("codex", "completed"))
        context.write_text(f"{self.workspace}\0{pid}\0ls\0")
        self.assertEqual(shell_context(context, ROOT), (directory, str(pid), "ls"))
