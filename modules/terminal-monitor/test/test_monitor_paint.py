from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


ROOT = next(
    parent for parent in Path(__file__).resolve().parents
    if (parent / "bin" / "tuicolors_bootstrap.py").is_file()
)
sys.path.insert(0, str(ROOT / "bin"))

from tuicolors_bootstrap import add_module_paths

add_module_paths()

import tuicolors_monitor as monitor


@dataclass(frozen=True)
class Step:
    time: float
    state: str = "completed"
    app: str = "shell"
    foreground: str = ""
    revision: int = 0
    input: bool = False
    output: int = 0


class TerminalPaintTests(unittest.TestCase):
    def timeline(self, steps, palettes, *, application=None, separate_repaint=True):
        directory = ROOT / "tmp"
        context = directory / "terminal.context"
        source = directory / ".tuicolors"
        state = directory / ".tuicolors-state"
        nested = directory / "nested-theme.yml"
        writes, observed_apps, errors = [], [], []
        current = None
        clock = iter(steps)

        def poll(timeout):
            nonlocal current
            current = next(clock, None)
            return current is None

        def load(directory):
            palette = palettes[current.revision]
            if isinstance(palette, Exception):
                raise palette

            def for_app(app):
                if application is not None:
                    self.assertEqual(app, application)
                return SimpleNamespace(
                    color=lambda status, *, channel: palette.get(status, {}).get(channel)
                )

            return SimpleNamespace(
                directory=directory, sources=[source],
                themes=SimpleNamespace(stamps={nested: current.revision}),
                state_paths=lambda: {state}, for_app=for_app,
            )

        def stamp(paths):
            values = {
                source: 0, nested: current.revision, context: current.foreground,
                state: (current.app, current.state),
            }
            return [values[path] for path in paths]

        def select_state(config, *, observed_app, **context):
            observed_apps.append(observed_app)
            return current.app, current.state

        terminal = SimpleNamespace(
            set_background=lambda fd, color: writes.append((current.time, "bg", color)),
            set_foreground=lambda fd, color: writes.append((current.time, "font", color)),
        )
        if separate_repaint:
            terminal.start_repaint = lambda fd, lock: writes.append((current.time, "repaint", None))
        watch = SimpleNamespace(
            observed=lambda: current.input, start=Mock(), close=Mock(),
        )
        with ExitStack() as stack:
            stack.enter_context(patch.object(monitor, "Config", side_effect=load))
            stack.enter_context(patch.object(monitor, "config_sources", return_value=[source]))
            stack.enter_context(patch.object(monitor, "stamp", side_effect=stamp))
            stack.enter_context(patch.object(monitor, "shell_context", side_effect=lambda *_: (
                directory, "1", current.foreground,
            )))
            stack.enter_context(patch.object(monitor, "selected_state", side_effect=select_state))
            stack.enter_context(patch.object(monitor, "log_error", side_effect=errors.append))
            stack.enter_context(patch.object(monitor.os, "fstat", side_effect=lambda _: (
                SimpleNamespace(st_mtime_ns=current.output)
            )))
            stack.enter_context(patch.object(monitor.time, "monotonic", side_effect=lambda: current.time))
            stack.enter_context(patch.object(monitor.time, "sleep"))
            monitor.paint_terminal(9, 10, directory, context, terminal,
                                   SimpleNamespace(poll=poll), watch)
        return writes, observed_apps, errors

    # @proves s-tc0002
    # @proves s-tc0009
    # @proves s-v5hc8q
    # @proves s-v3n8kp
    # @proves s-tc0012
    # {#ut-k7w4fn}
    def test_writes_both_colors_immediately_then_repaints_and_restores_font(self):
        palette = {"completed": {"bg": [("black", None)], "font": [("white", None)]}}
        no_font = {"completed": {"bg": [("red", None)]}}
        steps = [Step(0.0), Step(0.1, revision=1), Step(0.59, revision=1),
                 Step(0.6, revision=1), Step(0.7, revision=2)]
        writes, _, _ = self.timeline(steps, {0: {}, 1: palette, 2: no_font})
        self.assertEqual(writes, [
            (0.1, "bg", "#000000"), (0.1, "font", "#ffffff"),
            (0.6, "repaint", None), (0.7, "bg", "#ff0000"), (0.7, "font", None),
        ])
        writes, _, _ = self.timeline(steps, {0: {}, 1: palette, 2: no_font}, separate_repaint=False)
        self.assertEqual(writes, [
            (0.1, "bg", "#000000"), (0.1, "font", "#ffffff"),
            (0.7, "bg", "#ff0000"), (0.7, "font", None),
        ])

    # @proves s-b9s6gf
    # @proves s-n3z8wd
    # @proves s-m8f5qj
    # @proves s-tc0053
    # {#ut-m7j9rb}
    def test_tracks_advance_independently_and_freeze_only_on_input(self):
        palette = {
            state: {
                "bg": [("red", 0.1), ("green", 0.1)],
                "font": [("white", 0.2), ("blue", 0.2)],
            } for state in ("blocked", "custom")
        }
        writes, _, _ = self.timeline(
            [
                Step(0.0, "blocked"), Step(0.11, "blocked", output=1),
                Step(0.22, "blocked", output=2), Step(0.3, "blocked", input=True),
                Step(0.42, "blocked"), Step(0.53, "custom"), Step(0.64, "custom"),
            ],
            {0: palette},
        )
        self.assertEqual(writes, [
            (0.0, "bg", "#ff0000"), (0.0, "font", "#ffffff"),
            (0.11, "bg", "#008000"), (0.22, "bg", "#ff0000"),
            (0.22, "font", "#0000ff"), (0.3, "bg", "#ff0000"),
            (0.3, "font", "#ffffff"), (0.53, "bg", "#ff0000"),
            (0.53, "font", "#ffffff"), (0.64, "bg", "#008000"),
        ])

    # @proves s-g5v7rn
    # @proves s-k7tc9x
    # @proves s-h2q6wp
    # @proves s-v4z8dt
    # {#ut-g3r8vc}
    def test_working_choices_delay_only_until_a_different_choice_is_selected(self):
        palette = {
            "completed": {"bg": [("black", None)]},
            "completed-ls": {"bg": [("yellow", None)]},
            "working": {"bg": [("green", None)]},
            "working-ls": {"bg": [("white", None)]},
            "error": {"bg": [("red", None)]},
        }
        writes, _, _ = self.timeline(
            [
                Step(0), Step(0.02, "working-ls"), Step(0.04, "completed-ls"),
                Step(0.06, "working"), Step(0.14, "error"), Step(0.17, "working"),
                Step(0.26, "working-ls"), Step(0.459, "working-ls"), Step(0.46, "working-ls"),
            ],
            {0: palette},
        )
        self.assertEqual(writes, [
            (0, "bg", "#000000"), (0.04, "bg", "#ffff00"),
            (0.14, "bg", "#ff0000"), (0.46, "bg", "#ffffff"),
        ])

    # @proves s-tc0170
    # {#ut-m9x6gr}
    def test_zsh_uses_the_telnet_status_rule_without_a_telnet_integration(self):
        palette = {
            "completed": {"bg": [("black", None)]},
            "working": {"bg": [("green", None)]},
            "working-telnet": {"bg": [("magenta", None)]},
        }
        writes, _, _ = self.timeline(
            [
                Step(0, "completed", "zsh"),
                Step(0.02, "working-telnet", "zsh", "telnet"),
                Step(0.221, "working-telnet", "zsh", "telnet"),
            ],
            {0: palette},
            application="zsh",
        )
        self.assertEqual(writes, [(0, "bg", "#000000"), (0.221, "bg", "#ff00ff")])

    # @proves s-tc0101
    # @proves s-tc0102
    # @proves s-tc0123
    # {#ut-d5r8hq}
    def test_nested_theme_refresh_preserves_valid_colors_and_wrapped_app_until_next_command(self):
        palettes = {
            0: {"completed": {"bg": [("red", None)]}},
            1: {"completed": {"bg": [("green", None)]}},
            2: ValueError("invalid nested theme"),
            3: {"completed": {"bg": [("blue", None)]}},
        }
        writes, observed, errors = self.timeline(
            [
                Step(0, "custom", "editor", "wrapper"), Step(0.15, foreground="wrapper", revision=1),
                Step(0.2, foreground="wrapper", revision=2), Step(0.91, foreground="wrapper", revision=2),
                Step(1.0, "custom", "editor", "next", revision=3),
                Step(1.1, "completed", "editor", "next", revision=3),
                Step(1.2, revision=3),
            ],
            palettes,
        )
        self.assertEqual(writes, [
            (0, "bg", "#ff0000"), (0.15, "bg", "#008000"), (0.91, "bg", "#008000"),
            (1.0, "bg", "#0000ff"), (1.1, "bg", "#0000ff"), (1.2, "bg", "#0000ff"),
        ])
        self.assertEqual(observed, [None, "editor", None, "editor", None])
        self.assertEqual(errors, ["invalid nested theme"])
