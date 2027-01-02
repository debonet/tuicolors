from contextlib import ExitStack
from dataclasses import dataclass
from fnmatch import fnmatchcase
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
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
from tuicolors_colors import ColorWindow, resolve


@dataclass(frozen=True)
class Step:
    time: float
    state: str = "completed"
    app: str = "shell"
    foreground: str = ""
    revision: int = 0
    input: bool = False
    output: int = 0
    raw_title: str | None = None
    accept_title: bool = True
    title_error: str | None = None
    visual_errors: tuple = ()
    directory: Path | None = None
    context_mtime_ns: int = 0
    function_revision: int | None = None


@dataclass(frozen=True)
class TitlePrefix:
    prefix: str

    def apply(self, title, *, app="", directory=""):
        return self.prefix + title


class TerminalPaintTests(unittest.TestCase):
    def timeline(self, steps, palettes, *, application=None,
                 separate_repaint=True, visuals=None, supports=(),
                 supports_cursor_shape=None, restart_at=None, timeouts=None,
                 state_path=None, prune_requests=None, foreground_starts=None,
                 theme_function=None):
        directory = ROOT / "tmp"
        context = directory / "terminal.context"
        source = directory / ".tuicolors"
        state_file = state_path or directory / ".tuicolors-state"
        nested = directory / "nested-theme.yml"
        function_path = directory / "functions" / "test_theme"
        writes, observed_apps, errors = [], [], []
        current = None
        clock = iter(steps)
        timeouts = timeouts or {}

        def poll(timeout):
            nonlocal current
            current = next(clock, None)
            return current is None

        def load(directory):
            palette = palettes[current.revision]
            if isinstance(palette, Exception):
                raise palette
            status_visuals = (visuals or {}).get(current.revision, {})
            function_revision = current.function_revision

            def matches(entries, status):
                return {
                    field: value
                    for pattern, fields in entries.items()
                    if fnmatchcase(status, pattern)
                    for field, value in fields.items()
                }

            def for_app(app, *, state=None):
                if application is not None:
                    self.assertEqual(app, application)
                generated = (
                    theme_function(directory, app, state, function_revision)
                    if theme_function is not None and state is not None else {}
                )

                def color(status, *, channel, fallback=True):
                    return generated.get("colors", {}).get(
                        channel, matches(palette, status).get(channel),
                    )

                def idle_timeouts_for(status, *, fallback=True):
                    if "idle_timeouts" in generated:
                        return generated["idle_timeouts"]
                    revision = current.revision
                    return timeouts.get(
                        (revision, status, fallback),
                        timeouts.get((revision, status), timeouts.get(revision, ())),
                    )

                return SimpleNamespace(
                    path=state_file,
                    idle_timeouts_for=idle_timeouts_for,
                    color=color,
                    visuals=lambda status, *, fallback=True: {
                        **matches(status_visuals, status),
                        **generated.get("visuals", {}),
                    },
                )

            stamps = {nested: (nested, current.revision)}
            if theme_function is not None:
                stamps[function_path] = (function_path, function_revision)
            return SimpleNamespace(
                directory=directory, sources=[source],
                themes=SimpleNamespace(stamps=stamps),
                state_paths=lambda: {state_file}, for_app=for_app,
            )

        def stamp(paths):
            values = {
                source: 0, nested: (nested, current.revision),
                function_path: (function_path, current.function_revision),
                context: (context, 1, 0, current.context_mtime_ns),
                state_file: (current.app, current.state),
            }
            return [values[path] for path in paths]

        def select_state(config, *, observed_app, prune, **context):
            observed_apps.append(observed_app)
            if prune_requests is not None:
                prune_requests.append((current.time, prune))
            if foreground_starts is not None:
                foreground_starts.append(context.get("foreground_since_ns"))
            return current.app, current.state

        terminal = SimpleNamespace(
            set_background=lambda fd, color: writes.append((current.time, "bg", color)),
            set_foreground=lambda fd, color: writes.append((current.time, "font", color)),
        )

        def effect(field):
            def paint(fd, value):
                error = dict(current.visual_errors).get((field, value))
                if error is not None:
                    raise error
                writes.append((current.time, field, value))
            return paint

        def set_title(fd, value, previous):
            writes.append((current.time, "title", (value, previous)))
            if current.title_error:
                raise RuntimeError(current.title_error)
            return current.accept_title

        def set_palette_color(fd, index, color):
            effect(f"palette.{index}")(fd, color)

        handlers = {}

        def signal_handler(signum, callback):
            previous = handlers.get(signum, monitor.signal.SIG_DFL)
            handlers[signum] = callback
            return previous

        def sleep(delay):
            handler = handlers.get(monitor.signal.SIGTERM)
            if current.time == restart_at and callable(handler):
                handler(monitor.signal.SIGTERM, None)

        color_setters = {
            "cursor.colors.bg": "set_cursor_color",
            "cursor.colors.font": "set_cursor_font",
            "selection.colors.bg": "set_selection_background",
            "selection.colors.font": "set_selection_foreground",
        }
        for field in supports:
            if field == "palette":
                terminal.set_palette_color = set_palette_color
                continue
            setter = color_setters.get(field, f"set_{field.replace('.', '_')}")
            setattr(terminal, setter, set_title if field == "title" else effect(field))
        if supports_cursor_shape is not None:
            terminal.supports_cursor_shape = supports_cursor_shape
        if "title" in supports:
            terminal.get_title = lambda fd: current.raw_title
        if separate_repaint:
            terminal.start_repaint = lambda fd, lock: writes.append((current.time, "repaint", None))
        watching = False

        def start_watching():
            nonlocal watching
            watching = True

        def close_watching():
            nonlocal watching
            watching = False

        watch = SimpleNamespace(
            observed=lambda: watching and current.input,
            start=start_watching, close=close_watching,
        )
        with ExitStack() as stack:
            stack.enter_context(patch.object(monitor, "Config", side_effect=load))
            stack.enter_context(patch.object(monitor, "config_sources", return_value=[source]))
            stack.enter_context(patch.object(monitor, "stamp", side_effect=stamp))
            stack.enter_context(patch.object(monitor, "shell_context", side_effect=lambda *_: (
                current.directory or directory, "1", current.foreground,
            )))
            stack.enter_context(patch.object(monitor, "selected_state", side_effect=select_state))
            stack.enter_context(patch.object(monitor, "log_error", side_effect=errors.append))
            stack.enter_context(patch.object(monitor.os, "fstat", side_effect=lambda _: (
                SimpleNamespace(st_mtime_ns=current.output)
            )))
            stack.enter_context(patch.object(monitor.time, "monotonic", side_effect=lambda: current.time))
            stack.enter_context(patch.object(monitor.time, "sleep", side_effect=sleep))
            if restart_at is None:
                monitor.paint_terminal(9, 10, directory, context, terminal,
                                       SimpleNamespace(poll=poll), watch)
            else:
                stack.enter_context(patch.object(
                    monitor.signal, "signal", side_effect=signal_handler,
                ))
                stack.enter_context(patch.object(
                    monitor.select, "poll",
                    return_value=SimpleNamespace(poll=poll, register=Mock()),
                ))
                stack.enter_context(patch.object(monitor.os, "isatty", return_value=True))
                stack.enter_context(patch.object(monitor.os, "close", side_effect=lambda fd: (
                    writes.append(("closed", fd))
                )))
                self.assertEqual(monitor.run_monitor(9, 10, directory, context, terminal), 0)
        return writes, observed_apps, errors

    # @proves s-y4r6nh
    # {#ut-z6x4pf}
    def test_monitor_requests_pruning_at_startup_and_when_the_state_file_changes(self):
        requests = []
        steps = [Step(0.0), Step(0.1, foreground="codex"),
                 Step(0.2, foreground="codex", state="working")]
        self.timeline(steps, {0: {}}, prune_requests=requests)
        self.assertEqual(requests, [(0.0, True), (0.1, False), (0.2, True)])

    # @proves s-k7n3vw
    # @proves s-p6x9hj
    # {#ut-r9x3km}
    def test_foreground_launch_paints_before_the_apps_first_report(self):
        starts = []
        launch = 1_798_800_000_000_000_000
        steps = [
            Step(0),
            Step(0.05, "launched", "editor", "editor", context_mtime_ns=launch),
            Step(0.1, "working", "editor", "editor", context_mtime_ns=launch),
            Step(0.25, "working", "editor", "editor", context_mtime_ns=launch),
            Step(0.35, "working", "editor", "editor", context_mtime_ns=launch),
            Step(0.4),
        ]
        colors = {0: {
            "completed": {"bg": [("black", None)]},
            "launched": {"bg": [("blue", None)]},
            "working": {"bg": [("green", None)]},
        }}
        writes, observed, errors = self.timeline(
            steps, colors, foreground_starts=starts,
            visuals={0: {"launched": {"cursor.shape": "bar"}}},
            supports=("cursor.shape",),
        )
        self.assertEqual(starts, [None, launch, launch, None])
        self.assertEqual(observed, [None, None, None, None])
        self.assertEqual(writes, [
            (0, "bg", "#000000"),
            (0.05, "cursor.shape", "bar"), (0.05, "bg", "#0000ff"),
            (0.35, "cursor.shape", None), (0.35, "bg", "#008000"),
            (0.4, "bg", "#000000"),
        ])
        self.assertEqual(errors, [])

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

    # @proves s-z5n7gf
    # @proves s-m8f5qj
    # @proves s-tc0053
    # {#ut-m7j9rb}
    def test_tracks_keep_independent_frame_timing_with_shared_activity_rules(self):
        palette = {
            state: {
                "bg": [("red", 0.1), ("green", 0.1)],
                "font": [("white", 0.2), ("blue", 0.2)],
            } for state in ("blocked*", "custom")
        }
        writes, _, _ = self.timeline(
            [
                Step(0.0, "blocked"), Step(0.11, "blocked", output=1),
                Step(0.22, "blocked", output=2), Step(0.3, "blocked", input=True),
                Step(0.41, "blocked"), Step(0.53, "custom"), Step(0.64, "custom"),
            ],
            {0: palette},
        )
        self.assertEqual(writes, [
            (0.0, "bg", "#ff0000"), (0.0, "font", "#ffffff"),
            (0.11, "bg", "#008000"), (0.22, "bg", "#ff0000"),
            (0.22, "font", "#0000ff"), (0.41, "bg", "#008000"),
            (0.53, "bg", "#ff0000"),
            (0.53, "font", "#ffffff"), (0.64, "bg", "#008000"),
        ])

    # @proves s-a1g9jr
    # @proves s-d2b7cz
    # {#ut-v9c4kp}
    def test_activity_display_matches_exact_name_and_shared_globs(self):
        colors = {0: {
            "blocked*": {"bg": [("red", None)], "font": [("white", None)]},
            "blocked-interacted": {"bg": [("blue", None)]},
            "blocked": {"bg": [("red", None)]},
        }}
        visuals = {0: {
            "blocked*": {"cursor.shape": "blinking block"},
            "blocked": {"cursor.shape": "bar"},
        }}
        writes, _, errors = self.timeline(
            [Step(0, "blocked"), Step(0.1, "blocked", input=True)],
            colors, visuals=visuals, supports=("cursor.shape",),
        )
        self.assertCountEqual(writes, [
            (0, "bg", "#ff0000"), (0, "font", "#ffffff"),
            (0, "cursor.shape", "bar"), (0.1, "bg", "#0000ff"),
            (0.1, "cursor.shape", "blinking block"),
        ])
        self.assertEqual(errors, [])

    # @proves s-n7x8qj
    # {#ut-g3s7kx}
    def test_activity_restores_background_without_a_matching_rule(self):
        colors = {0: {
            "blocked": {"bg": [("red", None)]},
            "completed": {"bg": [("green", None)]},
        }}
        writes, _, errors = self.timeline(
            [Step(0, "blocked"), Step(0.1, "blocked", input=True)], colors,
        )
        self.assertEqual(writes, [(0, "bg", "#ff0000"), (0.1, "bg", None)])
        self.assertEqual(errors, [])

    # @proves s-p5j9kh
    # @proves s-h4g9vf
    # @proves s-t8q2nc
    # @proves s-g7k2vn
    # @proves s-r9d6bc
    # @proves s-b7t2pm
    # @proves s-w9q4ga
    # @proves s-m8j7kz
    # @proves s-z4x7wk
    # @proves s-v8r9jw
    # @proves s-n5p9ks
    # {#ut-j6b9fz}
    def test_highest_idle_level_tracks_elapsed_time_since_input_or_base_change(self):
        palette = {
            state: {"bg": [(color, None)]}
            for state, color in (
                ("blocked", "black"), ("blocked-interacted", "white"),
                ("blocked-idle", "red"), ("blocked-idle-1", "blue"),
                ("blocked-interacted-idle", "yellow"),
                ("blocked-interacted-idle-1", "purple"),
                ("blocked-interacted-idle-2", "cyan"),
            )
        }
        with TemporaryDirectory(dir=ROOT / "tmp") as directory:
            path = Path(directory) / ".tuicolors-state"
            state_data = b'states:\n  shell:\n    "123": blocked\n'
            path.write_bytes(state_data)
            stamp = path.stat().st_mtime_ns
            writes, _, errors = self.timeline(
                [Step(0, "blocked"), Step(0.25, "blocked"),
                 Step(0.5, "blocked"), Step(0.75, "blocked", input=True),
                 Step(0.875, "blocked"), Step(1, "blocked", input=True),
                 Step(1.1, "blocked"), Step(1.125, "blocked"),
                 Step(1.25, "blocked"), Step(1.375, "blocked"),
                 Step(1.625, "blocked"),
                 Step(2, "blocked", "editor"), Step(2.25, "blocked", "editor")],
                {0: palette}, timeouts={
                    0: (2,), (0, "blocked"): (0.25, 0.5),
                    (0, "blocked-interacted", False): (0.125, 0.375, 0.625),
                    (0, "blocked-interacted"): (10,),
                    (0, "blocked-idle"): (10,),
                    (0, "blocked-interacted-idle"): (10,),
                }, state_path=path,
            )
            self.assertEqual(path.read_bytes(), state_data)
            self.assertEqual(path.stat().st_mtime_ns, stamp)
        self.assertEqual(writes, [
            (0, "bg", "#000000"), (0.25, "bg", "#ff0000"),
            (0.5, "bg", "#0000ff"), (0.75, "bg", "#ffffff"),
            (0.875, "bg", "#ffff00"), (1, "bg", "#ffffff"),
            (1.125, "bg", "#ffff00"), (1.375, "bg", "#800080"),
            (1.625, "bg", "#00ffff"),
            (2, "bg", "#000000"), (2.25, "bg", "#ff0000"),
        ])
        self.assertEqual(errors, [])

    # @proves s-e3w9tx
    # {#ut-h4d8xj}
    def test_reloaded_threshold_uses_time_already_elapsed(self):
        palette = {
            "completed": {"bg": [("black", None)]},
            "completed-idle": {"bg": [("red", None)]},
        }
        writes, _, errors = self.timeline(
            [Step(0), Step(0.2), Step(0.3, revision=1)],
            {0: palette, 1: palette}, timeouts={0: (1,), 1: (0.25,)},
        )
        self.assertEqual(writes, [(0, "bg", "#000000"), (0.3, "bg", "#ff0000")])
        self.assertEqual(errors, [])

    # @proves s-h2v8pw
    # @proves s-k9f2wa
    # {#ut-k4rx2q}
    def test_theme_function_resolves_display_and_schedule_in_their_own_states(self):
        directory = ROOT / "tmp"
        other = directory / "elsewhere"
        calls = []
        colors = {
            "blocked": "black", "blocked-idle": "red",
            "blocked-interacted": "white", "blocked-interacted-idle": "green",
            "blocked-interacted-idle-1": "blue", "completed": "purple",
        }
        schedules = {"blocked": (0.25,), "blocked-interacted": (0.125, 0.375)}

        def theme_function(path, app, state, revision):
            calls.append((path, app, state))
            return {
                "colors": {"bg": [(colors[state], None)]},
                "visuals": {"cursor.shape": "bar"} if state.endswith("-1") else {},
                "idle_timeouts": schedules.get(state, (20,)),
            }

        writes, _, errors = self.timeline([
            Step(0, "blocked", "editor"),
            Step(0.25, "blocked", "editor"),
            Step(0.5, "blocked", "editor", input=True),
            Step(0.625, "blocked", "editor"),
            Step(0.875, "blocked", "editor"),
            Step(1, "completed", "viewer", directory=other),
        ], {0: {}}, theme_function=theme_function, supports=("cursor.shape",))
        self.assertEqual(calls, [
            (directory, "editor", "blocked"),
            (directory, "editor", "blocked-idle"),
            (directory, "editor", "blocked-interacted"),
            (directory, "editor", "blocked-interacted-idle"),
            (directory, "editor", "blocked-interacted-idle-1"),
            (other, "viewer", "completed"),
        ])
        self.assertEqual(writes, [
            (0, "bg", "#000000"), (0.25, "bg", "#ff0000"),
            (0.5, "bg", "#ffffff"), (0.625, "bg", "#008000"),
            (0.875, "cursor.shape", "bar"), (0.875, "bg", "#0000ff"),
            (1, "cursor.shape", None), (1, "bg", "#800080"),
        ])
        self.assertEqual(errors, [])

    # @proves s-n4j7vm
    # @proves s-w6c3td
    # {#ut-w6vq8z}
    def test_theme_function_reload_preserves_the_latest_valid_display(self):
        def theme_function(directory, app, state, revision):
            if revision is None:
                raise ValueError("test_theme is not installed")
            if revision == 2:
                raise ValueError("test_theme returned invalid YAML")
            color = "blue" if revision == 1 else "green"
            return {"colors": {"bg": [(color, None)]}}

        writes, _, errors = self.timeline([
            Step(0, function_revision=1),
            Step(0.1),
            Step(0.2, function_revision=2),
            Step(0.3, function_revision=2),
            Step(0.4, function_revision=3),
        ], {0: {}}, theme_function=theme_function)
        self.assertEqual(writes, [(0, "bg", "#0000ff"), (0.4, "bg", "#008000")])
        self.assertEqual(errors, [
            "test_theme is not installed", "test_theme returned invalid YAML",
        ])

    # @proves s-k8p4vb
    # {#ut-c2w7bx}
    def test_nested_pattern_repeats_and_clips_to_its_play_window(self):
        alternating = ColorWindow((("red", 0.5), ("lime", 0.5)))
        writes, _, errors = self.timeline(
            [Step(now) for now in (0, 0.5, 1, 1.5, 1.99, 2, 2.5, 3)],
            {0: {"completed": {"bg": [(alternating, 2), ("blue", 1)]}}},
        )
        self.assertEqual(writes, [
            (0, "bg", "#ff0000"), (0.5, "bg", "#00ff00"),
            (1, "bg", "#ff0000"), (1.5, "bg", "#00ff00"),
            (2, "bg", "#0000ff"), (3, "bg", "#ff0000"),
        ])
        self.assertEqual(errors, [])

        red = ColorWindow((("red", 0.2),))
        writes, _, errors = self.timeline(
            [Step(0), Step(0.099), Step(0.1), Step(0.2)],
            {0: {"completed": {"bg": [(red, 0.1), ("blue", math.inf)]}}},
        )
        self.assertEqual(writes, [
            (0, "bg", "#ff0000"), (0.1, "bg", "#0000ff"),
        ])
        self.assertEqual(errors, [])

    # @proves s-c2u9mz
    # {#ut-z8f6np}
    def test_stop_holds_a_color_until_its_enclosing_window_ends(self):
        held_green = ColorWindow((("red", 0.5), ("lime", math.inf)))
        colors = {0: {
            "completed*": {"bg": [(held_green, 2), ("blue", math.inf)]},
            "error": {"bg": [("yellow", None)]},
        }}
        writes, _, errors = self.timeline(
            [Step(0), Step(0.5), Step(1.2), Step(1.99), Step(2), Step(2.5),
             Step(2.6, input=True), Step(2.7, "error")],
            colors,
        )
        self.assertEqual(writes, [
            (0, "bg", "#ff0000"), (0.5, "bg", "#00ff00"),
            (1.99, "bg", "#00ff00"), (2, "bg", "#0000ff"),
            (2.7, "bg", "#ffff00"),
        ])
        self.assertEqual(errors, [])
        writes, _, errors = self.timeline(
            [Step(0), Step(0.5), Step(1, input=True), Step(1.5), Step(2.2)],
            colors,
        )
        self.assertEqual(writes, [
            (0, "bg", "#ff0000"), (0.5, "bg", "#00ff00"),
            (1.5, "bg", "#00ff00"), (2.2, "bg", "#0000ff"),
        ])
        self.assertEqual(errors, [])

    # @proves s-h8k2vq
    # @proves s-b9j3xm
    # {#ut-g7m3zs}
    def test_large_window_skips_elapsed_cycles_and_clips_an_infinite_child(self):
        red_green = ColorWindow((("red", 0.5), ("lime", 0.5)))
        until_cutoff = ColorWindow(((red_green, math.inf),))
        budget = 1_000_000_000
        frames = [(until_cutoff, budget), ("blue", math.inf)]
        writes, _, errors = self.timeline(
            [Step(0), Step(budget - 0.25), Step(budget), Step(budget + 0.5)],
            {0: {"completed": {"bg": frames}}},
        )
        self.assertEqual(writes, [
            (0, "bg", "#ff0000"), (budget - 0.25, "bg", "#00ff00"),
            (budget, "bg", "#0000ff"),
        ])
        self.assertEqual(errors, [])

    # @proves s-k8p4vb
    # {#ut-v5h9mq}
    def test_nested_title_color_resolves_on_each_frame(self):
        red_and_title = ColorWindow((("red", 0.5), ("title", 0.5)))
        writes, _, errors = self.timeline(
            [Step(0, raw_title="Editor"), Step(0.5, raw_title="Editor")],
            {0: {"completed": {"bg": [(red_and_title, 2)]}}},
            supports=("title",),
        )
        self.assertEqual(writes, [
            (0, "bg", "#ff0000"),
            (0.5, "bg", resolve("title", title="Editor")),
        ])
        self.assertEqual(errors, [])

    # @proves s-c8q3yr
    # @proves s-k7tc9x
    # @proves s-t3q8rk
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

    # @proves s-e5v7kw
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

    # @proves s-t7w3vx
    # @proves s-t4a5jz
    # @proves s-tm2m8j
    # {#ut-5rg7yc}
    def test_visuals_follow_delayed_status_reload_and_restore_defaults(self):
        visuals = {
            0: {"working": {"cursor.shape": "blinking underline",
                            "cursor.colors.bg": [("red", None)],
                            "wallpaper": "/first.png", "shader": "grain"}},
            1: {"working": {"cursor.shape": "bar", "wallpaper": "/second.png",
                            "cursor.colors.bg": None}},
        }
        writes, _, _ = self.timeline(
            [Step(0), Step(0.01, "working"), Step(0.20, "working"),
             Step(0.211, "working"), Step(0.30, "working", revision=1),
             Step(0.40, "error", revision=1), Step(0.50, "error", revision=1)],
            {0: {}, 1: {}}, visuals=visuals,
            supports=("cursor.shape", "cursor.colors.bg", "wallpaper", "shader"),
        )
        self.assertCountEqual(writes, [
            (0.211, "cursor.shape", "blinking underline"),
            (0.211, "cursor.colors.bg", "#ff0000"),
            (0.211, "wallpaper", "/first.png"),
            (0.211, "shader", "grain"),
            (0.30, "cursor.shape", "bar"),
            (0.30, "wallpaper", "/second.png"),
            (0.30, "cursor.colors.bg", None),
            (0.30, "shader", None),
            (0.40, "cursor.shape", None),
            (0.40, "wallpaper", None),
        ])

    # @proves s-h8y2zc
    # @proves s-y2h8kd
    # {#ut-r8x6yz}
    def test_interacted_cursor_color_animates_with_a_shared_native_shape(self):
        visuals = {0: {"blocked*": {
            "cursor.shape": "blinking block",
            "cursor.colors.bg": [("red", 0.10), ("blue", 0.10)],
        }, "blocked-interacted": {
            "cursor.colors.bg": [("white", 0.10), ("lime", 0.10)],
        }}}
        writes, _, _ = self.timeline(
            [Step(0, "blocked"), Step(0.11, "blocked", output=1),
             Step(0.15, "blocked", input=True), Step(0.26, "blocked"),
             Step(0.32, "completed")],
            {0: {}}, visuals=visuals,
            supports=("cursor.shape", "cursor.colors.bg"),
        )
        self.assertEqual([w for w in writes if w[1] == "cursor.shape"], [
            (0, "cursor.shape", "blinking block"),
            (0.32, "cursor.shape", None),
        ])
        self.assertEqual([w for w in writes if w[1] == "cursor.colors.bg"], [
            (0, "cursor.colors.bg", "#ff0000"),
            (0.11, "cursor.colors.bg", "#0000ff"),
            (0.15, "cursor.colors.bg", "#ffffff"),
            (0.26, "cursor.colors.bg", "#00ff00"),
            (0.32, "cursor.colors.bg", None),
        ])

    # @proves s-rq73cv
    # @proves s-mb82nf
    # @proves s-ff63zd
    # @proves s-jt95ek
    # @proves s-yj97pf
    # @proves s-tk24dz
    # @proves s-hm56qw
    # @proves s-wm39gt
    # {#ut-c4b6nm}
    def test_cursor_and_selection_channels_animate_and_restore_independently(self):
        visuals = {0: {
            "blocked": {
                "cursor.colors.bg": [("red", 0.125), ("blue", 0.125)],
                "cursor.colors.font": [("white", 0.25), ("black", 0.25)],
                "selection.colors.bg": [("blue", 0.375), ("black", 0.375)],
                "selection.colors.font": [("white", 0.5), ("red", 0.5)],
            },
            "completed": {"selection.colors.font": [("red", None)]},
        }}
        steps = [Step(now, "blocked") for now in (0, 0.125, 0.25, 0.375, 0.5)]
        steps.append(Step(0.55))
        writes, _, errors = self.timeline(
            steps, {0: {}}, visuals=visuals, restart_at=0.55,
            supports=tuple(visuals[0]["blocked"]),
        )
        expected = {
            "cursor.colors.bg": [(0, "#ff0000"), (0.125, "#0000ff"),
                                  (0.25, "#ff0000"), (0.375, "#0000ff"),
                                  (0.5, "#ff0000"), (0.55, None)],
            "cursor.colors.font": [(0, "#ffffff"), (0.25, "#000000"),
                                    (0.5, "#ffffff"), (0.55, None)],
            "selection.colors.bg": [(0, "#0000ff"), (0.375, "#000000"),
                                     (0.55, None)],
            "selection.colors.font": [(0, "#ffffff"), (0.5, "#ff0000"),
                                       (0.55, "#ff0000"), (0.55, None)],
        }
        self.assertEqual(writes[-2:], [("closed", 9), ("closed", 10)])
        for channel, values in expected.items():
            observed = [(now, value) for now, field, value in writes[:-2]
                        if field == channel]
            self.assertEqual(observed, values, channel)
        self.assertEqual(errors, [])

    # @proves s-rq73cv
    # @proves s-mb82nf
    # @proves s-yj97pf
    # @proves s-tk24dz
    # {#ut-s6n2hp}
    def test_optional_color_channels_do_not_write_through_other_setters(self):
        visuals = {0: {"blocked": {
            "cursor.colors.bg": [("red", None)],
            "cursor.colors.font": [("white", None)],
            "selection.colors.bg": [("blue", None)],
            "selection.colors.font": [("black", None)],
        }}}
        for channel, color in (("cursor.colors.bg", "#ff0000"),
                               ("selection.colors.font", "#000000")):
            with self.subTest(channel=channel):
                writes, _, errors = self.timeline(
                    [Step(0, "blocked"), Step(0.1)], {0: {}}, visuals=visuals,
                    supports=(channel,),
                )
                self.assertEqual(writes, [(0, channel, color),
                                          (0.1, channel, None)])
                self.assertEqual(errors, [])

    # @proves s-p7k9qa
    # @proves s-w8r3cf
    # @proves s-n2j8tx
    # {#ut-h6b2pq}
    def test_palette_projects_each_color_to_its_ansi_index(self):
        visuals = {0: {"completed": {
            "palette.black.bg": [("#101010", None)],
            "palette.red.bg": [("white", None)],
            "palette.red.font": [("#110000", None)],
            "palette.green.font": [("#001200", None)],
            "palette.yellow.font": [("#131300", None)],
            "palette.blue.bg": [("#000014", None)],
            "palette.blue.font": None,
            "palette.purple.font": [("#150015", None)],
            "palette.cyan.font": [("#001616", None)],
            "palette.white.font": [("#171717", None)],
        }}}
        steps = [Step(0), Step(0.1)]
        writes, _, errors = self.timeline(
            steps, {0: {}}, visuals=visuals, supports=("palette",),
        )
        self.assertEqual(writes, [
            (0, "palette.0", "#101010"), (0, "palette.1", "#110000"),
            (0, "palette.2", "#001200"), (0, "palette.3", "#131300"),
            (0, "palette.4", "#000014"), (0, "palette.5", "#150015"),
            (0, "palette.6", "#001616"), (0, "palette.7", "#171717"),
        ])
        self.assertEqual(errors, [])
        writes, _, errors = self.timeline(steps, {0: {}}, visuals=visuals)
        self.assertEqual((writes, errors), ([], []))

    # @proves s-m6x2sk
    # {#ut-u8z5df}
    def test_palette_animates_with_other_colors_through_interaction(self):
        visuals = {0: {"blocked*": {
            "palette.blue.font": [("blue", 0.125), ("cyan", 0.125)],
        }, "working": {"palette.blue.font": [("white", None)]}}}
        colors = {0: {"blocked*": {"bg": [("black", 0.125), ("red", 0.125)]}}}
        writes, _, errors = self.timeline(
            [Step(0, "blocked"), Step(0.125, "blocked"),
             Step(0.1875, "blocked", input=True), Step(0.25, "blocked"),
             Step(0.3125, "working"), Step(0.5, "working"),
             Step(0.5625, "working")],
            colors, visuals=visuals, supports=("palette",),
        )
        self.assertEqual(writes, [
            (0, "bg", "#000000"), (0, "palette.4", "#0000ff"),
            (0.125, "bg", "#ff0000"), (0.125, "palette.4", "#00ffff"),
            (0.25, "bg", "#000000"), (0.25, "palette.4", "#0000ff"),
            (0.5, "bg", "#ff0000"), (0.5, "palette.4", "#00ffff"),
            (0.5625, "bg", None), (0.5625, "palette.4", "#ffffff"),
        ])
        self.assertEqual(errors, [])

    # @proves s-m6x2sk
    # {#ut-r7p6zc}
    def test_palette_reload_keeps_the_new_animation_in_phase(self):
        colors = {"blocked": {"bg": [("black", 0.125), ("red", 0.125)]}}
        visuals = {
            0: {"blocked": {"palette.blue.font": [("blue", 0.125),
                                                   ("cyan", 0.125)]}},
            1: {"blocked": {"palette.blue.font": [("purple", 0.125),
                                                   ("blue", 0.125)]}},
        }
        writes, _, errors = self.timeline(
            [Step(0, "blocked"), Step(0.125, "blocked"),
             Step(0.1875, "blocked", revision=1),
             Step(0.25, "blocked", revision=1),
             Step(0.3125, "blocked", revision=1)],
            {0: colors, 1: colors}, visuals=visuals, supports=("palette",),
        )
        self.assertEqual(writes, [
            (0, "bg", "#000000"), (0, "palette.4", "#0000ff"),
            (0.125, "bg", "#ff0000"), (0.125, "palette.4", "#00ffff"),
            (0.1875, "bg", "#000000"), (0.1875, "palette.4", "#800080"),
            (0.3125, "bg", "#ff0000"), (0.3125, "palette.4", "#0000ff"),
        ])
        self.assertEqual(errors, [])

    # @proves s-y3z7mc
    # @proves s-q5r8ny
    # {#ut-b4q8kt}
    def test_palette_restores_only_owned_slots_on_clear_and_restart(self):
        visuals = {
            0: {"completed": {
                "palette.black.font": [("default", None)],
                "palette.red.font": [("red", None)],
                "palette.green.bg": [("green", None)],
            }},
            1: {"completed": {"palette.green.bg": [("green", None)]}},
        }
        writes, _, errors = self.timeline(
            [Step(0), Step(0.1, revision=1)], {0: {}, 1: {}},
            visuals=visuals, supports=("palette",), restart_at=0.1,
        )
        self.assertEqual(writes, [
            (0, "palette.1", "#ff0000"), (0, "palette.2", "#008000"),
            (0.1, "palette.1", None), (0.1, "palette.2", None),
            ("closed", 9), ("closed", 10),
        ])
        self.assertEqual(errors, [])

    # @proves s-j7p2kw
    # {#ut-v7c4kl}
    def test_unavailable_wallpaper_and_shader_are_silently_skipped(self):
        visuals = {0: {"blocked": {
            "cursor.shape": "bar", "wallpaper": "/first.png", "shader": "grain",
        }}}
        writes, _, errors = self.timeline(
            [Step(0, "blocked"), Step(0.1, "blocked"), Step(0.2, "completed"),
             Step(0.3, "blocked"), Step(0.4, "blocked")],
            {0: {}}, visuals=visuals, supports=("cursor.shape",),
        )
        self.assertEqual(writes, [
            (0, "cursor.shape", "bar"), (0.2, "cursor.shape", None),
            (0.3, "cursor.shape", "bar"),
        ])
        self.assertEqual(errors, [])

    # @proves s-w7a9kx
    # @proves s-c7y2ph
    # {#ut-p9z3mh}
    def test_cursor_shape_capability_restores_its_default_without_stopping_effects(self):
        visuals = {0: {
            "completed": {"cursor.shape": "bar"},
            "blocked": {"cursor.shape": "blinking box", "shader": "halo"},
        }}
        steps = [Step(0), Step(0.05, "blocked"), Step(0.1, "blocked"),
                 Step(0.15), Step(0.2, "blocked")]
        block_shape = (
            "cursor.shape is unavailable in this terminal: blinking box"
        )
        writes, _, errors = self.timeline(
            steps, {0: {}}, visuals=visuals, supports=("cursor.shape", "shader"),
            supports_cursor_shape=lambda shape: shape == "bar",
        )
        self.assertEqual(writes, [
            (0, "cursor.shape", "bar"),
            (0.05, "cursor.shape", None), (0.05, "shader", "halo"),
            (0.15, "cursor.shape", "bar"), (0.15, "shader", None),
            (0.2, "cursor.shape", None), (0.2, "shader", "halo"),
        ])
        self.assertEqual(errors, [block_shape, block_shape])

        writes, _, errors = self.timeline(
            [Step(0, "blocked")], {0: {}}, visuals=visuals, supports=("shader",),
            supports_cursor_shape=lambda shape: True,
        )
        self.assertEqual(writes, [(0, "shader", "halo")])
        self.assertEqual(errors, [block_shape])

        writes, _, errors = self.timeline(
            [Step(0, "blocked")], {0: {}}, visuals=visuals,
            supports=("cursor.shape", "shader"),
            supports_cursor_shape=lambda shape: shape == "blinking box",
        )
        self.assertEqual(writes, [
            (0, "cursor.shape", "blinking box"), (0, "shader", "halo"),
        ])
        self.assertEqual(errors, [])

    # @proves s-n6z4cp
    # @proves s-c7k2ws
    # {#ut-a4cm6d}
    def test_title_context_follows_the_applied_app_and_directory(self):
        first_directory = ROOT / "tmp" / "first"
        next_directory = ROOT / "tmp" / "next"

        def apply(original, *, app="", directory=""):
            return f"{app} @ {directory}: {original}"

        title_rule = SimpleNamespace(apply=apply)
        visuals = {0: {status: {"title": title_rule}
                       for status in ("blocked", "working")}}
        writes, _, errors = self.timeline(
            [Step(0, "blocked", app="first-app", foreground="wrapper",
                  raw_title="First", directory=first_directory),
             Step(2, "working", app="next-app", foreground="wrapper",
                  raw_title="Next", directory=next_directory),
             Step(2.21, "working", app="next-app", foreground="wrapper",
                  raw_title="Next", directory=next_directory)],
            {0: {}}, visuals=visuals, supports=("title",),
        )
        first = f"first-app @ {first_directory}: First"
        pending = f"first-app @ {first_directory}: Next"
        applied = f"next-app @ {next_directory}: Next"
        self.assertEqual(writes, [
            (0, "title", (first, None)), (2, "title", (pending, first)),
            (2.21, "title", (applied, pending)),
        ])
        self.assertEqual(errors, [])

    # @proves s-v3y9wk
    # @proves s-tm2m8n
    # @proves s-tm2m8p
    # @proves s-tm2m8q
    # {#ut-k7r5ht}
    def test_titles_use_the_original_and_restore_only_owned_overrides(self):
        visuals = {0: {"blocked": {"title": TitlePrefix("[blocked] ")},
                       "error": {"title": TitlePrefix("[error] ")},
                       "completed": {"title": None}}}
        writes, _, _ = self.timeline(
            [Step(0, "blocked"), Step(2, "blocked", raw_title="shell"),
             Step(4, "blocked", raw_title="editor"),
             Step(6, "blocked", raw_title="editor"),
             Step(6.1, "error", raw_title="editor", accept_title=False),
             Step(6.2, "completed"), Step(6.3, "completed"),
             Step(6.4, "blocked", raw_title="shell", accept_title=False),
             Step(6.5, "completed")],
            {0: {}}, visuals=visuals, supports=("title",),
        )
        self.assertEqual(writes, [
            (2, "title", ("[blocked] shell", None)),
            (4, "title", ("[blocked] editor", "[blocked] shell")),
            (6.1, "title", ("[error] editor", "[blocked] editor")),
            (6.2, "title", (None, "[blocked] editor")),
            (6.4, "title", ("[blocked] shell", None)),
        ])

    # @proves s-p3qx7m
    # {#ut-p4t9sm}
    def test_restart_restores_owned_visuals_before_closing_the_terminal_lock(self):
        visuals = {0: {"blocked": {
            "cursor.shape": "blinking block",
            "cursor.colors.bg": [("red", None)],
            "wallpaper": "/old.png", "title": TitlePrefix("[blocked] "),
        }}}
        writes, _, _ = self.timeline(
            [Step(0, "blocked", raw_title="shell"), Step(0.1, "blocked")],
            {0: {}}, visuals=visuals, restart_at=0,
            supports=("cursor.shape", "cursor.colors.bg", "wallpaper", "shader", "title"),
        )
        self.assertEqual(writes[-2:], [("closed", 9), ("closed", 10)])
        self.assertCountEqual(writes[:-2], [
            (0, "cursor.shape", "blinking block"), (0, "cursor.shape", None),
            (0, "cursor.colors.bg", "#ff0000"), (0, "cursor.colors.bg", None),
            (0, "wallpaper", "/old.png"), (0, "wallpaper", None),
            (0, "title", ("[blocked] shell", None)),
            (0, "title", (None, "[blocked] shell")),
        ])

    # @proves s-tm2m8n
    # @proves s-tm2m8p
    # @proves s-tm2m8q
    # {#ut-w9c6vs}
    def test_title_failures_retry_without_repeating_the_same_diagnostic(self):
        visuals = {0: {"blocked": {"title": TitlePrefix("[blocked] ")}}}
        writes, _, errors = self.timeline(
            [Step(0, "blocked", raw_title="shell", title_error="permission denied"),
             Step(2, "blocked", raw_title="shell", title_error="permission denied"),
             Step(4, "blocked", raw_title="shell", title_error="timed out"),
             Step(6, "blocked", raw_title="shell"),
             Step(8, "blocked", raw_title="editor", title_error="permission denied"),
             Step(10, "blocked", raw_title="editor"), Step(12, "completed")],
            {0: {}}, visuals=visuals, supports=("title",),
        )
        self.assertEqual(errors, [
            "could not update title: permission denied",
            "could not update title: timed out",
            "could not update title: permission denied",
        ])
        self.assertEqual(writes[-2:], [
            (10, "title", ("[blocked] editor", "[blocked] shell")),
            (12, "title", (None, "[blocked] editor")),
        ])

    # @proves s-t7w3vx
    # @proves s-tm2m8j
    # {#ut-j8k6pf}
    def test_error_in_one_effect_preserves_other_effects_and_retries_a_busy_tty(self):
        visuals = {0: {
            "blocked": {"cursor.shape": "bar"},
            "error": {"cursor.shape": "underline", "shader": "grain"},
        }}
        busy = ((("cursor.shape", "bar"), BlockingIOError()),)
        broken = ((("shader", "grain"), RuntimeError("bad shader")),)
        writes, _, errors = self.timeline(
            [Step(0, "blocked", visual_errors=busy),
             Step(0.05, "blocked"),
             Step(0.1, "error", visual_errors=broken),
             Step(0.15, "completed")],
            {0: {}}, visuals=visuals, supports=("cursor.shape", "shader"),
        )
        self.assertEqual(writes, [
            (0.05, "cursor.shape", "bar"),
            (0.1, "cursor.shape", "underline"),
            (0.15, "cursor.shape", None),
        ])
        self.assertEqual(errors, ["could not update shader: bad shader"])

    # @proves s-p3qx7m
    # {#ut-c4sz7a}
    def test_restart_attempts_remaining_restores_when_the_tty_is_busy(self):
        visuals = {0: {"blocked": {
            "cursor.shape": "bar", "cursor.colors.bg": [("red", None)],
            "title": TitlePrefix("[blocked] "),
        }}}
        errors = (
            (("cursor.shape", None), BlockingIOError("TTY busy")),
            (("cursor.colors.bg", None), BlockingIOError("TTY busy")),
        )
        writes, _, messages = self.timeline(
            [Step(0, "blocked", raw_title="shell", visual_errors=errors)],
            {0: {}}, visuals=visuals, restart_at=0,
            supports=("cursor.shape", "cursor.colors.bg", "title"),
        )
        self.assertEqual(writes[-3:], [
            (0, "title", (None, "[blocked] shell")), ("closed", 9), ("closed", 10),
        ])
        self.assertEqual(messages, [
            "could not restore cursor.colors.bg: TTY busy",
            "could not update cursor.shape: TTY busy",
        ])
