from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
import io
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import yaml


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))

from tuicolors_bootstrap import ROOT, add_module_paths

add_module_paths()

import tuicolors_cli
from tuicolors_config import config_sources, set_theme
from tuicolors_files import VERSION


class ThemeHistoryTests(unittest.TestCase):
    def setUp(self):
        (ROOT / "tmp").mkdir(exist_ok=True)
        temporary = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name).resolve()
        (self.directory / ".git").mkdir()
        self.home = self.directory / "home"
        self.home.mkdir()
        self.project = self.directory / "project"
        self.project.mkdir()
        self.config = self.project / ".tuicolors"
        self.themes = self.directory / "config" / "tuicolors" / "themes"
        self.themes.mkdir(parents=True)
        self.state_home = self.directory / "state"
        self.history = self.state_home / "tuicolors" / "theme-history"

        env = patch.dict(os.environ, {
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.directory / "config"),
            "XDG_STATE_HOME": str(self.state_home),
        })
        env.start()
        self.addCleanup(env.stop)
        sources = patch("tuicolors_config.config_sources", side_effect=self.sources)
        sources.start()
        self.addCleanup(sources.stop)
        self.shared = self.directory / "shared"
        self.shared.mkdir()
        shared = patch("tuicolors_themes.SHARED_THEME_DIRS", (self.shared,))
        shared.start()
        self.addCleanup(shared.stop)

    def sources(self, directory, user_config=None):
        return [path for path in config_sources(directory, user_config)
                if path.is_relative_to(self.directory)]

    def install(self, name, content="state(working): {colors: {bg: blue}}\n"):
        (self.themes / f"{name}").write_text(content)

    def invoke(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            status = tuicolors_cli.main(list(args))
        return status, stdout.getvalue(), stderr.getvalue()

    # @proves s-n6mp2v
    # @proves s-a8wn4m
    # {#it-hwtckn}
    def test_set_named_and_random_record_the_applied_theme(self):
        self.install("alpha")
        self.install("beta")
        self.assertEqual(self.invoke("set", "theme", "alpha", "in", str(self.project)), (0, "", ""))
        history = yaml.safe_load(self.history.read_text())
        self.assertEqual(set(history), {"alpha"})
        self.assertIs(type(history["alpha"]), int)

        with patch("tuicolors_config.choice", return_value="beta"):
            result = self.invoke("set", "theme", "random", "in", str(self.project))
        self.assertEqual(result, (0, "beta\n", ""))
        recent = yaml.safe_load(self.history.read_text())
        self.assertEqual(recent["alpha"], history["alpha"])
        self.assertGreater(recent["beta"], recent["alpha"])
        self.assertNotIn("theme-history", self.config.read_text())
        unchanged = self.config.read_bytes()
        self.assertEqual(self.invoke("set", "theme", "beta", "in", str(self.project)), (0, "", ""))
        self.assertGreater(yaml.safe_load(self.history.read_text())["beta"], recent["beta"])
        self.assertEqual(self.config.read_bytes(), unchanged)

        with patch.dict(os.environ):
            os.environ.pop("XDG_STATE_HOME", None)
            self.assertEqual(self.invoke("set", "theme", "alpha", "in", str(self.project)), (0, "", ""))
        fallback = self.home / ".local" / "state" / "tuicolors" / "theme-history"
        self.assertEqual(set(yaml.safe_load(fallback.read_text())), {"alpha"})

    # @proves s-k3qy6f
    # @proves s-y5rc8m
    # @proves s-w2gv9n
    # @proves s-f3mn5p
    # @proves s-v6h2nd
    # @proves s-x4r8kf
    # @proves s-g5kd7x
    # @proves s-u8pb2h
    # {#it-jjicqt}
    def test_picker_orders_installed_themes_and_applies_the_chosen_scope(self):
        for name in ("zulu", "beta", "alpha", "unused", "random", "never"):
            self.install(name)
        (self.shared / "shipped").write_text("state(working): {colors: {bg: red}}\n")
        self.history.parent.mkdir(parents=True)
        self.history.write_text("zulu: 30\nbeta: 10\nalpha: 10\nuninstalled: 40\n")
        pick = Mock(return_value="random")
        with patch.dict(sys.modules, {"tuicolors_picker": SimpleNamespace(pick_theme=pick)}):
            result = self.invoke("pick", "dir(.).app(codex).theme",
                                 "in", str(self.project))
        self.assertEqual(result, (0, "", ""))
        pick.assert_called_once_with(
            ["zulu", "alpha", "beta", "never", "random", "shipped", "unused"], self.project
        )
        self.assertEqual(yaml.safe_load(self.config.read_text()), {
            "version": VERSION,
            "rules": {"dir(.)": [{"app(codex)": [{"include": "theme(random)"}]}]},
        })
        self.assertGreater(yaml.safe_load(self.history.read_text())["random"], 30)

    # @proves s-j9cw3m
    # @proves s-n5zx7f
    # {#it-icdpny}
    def test_picker_filters_theme_names_before_sorting_and_applying_scope(self):
        for name in ("coolors_amber", "coolors_alpine", "coolors_azure",
                     "coolors_blue", "coolors_coral", "other"):
            self.install(name)
        self.history.parent.mkdir(parents=True)
        self.history.write_text("coolors_azure: 30\ncoolors_blue: 10\ncoolors_coral: 60\nother: 50\n")
        pick = Mock(return_value="coolors_amber")
        with patch.dict(sys.modules, {"tuicolors_picker": SimpleNamespace(pick_theme=pick)}):
            result = self.invoke("pick", "dir(.).app(editor).theme",
                                 "coolors_[ab]*", "in", str(self.project))
        self.assertEqual(result, (0, "", ""))
        pick.assert_called_once_with(
            ["coolors_azure", "coolors_blue", "coolors_alpine", "coolors_amber"],
            self.project,
        )
        self.assertEqual(yaml.safe_load(self.config.read_text()), {
            "version": VERSION,
            "rules": {"dir(.)": [{"app(editor)": [{"include": "theme(coolors_amber)"}]}]},
        })
        self.assertGreater(yaml.safe_load(self.history.read_text())["coolors_amber"], 60)

    # @proves s-v9cn5r
    # @proves s-q8b2dx
    # {#it-nhr6sf}
    def test_no_matching_themes_does_not_launch_picker_or_change_files(self):
        pick = Mock(return_value=None)
        with patch.dict(sys.modules, {"tuicolors_picker": SimpleNamespace(pick_theme=pick)}):
            self.assertEqual(
                self.invoke("pick", "theme", "in", str(self.project)),
                (1, "", "tuicolors: no themes are installed\n"),
            )
            self.assertFalse(self.config.exists())
            self.assertFalse(self.history.exists())

            self.install("coolors_azure")
            self.assertEqual(
                self.invoke("set", "theme", "coolors_azure", "in", str(self.project)),
                (0, "", ""),
            )
            before = self.config.read_bytes(), self.history.read_bytes()
            for pattern in ("COOLORS_*", "missing*"):
                with self.subTest(pattern=pattern):
                    status, output, error = self.invoke(
                        "pick", "theme", pattern, "in", str(self.project)
                    )
                    self.assertEqual((status, output), (1, ""))
                    self.assertIn("no installed themes match", error)
                    self.assertIn(pattern, error)
                    self.assertEqual((self.config.read_bytes(), self.history.read_bytes()), before)
        pick.assert_not_called()

    # @proves s-d7zh4n
    # @proves s-tc0096
    # {#it-6mr18b}
    def test_cancelled_and_invalid_picks_do_not_update_config_or_history(self):
        self.install("good")
        self.install("bad", "include: no_such_theme\n")
        self.assertEqual(self.invoke("set", "theme", "good", "in", str(self.project)), (0, "", ""))
        before = self.config.read_bytes(), self.history.read_bytes()

        for name, expected_status in ((None, 0), ("bad", 1)):
            with self.subTest(name=name):
                picker = SimpleNamespace(pick_theme=Mock(return_value=name))
                with patch.dict(sys.modules, {"tuicolors_picker": picker}):
                    status, _, error = self.invoke("pick", "theme", "in", str(self.project))
                self.assertEqual(status, expected_status, error)
                self.assertEqual((self.config.read_bytes(), self.history.read_bytes()), before)

        fault = self.directory / "unavailable"
        fault.write_text("not a state directory")
        self.install("other")
        with patch.dict(os.environ, {"XDG_STATE_HOME": str(fault)}):
            self.assertEqual(self.invoke("set", "theme", "other", "in", str(self.project))[0], 1)
        self.assertEqual((self.config.read_bytes(), self.history.read_bytes()), before)

    # @proves s-n6mp2v
    # {#it-3zuz3j}
    def test_concurrent_applications_retain_each_theme_history_entry(self):
        names = ("first", "second", "third", "fourth")
        projects = [self.project / name for name in names]
        for name, project in zip(names, projects):
            self.install(name)
            project.mkdir()

        with ThreadPoolExecutor(max_workers=len(names)) as workers:
            results = list(workers.map(
                lambda pair: set_theme(pair[0], "*", None, pair[1]),
                zip(projects, names),
            ))
        self.assertEqual(results, list(names))
        self.assertEqual(set(yaml.safe_load(self.history.read_text())), set(names))
