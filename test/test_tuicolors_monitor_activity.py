from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))

from tuicolors_bootstrap import ROOT, add_module_paths

add_module_paths()

import tuicolors_monitor as monitor


@dataclass(frozen=True)
class Step:
    time: float
    state: str = "blocked"
    directory: str = "first"
    app: str = "zsh"
    config: int = 0
    state_change: int = 0
    output: int = 0
    input: bool = False


class MonitorActivityTests(unittest.TestCase):
    def setUp(self):
        self.directory = ROOT / "tmp"
        self.source_path = self.directory / ".tuicolors"
        self.state_path = self.directory / ".tuicolors-state"
        animated = {
            "bg": [("#110000", 0.1), ("#220000", 0.1)],
            "font": [("#eeeeee", 0.1), ("#dddddd", 0.1)],
        }
        palette = {
            "blocked": animated,
            "custom": animated,
            "completed": {"bg": [("#000010", None)]},
            "completed-ls": {"bg": [("#000020", None)]},
            "error": {"bg": [("#000030", None)]},
            "working": {"bg": [("#cacaca", None)]},
            "working-ls": {"bg": [("#cbcbcb", None)]},
            "working-other": {"bg": [("#cdcdcd", None)]},
        }
        self.palettes = {
            0: palette,
            1: {**palette, "blocked": {
                **animated, "bg": [("#001100", 0.1), ("#002200", 0.1)],
            }},
            2: {**palette, "blocked": {
                "bg": [("#000011", None)], "font": [("#eeeeee", None)],
            }},
        }

    def run_steps(self, steps):
        writes, watchers = [], []
        current = None
        steps = iter(steps)

        def poll(_):
            nonlocal current
            step = next(steps, None)
            if step is None:
                return [(9, 16)]
            current = step
            return []

        def config(directory):
            palette = self.palettes[current.config]
            return SimpleNamespace(
                directory=directory, sources=[self.source_path],
                themes=SimpleNamespace(stamps={}),
                state_paths=lambda: [self.state_path],
                for_app=lambda app: SimpleNamespace(
                    color=lambda state, *, channel: palette.get(state, {}).get(channel)
                ),
            )

        def stamp(paths):
            if paths == [self.source_path]:
                return [current.config]
            if paths == [self.state_path]:
                return [current.app, current.state, current.state_change]
            return []

        def watch_input(fd):
            self.assertEqual(fd, 9)
            watch = Mock(side_effect=lambda: current.input)
            watchers.append(watch)
            return watch

        terminal = SimpleNamespace(
            set_background=lambda fd, color: writes.append((current.time, "bg", color)),
            set_foreground=lambda fd, color: writes.append((current.time, "font", color)),
            start_repaint=Mock(return_value=None),
            watch_input=watch_input,
        )
        with ExitStack() as stack:
            stack.enter_context(patch.object(monitor, "Config", side_effect=config))
            stack.enter_context(patch.object(monitor, "stamp", side_effect=stamp))
            stack.enter_context(patch.object(
                monitor, "config_sources", return_value=[self.source_path]
            ))
            stack.enter_context(patch.object(
                monitor, "shell_context",
                side_effect=lambda *args: (self.directory / current.directory, None, None),
            ))
            stack.enter_context(patch.object(
                monitor, "selected_state", side_effect=lambda *args, **kwargs: (
                    current.app, current.state
                )
            ))
            stack.enter_context(patch.object(
                monitor.select, "poll", return_value=SimpleNamespace(
                    register=Mock(), poll=poll
                )
            ))
            stack.enter_context(patch.object(monitor.os, "isatty", return_value=True))
            stack.enter_context(patch.object(
                monitor.os, "fstat",
                side_effect=lambda fd: SimpleNamespace(st_mtime_ns=current.output),
            ))
            stack.enter_context(patch.object(
                monitor.time, "monotonic", side_effect=lambda: current.time
            ))
            stack.enter_context(patch.object(monitor.time, "sleep"))
            monitor.monitor(9, 10, self.directory, self.directory / "context", terminal)
        return writes, watchers

    # @proves s-b9s6gf
    # @proves s-n3z8wd
    # @proves s-m8f5qj
    # {#it-hahwrl}
    def test_input_freezes_first_colors_until_the_applied_context_changes(self):
        for context in ({"directory": "second"}, {"app": "codex"}, {"state": "custom"}):
            with self.subTest(context=context):
                writes, watchers = self.run_steps([
                    Step(0), Step(0.11), Step(0.22, output=1), Step(0.33, output=2),
                    Step(0.35, input=True), Step(0.46), Step(0.56, config=1),
                    Step(0.67, config=1, state_change=1),
                    Step(0.78, **context), Step(0.90, **context),
                ])
                self.assertEqual(writes, [
                    (0, "bg", "#110000"), (0, "font", "#eeeeee"),
                    (0.11, "bg", "#220000"), (0.11, "font", "#dddddd"),
                    (0.22, "bg", "#110000"), (0.22, "font", "#eeeeee"),
                    (0.33, "bg", "#220000"), (0.33, "font", "#dddddd"),
                    (0.35, "bg", "#110000"), (0.35, "font", "#eeeeee"),
                    (0.56, "bg", "#001100"),
                    (0.78, "bg", "#110000"), (0.78, "font", "#eeeeee"),
                    (0.90, "bg", "#220000"), (0.90, "font", "#dddddd"),
                ])
                self.assertEqual(len(watchers), 2)
                for watch in watchers:
                    watch.close.assert_called_once_with()

    # @proves s-g5v7rn
    # @proves s-k7tc9x
    # @proves s-h2q6wp
    # @proves s-v4z8dt
    # {#it-98hfm5}
    def test_working_delays_survive_refreshes_and_cancel_on_new_selections(self):
        writes, watchers = self.run_steps([
            Step(0, "completed"), Step(0.02, "working-ls"),
            Step(0.04, "completed-ls"), Step(0.05, "working-ls"),
            Step(0.12, "error"), Step(0.13, "working"),
            Step(0.31, "working-other"), Step(0.34, "working-other"),
            Step(0.49, "working-other", config=1, state_change=1, output=1),
            Step(0.509, "working-other", config=1),
            Step(0.51, "working-other", config=1),
        ])
        self.assertEqual(writes, [
            (0, "bg", "#000010"), (0.04, "bg", "#000020"),
            (0.12, "bg", "#000030"), (0.51, "bg", "#cdcdcd"),
        ])
        self.assertEqual(watchers, [])

    # @proves s-b9s6gf
    # {#it-0m92o4}
    def test_watcher_is_closed_when_animation_is_removed_or_monitor_exits(self):
        _, watchers = self.run_steps([
            Step(0), Step(0.06, config=2), Step(0.14, config=2), Step(0.21),
        ])
        self.assertEqual(len(watchers), 2)
        self.assertEqual(watchers[0].call_count, 1)
        self.assertEqual(watchers[1].call_count, 0)
        for watch in watchers:
            watch.close.assert_called_once_with()
