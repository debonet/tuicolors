from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import yaml


bootstrap_dir = next(
    parent / "bin" for parent in Path(__file__).resolve().parents
    if (parent / "bin" / "tuicolors_bootstrap.py").is_file()
)
sys.path.insert(0, str(bootstrap_dir))

from tuicolors_bootstrap import ROOT, add_module_paths

add_module_paths()

import tuicolors_cli as cli
import tuicolors_describe as inspection
from tuicolors_config import Config


class CliEvidenceTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(workspace.cleanup)
        self.home = Path(workspace.name)
        self.directory = self.home / "project"
        self.directory.mkdir()
        self.config = self.directory / ".tuicolors"
        self.registry = self.home / "config/tuicolors/themes"
        self.registry.mkdir(parents=True)
        self.history = self.home / "state/tuicolors/theme-history.yml"
        self.codex = self.home / ".codex/hooks.json"
        env = patch.dict(os.environ, {
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.home / "config"),
            "XDG_STATE_HOME": str(self.home / "state"),
            "CODEX_HOME": str(self.codex.parent),
        })
        env.start()
        self.addCleanup(env.stop)
        sources = patch("tuicolors_config.config_sources", side_effect=self.sources)
        sources.start()
        self.addCleanup(sources.stop)

    def sources(self, directory, user_config=None):
        return list(dict.fromkeys(
            (self.home / ".tuicolors", directory / ".tuicolors")
        ))

    def invoke(self, *args):
        output, errors = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            code = cli.main(list(args))
        return code, output.getvalue(), errors.getvalue()

    def install_palette(self, name, description=None):
        description = f"  description: {description}\n" if description else ""
        (self.registry / f"{name}.yml").write_text(
            "theme:\n" + description +
            "  lighter: {colors: {bg: white, font: black}}\n"
            "  darker: {colors: {bg: navy, font: white}}\n",
            encoding="utf-8",
        )

    # @proves s-v9pr6b
    # @proves s-tc0131
    # @proves s-tc0147
    # @proves s-j9br3v
    # @proves s-ht8p5r
    # @proves s-p3fx9a
    # @proves s-z4th8n
    # @proves s-vx7d4m
    # @proves s-k8q3zn
    # @proves s-j6w2pb
    # @proves s-c7m4rg
    # {#ut-9j4cx8}
    def test_parser_exposes_public_help_and_resolves_supported_scopes(self):
        public = {
            "run": ("monitor",), "restart": ("monitor",),
            "setup": ("integrations",),
            "color": ("--app", "--dir", "--state", "in DIRECTORY"),
            "statefile": ("--app", "--dir", "in DIRECTORY"),
            "state": ("--app", "--session", "--clear"),
            "set": ("--app", "--dir", "in DIRECTORY", "SETTING"),
            "pick": ("--app", "--dir", "in DIRECTORY", "PATTERN"),
            "theme": ("install", "list", "uninstall"),
            "theme install": ("--replace", "FILE"),
            "theme list": ("installed themes",),
            "theme uninstall": ("NAME",),
            "describe": ("FIELD", "themes"),
            "reset": ("in DIRECTORY",),
            "allow-in-git": ("true", "false", "in DIRECTORY"),
            "install": ("codex", "zsh"),
            "uninstall": ("codex", "zsh"),
        }
        top = io.StringIO()
        with redirect_stdout(top), self.assertRaises(SystemExit) as result:
            cli.parse_args(["--help"])
        self.assertEqual(result.exception.code, 0)
        for name in public:
            if " " not in name:
                self.assertRegex(top.getvalue(), rf"(?m)^  +{name}\s+\S")
        self.assertNotRegex(top.getvalue(), r"\bhook\b|_monitor|_shell|_supports")
        for phrase in ("tuicolor alias", "man 1 tuicolors", "man 5 tuicolors"):
            self.assertIn(phrase, top.getvalue())
        with patch.object(cli, "start_monitor") as launch, patch.object(
            cli, "setup"
        ) as setup, patch.object(cli, "reset_config") as reset:
            for name, phrases in public.items():
                output = io.StringIO()
                with self.subTest(name=name), redirect_stdout(output), (
                    self.assertRaises(SystemExit)
                ) as result:
                    cli.main([*name.split(), "--help"])
                self.assertEqual(result.exception.code, 0)
                for phrase in phrases:
                    self.assertIn(phrase, " ".join(output.getvalue().split()))
            launch.assert_not_called()
            setup.assert_not_called()
            reset.assert_not_called()
        for command in ("setcolor", "setcolors"):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.parse_args([command, "red"])
        for command in (
            ("set", "color", "blue"), ("color", "blue"),
            ("statefile", ".state"), ("allow-in-git",), ("reset",),
        ):
            parsed = cli.parse_args([*command, "in", str(self.directory)])
            self.assertEqual(parsed.config_directory, self.directory)
        picked = cli.parse_args([
            "--dir", ".", "pick", "--app", "codex", "theme", "in",
            str(self.directory),
        ])
        self.assertEqual((picked.app, picked.dir, picked.config_directory),
                         ("codex", ".", self.directory))
        set_theme = cli.parse_args([
            "set", "--app", "codex", "theme", "shore",
            "in", str(self.directory), "--dir", ".",
        ])
        self.assertEqual((picked.app, picked.dir, picked.config_directory),
                         (set_theme.app, set_theme.dir, set_theme.config_directory))
        literal = cli.parse_args(["set", "label", "--", "--app=value"])
        self.assertEqual(literal.parts, ["--app=value"])
        self.assertIsNone(literal.app)
        self.assertEqual(cli.parse_args(["reset"]).config_directory, None)
        self.assertEqual(cli.parse_args(["reset", "."]).config_directory, Path("."))

    # @proves s-tc0129
    # {#ut-7fd5r8}
    def test_directory_target_expands_home_and_resolves_relative_paths(self):
        self.assertEqual(cli.existing_directory(Path("~/project")), self.directory)
        self.assertEqual(cli.existing_directory(Path(".")), Path.cwd().resolve())
        with self.assertRaisesRegex(ValueError, "does not exist"):
            cli.existing_directory(self.directory / "missing")

    # @proves s-d7wq4m
    # @proves s-f4sy8x
    # {#ut-g9d6qf}
    def test_variable_value_parses_yaml_and_keeps_hex_color_literals(self):
        self.assertEqual(
            cli.parse_variable_value(["{enabled:", "true,", "sizes:", "[2,", "3]}"]),
            {"enabled": True, "sizes": [2, 3]},
        )
        self.assertEqual(cli.parse_variable_value(["#123456"]), "#123456")
        with self.assertRaisesRegex(ValueError, "invalid YAML value"):
            cli.parse_variable_value(["sizes:", "["])

    # @proves s-g4pb2t
    # {#ut-4tk3xr}
    def test_current_adapter_is_the_registered_one_that_accepts_the_terminal(self):
        rejected = SimpleNamespace(supports_current_terminal=Mock(return_value=False))
        accepted = SimpleNamespace(supports_current_terminal=Mock(return_value=True))
        with patch.object(cli, "TERMINAL_ADAPTERS", {
            "rejected": rejected, "accepted": accepted,
        }):
            self.assertEqual(cli.current_terminal_adapter(), ("accepted", accepted))
        rejected.supports_current_terminal.assert_called_once_with(sys.platform, os.environ)
        accepted.supports_current_terminal.assert_called_once_with(sys.platform, os.environ)

    # @proves s-tc0132
    # {#ut-y6dp3k}
    def test_default_command_and_run_start_a_monitor_and_return_success(self):
        terminal = object()
        executable = ROOT / "bin/tuicolors"
        for args in ([], ["run"]):
            with self.subTest(args=args), patch.object(
                cli, "current_terminal_adapter", return_value=("fake", terminal),
            ), patch.object(cli, "start_monitor") as start:
                self.assertEqual(cli.main(args, executable=executable), 0)
                start.assert_called_once_with(
                    executable, Path.cwd().resolve(), "fake", terminal
                )

    # @proves s-tc0141
    # {#ut-2g7vfm}
    def test_preset_uses_the_selected_apps_channel(self):
        preset = Mock(return_value={"working": "black", "completed": "white"})
        with patch.object(
            cli, "app_module", return_value=SimpleNamespace(color_preset=preset),
        ) as app, patch.object(cli, "set_colors") as update:
            cli.set_preset(self.directory, ".", "codex", "font", "white")
        app.assert_called_once_with("codex")
        preset.assert_called_once_with("white", channel="font")
        update.assert_called_once_with(
            self.directory, ".", "codex", "font", preset.return_value
        )

    # @proves s-tc0142
    # @proves s-p7mj3v
    # @proves s-w9fz4d
    # {#ut-w4fz8v}
    def test_color_dispatch_equates_both_names_and_targets_channel_or_state(self):
        with patch.object(cli, "set_palette") as palette, patch.object(
            cli, "set_preset",
        ) as preset, patch.object(cli, "set_colors") as colors:
            for command in ("color", "colors"):
                args = ["set", "--app", "codex", command]
                self.assertEqual(self.invoke(*args, "white"), (0, "", ""))
                palette.assert_called_once_with(
                    Path.cwd().resolve(), "*", "codex", "white"
                )
                palette.reset_mock()
                for channel in ("bg", "font"):
                    self.assertEqual(
                        self.invoke(*args, channel, "white"), (0, "", "")
                    )
                    preset.assert_called_once_with(
                        Path.cwd().resolve(), "*", "codex", channel, "white"
                    )
                    preset.reset_mock()
                    self.assertEqual(
                        self.invoke(*args, channel, "blocked", "white"), (0, "", "")
                    )
                    colors.assert_called_once_with(
                        Path.cwd().resolve(), "*", "codex", channel,
                        {"blocked": "white"},
                    )
                    colors.reset_mock()
            for state in ("working", "working-telnet", "completed-*"):
                self.assertEqual(
                    self.invoke("set", "--app", "codex", state, "white"), (0, "", "")
                )
                colors.assert_called_once_with(
                    Path.cwd().resolve(), "*", "codex", "bg", {state: "white"}
                )
                colors.reset_mock()

    # @proves s-tc0148
    # @proves s-tc0149
    # @proves s-tc0150
    # @proves s-tc0151
    # {#ut-v3rw8g}
    def test_reset_atomically_replaces_only_the_selected_configuration(self):
        self.codex.parent.mkdir()
        hooks = {"hooks": {"SessionStart": [{"hooks": [
            {"type": "command", "command": "tuicolors hook"},
        ]}]}}
        self.codex.write_text(json.dumps(hooks))
        theme = self.registry / "example.yml"
        theme.write_text("theme: {lighter: {colors: {bg: white}}}\n")
        state = self.directory / ".tuicolors-state"
        state.write_text("states: []\n")
        preserved = {path: path.read_bytes() for path in (self.codex, theme, state)}
        home_config = self.home / ".tuicolors"
        home_config.write_text("description: local\n")
        self.config.write_text("description: project\n")
        replace = Path.replace
        replacements = []

        def observe(temporary, destination):
            replacements.append((destination, destination.read_bytes(), temporary.read_bytes()))
            return replace(temporary, destination)

        with patch.object(Path, "replace", new=observe):
            cli.reset_config(self.home)
            cli.reset_config(self.directory)
        restored = yaml.safe_load(home_config.read_text())
        self.assertIn({"include": "default"}, restored)
        self.assertIn({"app(codex)": [
            {"status(blocked)": ["$status(completed)", "$status(working)"]},
        ]}, restored)
        self.assertEqual(self.config.read_bytes(), b"")
        self.assertEqual(replacements, [
            (home_config, b"description: local\n", home_config.read_bytes()),
            (self.config, b"description: project\n", b""),
        ])
        self.assertEqual({path: path.read_bytes() for path in preserved}, preserved)

    # @proves s-tc0152
    # {#ut-m6ck7y}
    def test_allow_in_git_sets_the_selected_configuration_and_defaults_to_true(self):
        with patch.object(cli, "set_allow_in_git") as update:
            for args, value in (([], True), (["true"], True), (["false"], False)):
                with self.subTest(args=args):
                    self.assertEqual(
                        self.invoke("allow-in-git", *args, "in", str(self.directory)),
                        (0, "", ""),
                    )
                    update.assert_called_once_with(self.directory, value)
                    update.reset_mock()

    # @proves s-tc0157
    # @proves s-tc0158
    # {#ut-c9hw2x}
    def test_state_defaults_to_parent_identity_but_allows_explicit_values(self):
        with patch.object(cli, "process_app", return_value="shell") as process, (
            patch.object(cli.os, "getppid", return_value=42)
        ), patch.object(cli, "set_state") as update:
            self.assertEqual(self.invoke("state", "working"), (0, "", ""))
            process.assert_called_once_with(42)
            update.assert_called_once_with(Path.cwd().resolve(), "shell", "42", "working")
            update.reset_mock()
            self.assertEqual(self.invoke(
                "state", "--app", "editor", "--session", "other", "--clear",
            ), (0, "", ""))
            update.assert_called_once_with(Path.cwd().resolve(), "editor", "other", None)

    # @proves s-tc0160
    # {#ut-w6cj9g}
    def test_integration_dispatch_changes_only_the_named_app(self):
        codex = SimpleNamespace(configure=Mock())
        zsh = SimpleNamespace(configure=Mock())
        executable = ROOT / "bin" / "tuicolors"
        with patch.object(cli, "app_module", side_effect={"codex": codex, "zsh": zsh}.get):
            self.assertEqual(cli.main(["install", "codex"], executable=executable), 0)
            self.assertEqual(cli.main(["uninstall", "zsh"], executable=executable), 0)
        codex.configure.assert_called_once_with(executable, install=True)
        zsh.configure.assert_called_once_with(executable, install=False)

    # @proves s-k3qy6f
    # @proves s-y5rc8m
    # @proves s-w2gv9n
    # @proves s-j9cw3m
    # @proves s-u8pb2h
    # @proves s-n5zx7f
    # @proves s-v9cn5r
    # @proves s-q8b2dx
    # @proves s-f3mn5p
    # @proves s-d7zh4n
    # @proves s-g5kd7x
    # {#ut-f5z7pq}
    def test_picker_dispatch_orders_filters_applies_and_cancels(self):
        for name in ("alpha", "alpine", "amber", "apple", "beta"):
            self.install_palette(name)
        self.history.parent.mkdir(parents=True)
        self.history.write_text("alpine: 10\nalpha: 10\namber: 20\n")
        picker = Mock(side_effect=[None, "apple"])
        with patch.dict(sys.modules, {
            "tuicolors_picker": SimpleNamespace(pick_theme=picker),
        }):
            args = ("pick", "theme")
            options = ("--app", "codex", "--dir", ".", "in", str(self.directory))
            original = self.history.read_bytes()
            self.assertEqual(self.invoke(*args, *options), (0, "", ""))
            picker.assert_called_once_with(
                ["amber", "alpha", "alpine", "apple", "beta"], self.directory
            )
            self.assertEqual(self.history.read_bytes(), original)
            self.assertFalse(self.config.exists())
            picker.reset_mock()
            code, _, error = self.invoke(*args, "A*", *options)
            self.assertEqual(code, 1)
            self.assertIn("no installed themes match 'A*'", error)
            picker.assert_not_called()
            self.assertEqual(self.history.read_bytes(), original)
            self.assertFalse(self.config.exists())
            self.assertEqual(self.invoke(*args, "a*", *options), (0, "", ""))
            picker.assert_called_once_with(
                ["amber", "alpha", "alpine", "apple"], self.directory
            )
        picked = self.config.read_bytes()
        history = yaml.safe_load(self.history.read_text())
        self.assertGreater(history["apple"], history["amber"])
        self.config.unlink()
        self.assertEqual(self.invoke(
            "set", "theme", "apple", "--app", "codex", "--dir", ".",
            "in", str(self.directory),
        ), (0, "", ""))
        self.assertEqual(self.config.read_bytes(), picked)

    # @proves s-n6mp2v
    # @proves s-tc0098
    # {#ut-g7r3mc}
    def test_set_theme_updates_history_for_named_and_random_selection(self):
        self.install_palette("alpha")
        self.install_palette("beta")
        scope = ("in", str(self.directory))
        self.assertEqual(self.invoke("set", "theme", "alpha", *scope), (0, "", ""))
        history = yaml.safe_load(self.history.read_text())
        self.assertEqual(set(history), {"alpha"})
        with patch("tuicolors_config.choice", return_value="beta"):
            self.assertEqual(
                self.invoke("set", "theme", "random", *scope), (0, "beta\n", "")
            )
        recent = yaml.safe_load(self.history.read_text())
        self.assertEqual(recent["alpha"], history["alpha"])
        self.assertGreater(recent["beta"], recent["alpha"])
        self.assertIn({"include": "beta"}, yaml.safe_load(self.config.read_text())["directory(*)"])

    # @proves s-tc0104
    # @proves s-tc0108
    # {#ut-r2cz9f}
    def test_description_reads_both_locations_and_supplies_missing_text(self):
        (self.registry / "outer.yml").write_text(
            "description: outer text\ntheme: {}\n"
        )
        self.install_palette("nested", "nested text")
        self.install_palette("plain")
        for name, expected in (
            ("outer", "outer text"), ("nested", "nested text"),
            ("plain", "No description provided."),
        ):
            with self.subTest(name=name):
                rows, _ = inspection.theme_rules(inspection.ThemeResolver(), name)
                self.assertEqual(inspection.theme_description(rows), expected)

    # @proves s-tc0103
    # {#ut-w7kh2d}
    def test_descriptions_list_installed_themes_and_the_bundled_default(self):
        self.install_palette("shore", "Ocean air")
        self.install_palette("amber", "Warm light")
        report = yaml.safe_load(inspection.describe_themes())
        self.assertEqual(tuple(report), ("amber", "default", "shore"))
        self.assertEqual(report["amber"], "Warm light")
        self.assertIn("grayscale", report["default"])
        self.assertEqual(report["shore"], "Ocean air")

    # @proves s-tc0107
    # {#ut-z6mk3d}
    def test_named_description_precedes_themes_yaml_settings(self):
        self.install_palette("shore", "Ocean air")
        description, settings = inspection.describe_theme("shore").split("\n\n", 1)
        self.assertEqual(description, "Ocean air")
        self.assertEqual(yaml.safe_load(settings), {"theme": {
            "lighter": {"colors": {"bg": "white", "font": "black"}},
            "darker": {"colors": {"bg": "navy", "font": "white"}},
        }})

    # @proves s-tc0110
    # {#ut-k9q8mc}
    def test_stack_merges_compatible_settings_but_preserves_status_order(self):
        self.install_palette("shore")
        self.config.write_text(
            "- include: shore\n"
            "- theme: {lighter: {colors: {bg: silver}}}\n"
            "- app(codex):\n"
            "  - status(working): {colors: {font: red}}\n"
            "  - status(*): {colors: {bg: blue}}\n"
            "  - status(working): {colors: {font: yellow}}\n"
        )
        stacked = inspection.describe_stack(Config(self.directory))
        self.assertEqual(stacked["theme"]["lighter"]["colors"],
                         {"bg": "silver", "font": "black"})
        self.assertEqual(stacked["app(codex)"], [
            {"status(working)": {"colors": {"font": "red"}}},
            {"status(*)": {"colors": {"bg": "blue"}}},
            {"status(working)": {"colors": {"font": "yellow"}}},
        ])

    # @proves s-tc0114
    # {#ut-z8pm3r}
    def test_described_color_frames_are_resolved_and_keep_frame_durations(self):
        self.config.write_text(
            "status(working): {colors: {bg: [0.8 * blue, 250, red, 720]}}\n"
        )
        config = Config(self.directory)
        colors = inspection.colors_for(
            config, config.for_app("codex"), "working", ("bg",), pattern=False
        )
        self.assertEqual(colors, {"bg": ["#0000cc", 250, "#ff0000", 720]})

    # @proves s-tc0105
    # @proves s-tc0106
    # @proves s-tc0109
    # @proves s-tc0111
    # @proves s-tc0112
    # @proves s-tc0113
    # @proves s-tc0115
    # {#ut-v8rg2n}
    def test_describe_resolves_the_effective_scope_without_changing_state(self):
        self.install_palette("old")
        self.install_palette("current")
        self.config.write_text(
            "- include: old\n"
            "- status(completed): $theme.darker\n"
            "- app(codex):\n"
            "  - include: current\n"
            "  - theme: {lighter: {colors: {bg: yellow}}}\n"
            "  - status(working): $theme.lighter\n"
        )
        state = self.directory / ".tuicolors-state"
        state.write_text("states:\n- codex:\n  - live: working\n")
        before = {path: path.read_bytes() for path in (state, self.config)}
        with patch.dict(os.environ, {"CODEX_SESSION_ID": "live"}):
            theme = yaml.safe_load(inspection.describe(self.directory, ["theme"], "codex"))
            self.assertEqual(theme["name"], "current")
            self.assertEqual(theme["lighter"]["colors"], {"bg": "yellow", "font": "black"})
            settings = yaml.safe_load(inspection.describe(self.directory, [], "codex"))
            self.assertIn("app(codex)", settings)
            result = yaml.safe_load(inspection.describe(
                self.directory, ["colors.bg", "dir(.).app(co*).status(*).colors.bg"], "codex"
            ))
        self.assertEqual(result["colors.bg"], "#ffff00")
        self.assertEqual(result["dir(.).app(co*).status(*).colors.bg"], {
            "codex": {"working": "#ffff00", "completed": "#000080"},
        })
        self.assertEqual({path: path.read_bytes() for path in before}, before)

    # @proves s-tc0162
    # @proves s-tc0163
    # @proves s-tc0164
    # {#ut-d6v9kp}
    def test_bundled_home_config_sets_status_roles_and_state_file(self):
        template = Path(cli.__file__).with_name("tuicolors_default.yml")
        (self.home / ".tuicolors").write_bytes(template.read_bytes())
        app = Config(self.directory).for_app("custom")
        self.assertEqual(app.path, self.directory / ".tuicolors-state")
        self.assertEqual(app.color("working"), [("0.64 * gray", None)])
        self.assertEqual(app.color("completed"), [("black", None)])
        self.assertEqual(app.color("error"), [("0.8 * red", None)])
        self.assertIn({"include": "default"}, yaml.safe_load(template.read_text()))

    # @proves s-yr5j82
    # {#ut-g4v8xj}
    def test_command_manual_specifies_invocations_defaults_and_examples(self):
        manual = (ROOT / "man/man1/tuicolors.1").read_text()
        self.assertIn(".Dt TUICOLORS 1", manual)
        for command in (
            "run", "restart", "set", "pick theme", "color", "statefile",
            "state", "setup", "install", "uninstall", "theme install",
            "theme list", "theme uninstall", "describe", "describe themes",
            "describe theme", "reset", "allow-in-git",
        ):
            self.assertRegex(manual, rf"(?m)^(?:\.It Cm|\.Cm) {command}\b")
        self.assertIn("All three selectors default to\n.Sq *", manual)
        self.assertIn("The current directory is the default.", manual)
        self.assertIn("The omitted value is\n.Cm true", manual)
        self.assertIn(".Sh EXAMPLES\n.Bd -literal -offset indent", manual)
        self.assertIn('tuicolors set theme.lighter.colors.bg', manual)

    # @proves s-w3kt8n
    # {#ut-j4rm8c}
    def test_configuration_manual_documents_behavior_and_formats(self):
        manual = (ROOT / "man/man5/tuicolors.5").read_text()
        self.assertIn(".Dt TUICOLORS 5", manual)
        self.assertIn(".Pa ~/.tuicolors\nfirst, then configuration files", manual)
        self.assertIn("the last matching rule wins for each color", manual)
        for syntax in ("directory", "app", "status"):
            self.assertIn(f".It Ic {syntax} Ns Pq Ar pattern", manual)
        for example in ("#050505", "(12,23,45)", "0.8 * blue", "500 ms default"):
            self.assertIn(example, manual)
        self.assertIn("app-specific session ID, and a state string", manual)
        self.assertIn("states:\n- zsh:\n  - '4021': working-telnet", manual)

    # @proves s-a9dp4w
    # {#it-t6qp3x}
    def test_both_manual_pages_cross_reference_the_other_section(self):
        for section, other in ((1, 5), (5, 1)):
            page = ROOT / f"man/man{section}/tuicolors.{section}"
            self.assertIn(f".Sh SEE ALSO\n.Xr tuicolors {other}", page.read_text())

    # @proves s-a9dp4w
    # {#ut-s6ch8p}
    def test_command_manual_points_to_configuration_manual(self):
        page = ROOT / "man/man1/tuicolors.1"
        self.assertIn(".Sh SEE ALSO\n.Xr tuicolors 5", page.read_text())

    # @proves s-a9dp4w
    # {#ut-f9q3cj}
    def test_configuration_manual_points_to_command_manual(self):
        page = ROOT / "man/man5/tuicolors.5"
        self.assertIn(".Sh SEE ALSO\n.Xr tuicolors 1", page.read_text())
