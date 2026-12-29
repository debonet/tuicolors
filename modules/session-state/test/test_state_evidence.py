import fcntl
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml


ROOT = next(
    parent for parent in Path(__file__).resolve().parents
    if (parent / "bin" / "tuicolors_bootstrap.py").is_file()
)
sys.path.insert(0, str(ROOT / "bin"))

from tuicolors_bootstrap import add_module_paths

add_module_paths()

from tuicolors_config import Config
from tuicolors_state import SHELL_APPS, selected_state, set_state


class StateEvidenceTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(workspace.cleanup)
        self.directory = Path(workspace.name).resolve()
        (self.directory / ".git").mkdir()
        self.config = self.directory / ".tuicolors"
        self.state = self.directory / ".tuicolors-state"
        self.config.write_text("status(completed): {colors: {bg: black}}\n")
        isolation = patch("tuicolors_config.config_sources", return_value=[self.config])
        isolation.start()
        self.addCleanup(isolation.stop)

    # @proves s-tc0116
    # @proves s-tc0119
    # @proves s-tc0120
    # @proves s-tc0156
    # @proves s-tc0159
    # @proves s-tc0194
    # {#ut-q6m8dk}
    def test_app_sessions_are_updated_and_cleared_in_the_separate_state_file(self):
        original = self.config.read_bytes()
        set_state(self.directory, "editor", "shared", "linting")
        set_state(self.directory, "shell", "shared", "working")
        set_state(self.directory, "editor", "shared", "review")
        self.assertEqual(yaml.safe_load(self.state.read_text()), {
            "states": [{"shell": [{"shared": "working"}]},
                       {"editor": [{"shared": "review"}]}],
        })
        set_state(self.directory, "editor", "shared", None)
        self.assertEqual(yaml.safe_load(self.state.read_text()), {
            "states": [{"shell": [{"shared": "working"}]}],
        })
        self.assertEqual(self.config.read_bytes(), original)
        self.assertFalse(self.config.with_suffix(".bak").exists())

    # @proves s-tc0117
    # @proves s-tc0118
    # {#ut-j7z3pa}
    def test_state_replacement_holds_the_lock_and_keeps_open_readers_consistent(self):
        set_state(self.directory, "editor", "one", "linting")
        replace = Path.replace

        def verify_replace(source, target):
            self.assertEqual(target, self.state)
            self.assertEqual(source.parent, target.parent)
            with target.with_name(target.name + ".lock").open("a") as contender:
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(contender, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return replace(source, target)

        with self.state.open() as previous, patch.object(Path, "replace", verify_replace):
            set_state(self.directory, "editor", "one", "completed")
            self.assertEqual(yaml.safe_load(previous), {
                "states": [{"editor": [{"one": "linting"}]}],
            })
        self.assertEqual(yaml.safe_load(self.state.read_text()), {
            "states": [{"editor": [{"one": "completed"}]}],
        })

    # @proves s-a5v8ph
    # {#ut-r6c3mv}
    def test_invalid_yaml_is_reported_without_replacing_the_state_file(self):
        damaged = b"states: [unterminated\n"
        self.state.write_bytes(damaged)
        before = self.state.stat().st_ino
        with self.assertRaisesRegex(ValueError, self.state.name):
            set_state(self.directory, "editor", "one", "completed")
        self.assertEqual(self.state.read_bytes(), damaged)
        self.assertEqual(self.state.stat().st_ino, before)

    # @proves s-j4f9qx
    # @proves s-tc0121
    # @proves s-tc0124
    # @proves s-tc0126
    # {#ut-v8g3sr}
    def test_selection_orders_priorities_and_uses_the_active_shell_and_app(self):
        self.config.write_text(
            "app(editor): {status(linting): {colors: {bg: cyan}}}\n"
        )
        config = Config(self.directory)
        self.assertEqual(selected_state(config), ("", "completed"))
        for shell in sorted(SHELL_APPS):
            with self.subTest(shell=shell):
                others = [{app: [{"other": "blocked"}]} for app in SHELL_APPS]
                rows = [
                    ("review", "blocked"), ("tool", "error"), ("editor", "linting"),
                    ("codex", "working"), (shell, "working-ls"), ("idle", "completed"),
                ]
                for index, expected in enumerate(rows):
                    eligible = [{app: [{"current": state}]} for app, state in rows[index:]]
                    self.state.write_text(yaml.safe_dump({"states": eligible + others}))
                    self.assertEqual(
                        selected_state(config, shell="current", shell_app=shell),
                        expected,
                    )
                self.state.write_text(yaml.safe_dump({"states": [
                    {"editor": [{"current": "linting"}]}, {"review": [{"current": "blocked"}]},
                ]}))
                app, state = selected_state(
                    config, shell="current", shell_app=shell, foreground="editor",
                )
                self.assertEqual((app, state), ("editor", "linting"))
                self.assertEqual(config.for_app(app).color(state), [("cyan", None)])

    # @proves s-tc0125
    # {#ut-m4x2tg}
    def test_latest_state_file_wins_ties(self):
        self.config.write_text(
            "app(editor): {state-file: editor.yml}\n"
            "app(codex): {state-file: codex.yml}\n"
        )
        for app in ("editor", "codex"):
            (self.directory / f"{app}.yml").write_text(
                yaml.safe_dump({"states": [{app: [{"one": "working"}]}]}),
            )
        config = Config(self.directory)
        for latest in ("editor", "codex"):
            with self.subTest(latest=latest):
                for app in ("editor", "codex"):
                    timestamp = 2 if app == latest else 1
                    os.utime(self.directory / f"{app}.yml", (timestamp, timestamp))
                self.assertEqual(selected_state(config), (latest, "working"))
