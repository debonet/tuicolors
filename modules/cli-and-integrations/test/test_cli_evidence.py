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
from tuicolors_config import Config, ordered_rows, read_config, serialize_config
from tuicolors_files import VERSION
from tuicolors_picker import theme_preview
from tuicolors_state import PROCESS_GONE, read_state_file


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
        self.history = self.home / "state/tuicolors/theme-history"
        self.codex = self.home / ".codex/hooks.json"
        env = patch.dict(os.environ, {
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.home / "config"),
            "XDG_STATE_HOME": str(self.home / "state"),
            "CODEX_HOME": str(self.codex.parent),
            "TERM_PROGRAM": "",
        })
        env.start()
        self.addCleanup(env.stop)
        sources = patch("tuicolors_config.config_sources", side_effect=self.sources)
        sources.start()
        self.addCleanup(sources.stop)
        self.shared_themes = self.home / "installed-themes"
        self.shared_themes.mkdir()
        shared = patch("tuicolors_themes.SHARED_THEME_DIRS", (
            self.shared_themes, ROOT / "modules/default-theme-pack",
        ))
        shared.start()
        self.addCleanup(shared.stop)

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

    def install_function(self, name, script):
        registry = self.registry.with_name("functions")
        registry.mkdir(exist_ok=True)
        executable = registry / name
        executable.write_text(f"#!/bin/sh\n{script}\n", encoding="utf-8")
        executable.chmod(0o755)

    def record_state(self, path, app, session, state):
        path.write_text(yaml.safe_dump({
            "version": VERSION,
            "states": {f"app({app})": {f"state({session})": {
                "state": state, "pid": os.getpid(),
                "timestamp": "2027-01-01T12:00:00Z", "reason": "Test record",
            }}},
        }, sort_keys=False))

    # @proves s-c4tb8w
    # @proves s-pd3k8n
    # @proves s-g6r9vn
    # {#ut-7g4k6m}
    def test_picker_previews_palette_layers_with_optional_visual_overlays(self):
        self.install_palette("shore")
        (self.shared_themes / "shared_preview").write_text(
            "theme: {lighter: {colors: {bg: red}}}\n"
        )
        self.install_palette("shared_preview", "Personal copy")
        self.assertEqual(theme_preview("shared_preview", self.directory)["lighter"],
                         {"bg": "#ff0000"})
        (self.registry / "titles.yml").write_text(
            "state(working): {title: 's/^/Working: /'}\n", encoding="utf-8"
        )
        (self.registry / "composed.yml").write_text(
            "- include: shore\n- include: titles\n", encoding="utf-8"
        )
        self.assertEqual(theme_preview("composed", self.directory), {
            "lighter": {"bg": "#ffffff", "font": "#000000"},
            "darker": {"bg": "#000080", "font": "#ffffff"},
        })
        self.assertEqual(theme_preview("titles", self.directory), {
            "lighter": {}, "darker": {},
        })
        (self.registry / "paired.yml").write_text(
            "theme:\n"
            "  darker:\n"
            "    colors: $theme.darker.palette.black\n"
            "    palette:\n"
            "      black: {bg: navy, font: null}\n"
            "      red: {bg: $theme.darker.palette.black.bg, font: [red, white]}\n",
            encoding="utf-8",
        )
        self.assertEqual(theme_preview("paired", self.directory), {
            "lighter": {}, "darker": {"bg": "#000080", "palette": {
                "black": {"bg": "#000080"},
                "red": {"bg": "#000080", "font": "#ff0000"},
            }},
        })
        (self.registry / "nested.yml").write_text(
            "theme:\n"
            "  lighter: {colors: {bg: [[red, lime], 2000, blue, stop]}}\n"
            "  darker: {colors: {font: [[default, stop], 100, white]}}\n",
            encoding="utf-8",
        )
        self.assertEqual(theme_preview("nested", self.directory), {
            "lighter": {"bg": "#ff0000"}, "darker": {},
        })

    # @proves s-r6v8hj
    # @proves s-f3w5pn
    # @proves s-q9d5vf
    # @proves s-o4id3t
    # {#ut-rc6v2j}
    def test_shader_extensions_install_list_and_uninstall_independently(self):
        self.config.write_text('state(blocked): {shader: pane-glow}\n', encoding="utf-8")
        before = self.config.read_text(encoding="utf-8")
        source = self.home / "pane-glow.glsl"
        source.write_text("// first version\n", encoding="utf-8")
        registry = self.registry.with_name("shaders")
        target = registry / source.name
        self.assertEqual(self.invoke("shader", "install", str(source)), (0, "", ""))
        self.assertEqual(target.read_text(encoding="utf-8"), "// first version\n")
        source.write_text("// second version\n", encoding="utf-8")
        status, _, error = self.invoke("shader", "install", str(source))
        self.assertEqual(status, 1)
        self.assertIn("--replace", error)
        self.assertEqual(target.read_text(encoding="utf-8"), "// first version\n")
        self.assertEqual(self.invoke("shader", "install", "--replace", str(source))[0], 0)
        self.assertEqual(target.read_text(encoding="utf-8"), "// second version\n")
        other = self.home / "a_second.glsl"
        other.write_text("// second extension\n", encoding="utf-8")
        self.assertEqual(self.invoke("shader", "install", str(other))[0], 0)
        self.assertEqual(self.invoke("shader", "list"), (0, "a_second\npane-glow\n", ""))
        self.assertEqual(self.invoke("shader", "uninstall", "pane-glow"), (0, "", ""))
        self.assertFalse(target.exists())
        self.assertEqual(self.config.read_text(encoding="utf-8"), before)
        self.assertTrue((registry / other.name).is_file())
        self.assertEqual(self.invoke("shader", "uninstall", "../a_second")[0], 1)
        other.write_text(" \n", encoding="utf-8")
        self.assertEqual(self.invoke("shader", "install", "--replace", str(other))[0], 1)
        self.assertEqual((registry / other.name).read_text(encoding="utf-8"), "// second extension\n")
        with patch.dict(os.environ, {"XDG_CONFIG_HOME": ""}):
            self.assertEqual(self.invoke("shader", "install", str(source))[0], 0)
            self.assertTrue((self.home / ".config/tuicolors/shaders" / source.name).is_file())

    # @proves s-g8v5dm
    # @proves s-e8n1sx
    # {#ut-gh3n5k}
    def test_describe_reports_effective_status_visuals(self):
        (self.home / ".tuicolors").write_text(
            'theme: {lighter: {colors: {bg: white, font: black}}}\n'
            'cursor: $theme.lighter\n'
            'selection: $theme.lighter\n'
            'state(completed): {cursor: {shape: bar}}\n'
            'state(blocked): {wallpaper: beaches.png, shader: pane-glow}\n',
            encoding="utf-8",
        )
        self.config.write_text(
            'app(codex):\n'
            '  state(blocked):\n'
            "    title: 's/^/[waiting] /'\n"
            '    cursor: {colors: {bg: [red, 300, blue]}}\n'
            '    selection: {colors: {font: red}}\n',
            encoding="utf-8",
        )
        fields = "app(codex).state(blocked)"
        result = yaml.safe_load(inspection.describe(self.directory, [fields], "zsh"))
        self.assertEqual(result["title"], "s/^/[waiting] /")
        self.assertEqual(result["wallpaper"], str(self.home / "beaches.png"))
        self.assertEqual(result["shader"], "pane-glow")
        self.assertEqual(result["cursor"], {"shape": "bar", "colors": {
            "bg": ["#ff0000", 300, "#0000ff", 500], "font": "#000000",
        }})
        self.assertEqual(result["selection"], {"colors": {"bg": "#ffffff", "font": "#ff0000"}})
        self.assertEqual(yaml.safe_load(inspection.describe(
            self.directory, [f"{fields}.cursor.shape"], "zsh"
        )), "bar")
        self.assertEqual(self.invoke(
            "set", "dir(.).app(codex).state(blocked).cursor.shape",
            "blinking bar", "in", str(self.directory),
        ), (0, "", ""))
        cursor = yaml.safe_load(inspection.describe(self.directory, [f"{fields}.cursor"], "zsh"))
        self.assertEqual(cursor, {"shape": "blinking bar", "colors": result["cursor"]["colors"]})
        self.assertEqual(yaml.safe_load(inspection.describe(
            self.directory, [f"{fields}.selection.colors.font"], "zsh"
        )), "#ff0000")
        self.assertEqual(self.invoke(
            "set", "app(codex).state(blocked).custom.name", "waiting",
            "in", str(self.directory),
        ), (0, "", ""))
        self.assertEqual(self.invoke(
            "set", "app(codex).state-file", "run-state.yml", "in", str(self.directory),
        ), (0, "", ""))
        self.assertEqual(yaml.safe_load(inspection.describe(
            self.directory, [f"{fields}.custom.name", "app(codex).state-file"], "zsh",
        )), {f"{fields}.custom.name": "waiting",
             "app(codex).state-file": str(self.directory / "run-state.yml")})
        with self.assertRaisesRegex(ValueError, "unknown field"):
            inspection.describe(self.directory, ["app(codex).state(working).custom.name"], "zsh")

    # @proves s-p3x5jn
    # @proves s-qf64r9
    # @proves s-g8v5dm
    # @proves s-k8c4mx
    # {#it-m6a4xq}
    def test_describe_inspects_activity_rules_and_recorded_state(self):
        self.install_palette("shore")
        self.config.write_text(
            "include: shore\n"
            "app(codex):\n"
            "  state(blocked):\n"
            "    colors: [$theme.lighter, $theme.darker]\n"
            "    cursor: {colors: {bg: white, font: black}}\n"
            "  state(blocked-interacted):\n"
            "    colors: $theme.darker.colors\n"
            "    cursor: {colors: {bg: red, font: white}}\n"
            "  state(blocked-idle): $state(blocked)\n"
            "  state(blocked-idle-1): {colors: {bg: red}}\n",
            encoding="utf-8",
        )
        state = self.directory / ".tuicolors-state"
        self.record_state(state, "codex", "live", "blocked")
        before = state.read_bytes()
        fields = [
            "colors",
            "app(codex).state(blocked-interacted).colors",
            "app(codex).state(blocked-idle).colors",
            "app(codex).state(blocked-idle).cursor.colors",
            "app(codex).state(blocked-idle-1).colors.bg",
        ]
        with patch.dict(os.environ, {"CODEX_SESSION_ID": "live"}):
            result = yaml.safe_load(
                inspection.describe(self.directory, fields, "codex"),
            )
        self.assertEqual(result, dict(zip(fields, [
            {"bg": ["#ffffff", 500, "#000080", 500],
             "font": ["#000000", 500, "#ffffff", 500]},
            {"bg": "#000080", "font": "#ffffff"},
            {"bg": ["#ffffff", 500, "#000080", 500],
             "font": ["#000000", 500, "#ffffff", 500]},
            {"bg": "#ffffff", "font": "#000000"},
            "#ff0000",
        ])))
        self.assertEqual(state.read_bytes(), before)

    # @proves s-q5a4x8
    # @proves s-k7b9x2
    # {#ut-k2s8wd}
    def test_describe_resolves_scoped_palette_pairs_and_fields(self):
        (self.home / ".tuicolors").write_text(
            serialize_config({"state(*)": {"palette": {
                "red": {"bg": "black", "font": "gray"}, "cyan": {"font": "yellow"},
            }}}),
            encoding="utf-8",
        )
        self.config.write_text(
            "app(codex):\n"
            "  state(blocked):\n"
            "    palette:\n"
            "      red: {font: [0.8 * blue, 250, red, 720]}\n"
            "      cyan: {font: null}\n",
            encoding="utf-8",
        )
        field = "app(codex).state(blocked).palette"
        frames = ["#0000cc", 250, "#ff0000", 720]
        self.assertEqual(yaml.safe_load(inspection.describe(
            self.directory, [field], "zsh",
        )), {"red": {"bg": "#000000", "font": frames}, "cyan": {"font": None}})
        self.assertEqual(yaml.safe_load(inspection.describe(
            self.directory, [f"{field}.red.font"], "zsh",
        )), frames)
        self.assertEqual(yaml.safe_load(inspection.describe(
            self.directory, ["app(codex).state(*).palette.red.font"], "zsh",
        )), {"*": "#808080", "blocked": frames})

    # @proves s-v9pr6b
    # @proves s-b29ax6
    # @proves s-b7j2fm
    # @proves s-tc0147
    # @proves s-x4r8kf
    # @proves s-ht8p5r
    # @proves s-p3fx9a
    # @proves s-q8j4vw
    # @proves s-z4th8n
    # @proves s-vx7d4m
    # @proves s-k8q3zn
    # @proves s-j6w2pb
    # @proves s-c7m4rg
    # @proves s-e6p9nv
    # {#ut-9j4cx8}
    def test_parser_exposes_public_help_and_resolves_supported_scopes(self):
        public = {
            "run": ("monitor",), "restart": ("monitor",),
            "setup": ("home configuration", "integrations"),
            "color": ("--state", "in DIRECTORY"),
            "statefile": ("in DIRECTORY",),
            "state": ("--app", "--session", "--clear", "--pid", "REASON"),
            "set": ("in DIRECTORY", "SETTING", "FIELD VALUE", "set colors",
                    "state.app(APP).session(ID) STATE REASON", "nested YAML patterns",
                    "millisecond durations", "'stop'"),
            "add": ("in DIRECTORY", "THEME-FIELD", "NAME"),
            "clear": ("in DIRECTORY", "FIELD", "state.app(APP).session(ID)"),
            "pick": ("in DIRECTORY", "PATTERN", "THEME-FIELD"),
            "theme": ("install", "list", "uninstall"),
            "theme install": ("--replace", "FILE"),
            "theme list": ("bundled and personal themes",),
            "theme uninstall": ("NAME", "personal theme"),
            "shader": ("install", "list", "uninstall"),
            "shader install": ("--replace", "FILE"),
            "shader list": ("installed shaders",),
            "shader uninstall": ("NAME",),
            "describe": ("FIELD", "themes"),
            "find": ("themes",),
            "find themes": ("PATTERN", "case-insensitive"),
            "reset": ("in DIRECTORY",),
            "allow-in-git": ("true", "false", "in DIRECTORY"),
            "install": ("codex", "zsh", "references its packaged theme", "include: app(APP)"),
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
            ("clear", "app(codex).cursor.colors"),
        ):
            parsed = cli.parse_args([*command, "in", str(self.directory)])
            self.assertEqual(parsed.config_directory, self.directory)
        theme = "dir(.).app(codex).theme"
        picked = cli.parse_args(["pick", theme, "in", str(self.directory)])
        self.assertEqual((picked.item, picked.config_directory),
                         (theme, self.directory))
        for command in ("set", "pick", "color", "statefile"):
            for option in ("--app", "--dir"):
                with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    cli.parse_args([command, option, "codex", "theme", "shore"])
        literal = cli.parse_args(["set", "label", "--", "--app=value"])
        self.assertEqual(literal.parts, ["--app=value"])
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
    # @proves s-p4f6kc
    # {#ut-2g7vfm}
    def test_preset_uses_the_selected_apps_channel(self):
        preset = Mock(return_value={"working": "black", "completed": "white"})
        with patch.object(
            cli, "app_module", return_value=SimpleNamespace(color_preset=preset),
        ) as app, patch.object(cli, "set_colors") as update:
            cli.set_preset(self.directory, ".", "codex", "font", "white",
                           target_app="*")
        app.assert_called_once_with("codex")
        preset.assert_called_once_with("white", channel="font")
        update.assert_called_once_with(
            self.directory, ".", "*", "font", preset.return_value
        )

    # @proves s-tc0142
    # @proves s-p7mj3v
    # @proves s-f8z3bh
    # {#ut-w4fz8v}
    def test_color_dispatch_equates_both_names_and_targets_channel_or_state(self):
        with patch.object(cli, "set_palette") as palette, patch.object(
            cli, "set_preset",
        ) as preset, patch.object(cli, "set_colors") as colors, patch.object(
            cli, "current_app", return_value="codex",
        ), patch.object(cli, "set_scoped_variable") as assignment:
            for command in ("color", "colors"):
                args = ["set", command]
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
                        Path.cwd().resolve(), "*", "codex", channel, "white",
                        target_app="codex",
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
                    self.invoke("set", state, "white"), (0, "", "")
                )
                colors.assert_called_once_with(
                    Path.cwd().resolve(), "*", "codex", "bg", {state: "white"}
                )
                colors.reset_mock()
            for value, expected in (
                ("$theme.lighter", "$theme.lighter"), ("{bg: red}", {"bg": "red"}),
            ):
                self.assertEqual(self.invoke("set", "colors", value), (0, "", ""))
                assignment.assert_called_once_with(
                    Path.cwd().resolve(), "*", "codex", "*", "colors", expected,
                )
                assignment.reset_mock()

    # @proves s-y2x1ft
    # @proves s-v9r5az
    # @proves s-h5d9wv
    # @proves s-y6k3jb
    # @proves s-t8z4mc
    # @proves s-a9m5gt
    # {#ut-n8m6k2}
    def test_set_defaults_and_explicit_paths_use_the_same_assignment(self):
        cases = (
            ("codex", "state(foo).colors", ("*", "codex", "foo", "colors")),
            ("bash", "state(foo).colors", ("*", "*", "foo", "colors")),
            ("editor", "dir(*).colors", ("*", "editor", "*", "colors")),
            ("bash", "app(codex).colors", ("*", "codex", "*", "colors")),
            ("codex", "dir(.).app(zsh).state(foo).working",
             (".", "zsh", "foo", "working")),
        )
        with patch.object(cli, "set_scoped_variable") as write, patch.object(
            cli, "current_app",
        ) as app:
            for caller, field, expected in cases:
                with self.subTest(caller=caller, field=field):
                    app.return_value = caller
                    self.assertEqual(self.invoke("set", field, "$theme.lighter",
                                                 "in", str(self.directory)), (0, "", ""))
                    write.assert_called_once_with(self.directory, *expected, "$theme.lighter")
                    write.reset_mock()
            code, _, error = self.invoke("set", "app(codex).dir(*).colors", "red")
            self.assertEqual(code, 1)
            self.assertIn("order", error)
            write.assert_not_called()

    # @proves s-tc0148
    # @proves s-n4vb9q
    # @proves s-tc0150
    # @proves s-tc0151
    # {#ut-v3rw8g}
    def test_reset_atomically_replaces_only_the_selected_configuration(self):
        self.codex.parent.mkdir()
        hooks = {"hooks": {"SessionStart": [{"hooks": [
            {"type": "command", "command": "tuicolors hook"},
        ]}]}}
        self.codex.write_text(json.dumps(hooks))
        theme = self.registry / "example"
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
            if destination in (home_config, self.config):
                replacements.append((destination, destination.read_bytes(), temporary.read_bytes()))
            return replace(temporary, destination)

        with patch.object(Path, "replace", new=observe):
            cli.reset_config(self.home)
            cli.reset_config(self.directory)
        restored = read_config(home_config)
        self.assertIn({"include": "theme(default)"}, restored)
        self.assertEqual(restored[2], {"include": "app(codex)"})
        self.assertFalse((self.registry / "app_codex").exists())
        empty_config = self.config.read_bytes()
        self.assertEqual(yaml.safe_load(empty_config), {
            "version": VERSION, "rules": [],
        })
        self.assertEqual(replacements, [
            (home_config, b"description: local\n", home_config.read_bytes()),
            (self.config, b"description: project\n", empty_config),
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

    # @proves s-kg7jra
    # @proves s-tc0157
    # @proves s-tc0158
    # @proves s-r7m4jp
    # {#ut-c9hw2x}
    def test_state_defaults_to_parent_identity_but_allows_explicit_values(self):
        with patch.object(cli, "process_app", return_value="shell") as process, (
            patch.object(cli.os, "getppid", return_value=42)
        ), patch.object(cli, "set_state") as update:
            self.assertEqual(self.invoke("state", "working", "Running tests"),
                             (0, "", ""))
            process.assert_called_once_with(42)
            update.assert_called_once_with(
                Path.cwd().resolve(), "shell", "42", "working", "Running tests",
                pid=None,
            )
            update.reset_mock()
            self.assertEqual(self.invoke(
                "state", "--app", "editor", "--session", "other", "--clear",
            ), (0, "", ""))
            update.assert_called_once_with(Path.cwd().resolve(), "editor", "other", None)

    # @proves s-v9c6mx
    # {#ut-u6s9qk}
    def test_setting_either_state_form_requires_a_nonempty_reason(self):
        address = "state.app(editor).session(review)"
        with patch.object(cli, "set_state") as update:
            for command in (("state", "--app", "editor"), ("set", address)):
                for missing in ((), ("",), ("  ",)):
                    with self.subTest(command=command, reason=missing):
                        code, _, error = self.invoke(*command, "working", *missing)
                        self.assertEqual(code, 1)
                        self.assertIn("reason", error)
            update.assert_not_called()

    # @proves s-k8w4qn
    # @proves s-t7j3vm
    # {#ut-k4m6zx}
    def test_legacy_zsh_hook_writes_a_reason_for_the_direct_parent_only(self):
        command = ("state", "--app", "zsh", "--session", "42")
        with patch.object(cli.os, "getppid", return_value=42), patch.object(
            cli, "process_app", return_value="zsh",
        ) as process, patch.object(cli, "set_state") as update:
            for state, reason in (("working-echo", "echo"),
                                  ("completed", "Shell command"),
                                  ("error-" + "x" * 121, "x" * 120)):
                with self.subTest(state=state):
                    self.assertEqual(self.invoke(*command, state), (0, "", ""))
                    update.assert_called_once_with(Path.cwd().resolve(), "zsh", "42",
                                                   state, reason, pid=42)
                    update.reset_mock()

            invalid = ((*command, "blocked"), (*command, "working", ""),
                       (*command, "working", "--pid", "42"),
                       ("state", "--app", "zsh", "--session", "43", "working"),
                       ("state", "--app", "zsh", "working"),
                       ("set", "state.app(zsh).session(42)", "working"))
            for invocation in invalid:
                self.assertIn("nonempty reason", self.invoke(*invocation)[2])
            process.return_value = "bash"
            self.assertIn("nonempty reason", self.invoke(*command, "working")[2])
            process.side_effect = ValueError("owner disappeared")
            self.assertIn("nonempty reason", self.invoke(*command, "working")[2])
            update.assert_not_called()

    # @proves s-j7q2cm
    # {#ut-c6q2vh}
    def test_setting_either_state_form_passes_explicit_owner_and_reason(self):
        address = "state.app(editor).session(review)"
        reason = "Waiting on review"
        with patch.object(cli, "set_state") as update:
            for command in (("state", "--app", "editor", "--session", "review"),
                            ("set", address)):
                with self.subTest(command=command):
                    self.assertEqual(
                        self.invoke(*command, "blocked", reason, "--pid", "91"),
                        (0, "", ""),
                    )
                    update.assert_called_once_with(
                        Path.cwd().resolve(), "editor", "review", "blocked",
                        reason, pid=91,
                    )
                    update.reset_mock()

    # @proves s-w2q3nf
    # @proves s-a3r8vw
    # {#ut-h7r2jx}
    def test_state_write_infers_a_live_app_owner_or_reports_failure(self):
        path = self.directory / ".tuicolors-state"
        target = ("in", str(self.directory))
        editor = SimpleNamespace(app="editor", parent_pid=1)
        active = "state.app(editor).session(active)"
        with patch.object(cli.os, "getppid", return_value=42), patch(
            "tuicolors_state._process_info", return_value=editor,
        ):
            self.assertEqual(self.invoke("set", active, "working", "Build", *target),
                             (0, "", ""))
        record = read_state_file(path)["editor"]["active"]
        self.assertEqual((record["pid"], record["reason"]), (42, "Build"))
        before = path.read_bytes()
        with patch("tuicolors_state._process_info", return_value=PROCESS_GONE):
            code, _, error = self.invoke("set", active, "blocked", "Review", *target)
        self.assertEqual(code, 1)
        self.assertIn("owning PID", error)
        self.assertEqual(path.read_bytes(), before)

    # @proves s-y8m3wf
    # @proves s-d4j7vc
    # {#ut-z8c3vx}
    def test_version_prints_the_package_release_number(self):
        version = json.loads((ROOT / "package.json").read_text())["version"]
        for option in ("-v", "--version"):
            with self.subTest(option=option), io.StringIO() as output, redirect_stdout(output):
                with self.assertRaises(SystemExit) as result:
                    cli.main([option])
                self.assertEqual(result.exception.code, 0)
                self.assertEqual(output.getvalue(), version + "\n")

    # @proves s-f4q3bp
    # @proves s-g7xc21
    # @proves s-z9md5v
    # @proves s-d3cev8
    # @proves s-f9m2xa
    # @proves s-cj62qs
    # {#ut-k3m4zp}
    def test_scoped_state_writes_clear_only_the_addressed_session(self):
        (self.directory / ".git").mkdir()
        self.config.write_text(serialize_config({
            "dir(*)": {"app(codex)": {"state-file": "run-state.yml"}},
        }), encoding="utf-8")
        config = self.config.read_bytes()
        state_file = self.directory / "run-state.yml"
        target = ("in", str(self.directory))
        base = "state.app(codex).session"
        keep = f"{base}(Window.42B)"
        explicit = f"{base}(Window.42*)"
        implicit = f"{base}()"
        owner = str(os.getpid())
        reason = "Checking the editor"

        def recorded_values():
            sessions = read_state_file(state_file).get("codex", {})
            return {session: record["state"] for session, record in sessions.items()}

        with patch.object(cli.os, "getppid", return_value=42):
            for path, value in ((keep, "working"), (explicit, "true"),
                                (implicit, "completed")):
                self.assertEqual(
                    self.invoke("set", path, value, reason, "--pid", owner, *target),
                    (0, "", ""),
                )
            self.assertEqual(recorded_values(), {
                "Window.42B": "working", "Window.42*": "true", "42": "completed",
            })
            record = read_state_file(state_file)["codex"]["Window.42*"]
            self.assertEqual(record["reason"], reason)
            self.assertEqual(record["pid"], int(owner))
            before = state_file.read_bytes()
            for invalid in ("state.app(codex)", "state.app().session(A)",
                            f"{explicit}.tail", "state.session(A).app(codex)",
                            "state.app(cod(ex).session(ID)", f"{base}(I(D)"):
                with self.subTest(path=invalid):
                    for command in (("set", invalid, "working", reason),
                                    ("clear", invalid)):
                        code, _, error = self.invoke(*command, *target)
                        self.assertEqual(code, 1)
                        self.assertIn("state.app(APP).session(ID)", error)
                    self.assertEqual(state_file.read_bytes(), before)
            self.assertEqual(self.invoke("clear", explicit, *target), (0, "", ""))
            self.assertEqual(recorded_values(), {"Window.42B": "working",
                                                 "42": "completed"})
            self.assertEqual(self.invoke("clear", implicit, *target), (0, "", ""))
        self.assertEqual(recorded_values(), {"Window.42B": "working"})
        self.assertEqual(self.config.read_bytes(), config)
        self.assertFalse((self.directory / ".tuicolors-state").exists())

    # @proves s-f84n2p
    # {#ut-r3nv6q}
    def test_clear_uses_the_same_configuration_scope_as_set(self):
        cases = (
            ("codex", "state(foo).cursor.colors",
             ("*", "codex", "foo", "cursor.colors")),
            ("bash", "label", ("*", "*", "*", "label")),
            ("bash", "dir(.).app(codex).cursor.colors",
             (".", "codex", "*", "cursor.colors")),
        )
        with patch.object(cli, "current_app") as app, patch.object(
            cli, "clear_scoped_variable",
        ) as clear:
            for caller, field, scope in cases:
                with self.subTest(caller=caller, field=field):
                    app.return_value = caller
                    self.assertEqual(self.invoke("clear", field, "in", "~/project"),
                                     (0, "", ""))
                    clear.assert_called_once_with(self.directory, *scope)
                    clear.reset_mock()
            code, _, error = self.invoke("clear", "app(codex).dir(*).cursor")
            self.assertEqual(code, 1)
            self.assertIn("order", error)
            clear.assert_not_called()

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

    # @proves s-m3k8yd
    # {#it-t6p8cw}
    def test_install_references_a_non_codex_package_theme(self):
        package = self.directory / "zsh"
        package.mkdir()
        config = self.home / ".tuicolors"
        config.write_text("- include: default\n- description: mine\n")
        theme = package / "theme.yml"
        theme.write_text("theme: {description: My shell}\n")
        module = SimpleNamespace(__file__=str(package / "__init__.py"), configure=Mock())
        with patch.object(cli, "app_module", return_value=module), patch(
            "tuicolors_themes.APP_THEME_DIR", self.directory,
        ):
            for _ in range(2):
                code, _, error = self.invoke("install", "zsh")
                self.assertEqual(code, 0, error)
        self.assertEqual(module.configure.call_count, 2)
        self.assertFalse((self.registry / "app_zsh").exists())
        self.assertEqual(read_config(config), [
            {"state(launched)": "$state(completed)"},
            {"state(launched*)": "$state(completed*)"},
            {"include": "app(zsh)"}, {"include": "default"}, {"description": "mine"},
        ])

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
    # @proves s-v6h2nd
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
            args = ("pick", "dir(.).app(codex).theme")
            options = ("in", str(self.directory))
            original = self.history.read_bytes()
            self.assertEqual(self.invoke(*args, *options), (0, "", ""))
            picker.assert_called_once_with(
                ["amber", "alpha", "alpine", "apple", "beta", *sorted(
                    path.name for path in (ROOT / "modules/default-theme-pack").iterdir()
                    if path.is_file() and path.name[0].islower() and not path.suffix
                )], self.directory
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
            "set", "dir(.).app(codex).theme", "apple",
            "in", str(self.directory),
        ), (0, "", ""))
        self.assertEqual(self.config.read_bytes(), picked)

    # @proves s-n6mp2v
    # @proves s-tc0098
    # @proves s-kr83bf
    # @proves s-d3n5lw
    # {#ut-g7r3mc}
    def test_set_theme_updates_history_for_named_and_random_selection(self):
        self.install_palette("alpha", "alpha palette")
        self.install_palette("beta", "beta palette")
        scope = ("in", str(self.directory))
        self.assertEqual(self.invoke("set", "theme", "alpha", *scope), (0, "", ""))
        before = self.config.read_bytes()
        self.assertEqual(self.invoke("set", "state(working).theme", "alpha", *scope)[0], 1)
        self.assertEqual(self.config.read_bytes(), before)
        history = yaml.safe_load(self.history.read_text())
        self.assertEqual(set(history), {"alpha"})
        with patch("tuicolors_config.choice", return_value="beta"):
            self.assertEqual(
                self.invoke("set", "theme", "random", *scope), (0, "beta\n", "")
            )
        recent = yaml.safe_load(self.history.read_text())
        self.assertEqual(recent["alpha"], history["alpha"])
        self.assertGreater(recent["beta"], recent["alpha"])
        self.assertIn({"include": "theme(beta)"}, read_config(self.config)["dir(*)"])
        self.assertEqual(self.invoke("set", "dir(.).app(codex).theme", "alpha", *scope), (0, "", ""))
        selected = Config(self.directory)
        self.assertEqual(selected.for_app("codex").values["theme.description"].value, "alpha palette")
        self.assertEqual(selected.for_app("zsh").values["theme.description"].value, "beta palette")

    # @proves s-ad9v4k
    # @proves s-j6t2my
    # @proves s-y4q8vz
    # @proves s-t9e6bh
    # {#ut-w9p6ak}
    def test_add_theme_appends_and_records_scoped_selections(self):
        (self.home / ".git").mkdir()
        self.install_palette("base")
        self.install_palette("overlay")
        with patch.object(cli.Path, "cwd", return_value=self.directory):
            self.assertEqual(self.invoke("set", "theme", "base"), (0, "", ""))
            self.assertEqual(self.invoke("add", "theme", "overlay"), (0, "", ""))
            rows = read_config(self.config)["dir(*)"]
            self.assertEqual(rows, [{"include": "theme(base)"}, {"include": "theme(overlay)"}])
            history = yaml.safe_load(self.history.read_text())
            self.assertGreater(history["overlay"], history["base"])

            before = self.config.read_bytes()
            other = self.home / "other directory"
            other.mkdir()
            field = "dir(.).app(codex).theme"
            target = ("in", "~/other directory")
            self.assertEqual(self.invoke("set", field, "base", *target), (0, "", ""))
            self.assertEqual(self.invoke("add", field, "overlay", *target), (0, "", ""))
            scoped = read_config(other / ".tuicolors")
            self.assertEqual(scoped["dir(.)"], [{"app(codex)": rows}])
            self.assertEqual(self.config.read_bytes(), before)
            self.assertEqual(
                self.invoke("add", "state(working).theme", "overlay")[0], 1
            )
            self.assertEqual(self.config.read_bytes(), before)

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
        self.assertEqual(list(report), sorted(report))
        self.assertTrue({"amber", "default", "shore"} <= report.keys())
        self.assertEqual(report["amber"], "Warm light")
        self.assertIn("grayscale", report["default"])
        self.assertEqual(report["shore"], "Ocean air")

    # @proves s-p4c9mv
    # @proves s-a8n3qw
    # @proves s-m5e8bt
    # @proves s-k6y3dg
    # @proves s-w9u4pc
    # @proves s-f1z8mq
    # @proves s-g6r9vn
    # {#ut-s3j8mr}
    def test_find_themes_searches_catalog_fields_without_writing(self):
        self.install_palette("block_name", "Unnamed palette")
        self.install_palette("around", "A BLOCKed feeling")
        self.install_palette("shared_search", "Outdated palette")
        (self.shared_themes / "shared_search").write_text(
            "theme: {description: Current shared palette}\n"
        )
        (self.registry / "z_style.yml").write_text(
            "description: Evening theme\n"
            "state(night):\n"
            "  wallpaper: Wallpapers/Sunset.PNG\n"
            "  cursor: {shape: block}\n"
        )
        self.config.write_text("invalid YAML: [")
        (self.directory / ".tuicolors-state").write_text("state: working\n")
        self.history.parent.mkdir(parents=True)
        self.history.write_text("around: 0\n")

        def snapshot():
            return {path: path.read_bytes() if path.is_file() else None
                    for path in self.home.rglob("*")}

        before = snapshot()
        cases = {
            "bLoCk": {"around": "A BLOCKed feeling",
                      "block_name": "Unnamed palette",
                      "z_style": "Evening theme"},
            "wallpaper": {"z_style": "Evening theme"},
            "*/sUNse?.[pP][nN][gG]": {"z_style": "Evening theme"},
            "BLOCK_?AME": {"block_name": "Unnamed palette"},
            "current shared": {"shared_search": "Current shared palette"},
            "outdated palette": {},
            "no-theme-has-this-term": {},
        }
        for pattern, expected in cases.items():
            with self.subTest(pattern=pattern):
                code, output, error = self.invoke("find", "themes", pattern)
                self.assertEqual((code, error), (0, ""))
                self.assertEqual(list(yaml.safe_load(output).items()),
                                 list(expected.items()))
        code, output, error = self.invoke("find", "themes", "GRAYSCALE")
        self.assertEqual((code, error), (0, ""))
        self.assertIn("grayscale", yaml.safe_load(output)["default"])
        self.assertEqual(snapshot(), before)

    # @proves s-r7h2zx
    # @proves s-v2x8mj
    # {#ut-b6r3mg}
    def test_find_themes_follows_readable_branches_of_a_composed_theme(self):
        themes = {
            "a_composite": "- description: Mixed visual settings\n"
                               "- include: missing\n"
                               "- include: broken\n"
                               "- include: a_composite\n"
                               "- cursor: {shape: bar}\n"
                               "- app(editor):\n"
                               "  - include: ./parts/component\n",
            "parts/component": "include: nested_wallpaper\n",
            "nested_wallpaper": "state(night): {wallpaper: image.png}\n",
            "broken": "invalid YAML: [",
        }
        for name, definition in themes.items():
            destination = self.registry / name
            destination.parent.mkdir(exist_ok=True)
            destination.write_text(definition)

        for pattern, expected in (
            ("image.png", {"a_composite": "Mixed visual settings",
                           "nested_wallpaper": "No description provided."}),
            ("bar", {"a_composite": "Mixed visual settings"}),
        ):
            with self.subTest(pattern=pattern):
                code, output, _ = self.invoke("find", "themes", pattern)
                self.assertEqual(code, 0)
                self.assertEqual(yaml.safe_load(output), expected)

    # @proves s-tc0107
    # @proves s-g6r9vn
    # {#ut-z6mk3d}
    def test_named_description_precedes_themes_yaml_settings(self):
        self.install_palette("shore", "Ocean air")
        description, settings = inspection.describe_theme("shore").split("\n\n", 1)
        self.assertEqual(description, "Ocean air")
        self.assertEqual(yaml.safe_load(settings), {"theme": {
            "name": "shore",
            "lighter": {"colors": {"bg": "white", "font": "black"}},
            "darker": {"colors": {"bg": "navy", "font": "white"}},
        }})
        (self.registry / "rules.yml").write_text(
            "- state(working): {colors: {bg: white}}\n", encoding="utf-8"
        )
        description, settings = inspection.describe_theme("rules").split("\n\n", 1)
        self.assertEqual(description, "No description provided.")
        self.assertEqual(yaml.safe_load(settings), [
            {"state(working)": {"colors": {"bg": "white"}}},
            {"theme": {"name": "rules"}},
        ])
        (self.shared_themes / "shore").write_text("description: Updated shared palette\n")
        self.assertTrue(inspection.describe_theme("shore").startswith("Updated shared palette\n"))

    # @proves s-tc0110
    # @proves s-x8f3jq
    # @proves s-u2v7c9
    # {#ut-k9q8mc}
    def test_stack_merges_compatible_settings_but_preserves_state_order(self):
        self.install_palette("earlier")
        self.install_palette("shore")
        self.config.write_text(
            "- include: earlier\n"
            "- include: shore\n"
            "- theme: {lighter: {colors: {bg: silver}}}\n"
            "- app(codex):\n"
            "  - state(working): {colors: {font: red}}\n"
            "  - state(*): {colors: {bg: blue}}\n"
            "  - state(working): {colors: {font: yellow}}\n"
            "  - state(working): {cursor: $theme.lighter}\n"
            "  - state(working): {cursor: {shape: bar}}\n"
            "  - state(working): {cursor: {colors: {bg: red}}}\n"
            "  - state(working): {cursor: {colors: {font: black}}}\n"
            "  - state(working):\n"
            "      palette: {red: {bg: black}, blue: {bg: navy}}\n"
            "  - state(working): {palette: {red: {font: white}}}\n"
        )
        stacked = inspection.describe_stack(Config(self.directory))
        self.assertEqual(stacked["theme"]["name"], "shore")
        self.assertEqual(stacked["theme"]["lighter"]["colors"],
                         {"bg": "silver", "font": "black"})
        self.assertEqual(stacked["app(codex)"], [
            {"state(working)": {"colors": {"font": "red"}}},
            {"state(*)": {"colors": {"bg": "blue"}}},
            {"state(working)": {"colors": {"font": "yellow"}, "cursor": "$theme.lighter"}},
            {"state(working)": {"cursor": {
                "shape": "bar", "colors": {"bg": "red", "font": "black"},
            }, "palette": {
                "red": {"bg": "black", "font": "white"}, "blue": {"bg": "navy"},
            }}},
        ])

    # @proves s-mk9q2f
    # {#ut-n8q6tf}
    def test_stack_preserves_every_function_include_without_evaluating_it(self):
        self.install_function("context", "exit 1")
        self.install_function("other", "exit 2")
        rows = [
            {"theme": {"description": "Before"}},
            {"include": "function(context)"},
            {"include": "function(other)"},
            {"theme": {"description": "After"}},
        ]
        self.config.write_text(serialize_config({"app(codex)": rows}))
        self.assertEqual(inspection.describe_stack(Config(self.directory)), {
            "app(codex)": rows,
        })

    # @proves s-tk8n3q
    # {#ut-e8m2pd}
    def test_describe_function_fields_use_selected_context(self):
        self.install_function(
            "context",
            'printf \'state(%s): {context: "%s/%s/%s"}\\n\' '
            '"$3" "${1##*/}" "$2" "$3"',
        )
        self.config.write_text(serialize_config({
            "app(codex)": {"include": "function(context)"},
        }))
        state = self.directory / ".tuicolors-state"
        self.record_state(state, "codex", "live", "working")
        explicit = "app(codex).state(blocked-interacted).context"
        with patch.dict(os.environ, {"CODEX_SESSION_ID": "live"}):
            result = yaml.safe_load(inspection.describe(
                self.directory, [explicit, "context", "theme.name"], "codex",
            ))
        self.assertEqual(result, {
            explicit: "project/codex/blocked-interacted",
            "context": "project/codex/working",
            "theme.name": "context",
        })

    # @proves s-hf4m8d
    # {#ut-m4t7nc}
    def test_describe_function_state_globs_use_concrete_states(self):
        self.install_function(
            "context",
            'printf \'context: "%s"\\n'
            'theme: {lighter: {colors: {bg: navy}}}\\n\' "$3"',
        )
        self.config.write_text(serialize_config({
            "include": "function(context)",
            "state(working)": {"colors": {"bg": "blue"}},
            "state(working-fetch)": {"colors": {"bg": "red"}},
            "state(waiting*)": "$theme.lighter",
        }))
        with patch.object(inspection, "current_state", return_value="waiting-network"):
            result = yaml.safe_load(inspection.describe(
                self.directory, ["state(working*).context",
                                 "state(waiting*).context",
                                 "state(waiting*).colors.bg",
                                 "state(error*).context"], "codex",
            ))
        self.assertEqual(result, {
            "state(working*).context": {
                "working": "working", "working-fetch": "working-fetch",
            },
            "state(waiting*).context": {"waiting-network": "waiting-network"},
            "state(waiting*).colors.bg": {"waiting-network": "#000080"},
            "state(error*).context": {},
        })

    # @proves s-tc0114
    # @proves s-n7g3qk
    # @proves s-u4w9fc
    # {#ut-z8pm3r}
    def test_described_color_frames_are_resolved_and_keep_frame_durations(self):
        self.config.write_text(
            "state(working): {colors: {bg: [0.8 * blue, 250, red, 720]}}\n"
            "pattern: ['#ff0000', 300, '#00ff00', stop]\n"
            "state(blocked):\n"
            "  colors:\n"
            "    bg: [$pattern, 3000000000, '#0000ff', stop]\n"
            "    font: [[white, black], stop]\n"
            "state(held):\n"
            "  colors: {bg: [[default, stop], 400, white], font: default}\n"
        )
        config = Config(self.directory)
        colors = inspection.colors_for(
            config, config.for_app("codex"), "working", ("bg",), pattern=False
        )
        self.assertEqual(colors, {"bg": ["#0000cc", 250, "#ff0000", 720]})
        self.assertEqual(yaml.safe_load(inspection.describe(
            self.directory, ["app(codex).state(blocked).colors"], "codex",
        )), {
            "bg": [["#ff0000", 300, "#00ff00", "stop"],
                   3000000000, "#0000ff", "stop"],
            "font": [["#ffffff", 500, "#000000", 500], "stop"],
        })
        self.assertEqual(yaml.safe_load(inspection.describe(
            self.directory, ["app(codex).state(held).colors"], "codex",
        )), {"bg": [["default", "stop"], 400, "#ffffff", 500], "font": None})

    # @proves s-tc0105
    # @proves s-tc0106
    # @proves s-b5x8n2
    # @proves s-tc0109
    # @proves s-p3x5jn
    # @proves s-qf64r9
    # @proves s-b1v6td
    # @proves s-k8c4mx
    # {#ut-v8rg2n}
    def test_describe_resolves_the_effective_scope_without_changing_state(self):
        self.install_palette("old")
        self.install_palette("current")
        (self.registry / "title_only.yml").write_text(
            "state(working): {title: 's/^/Working: /'}\n", encoding="utf-8"
        )
        self.config.write_text(
            "- include: old\n"
            "- state(completed): $theme.darker\n"
            "- app(codex):\n"
            "  - include: current\n"
            "  - theme: {lighter: {colors: {bg: yellow}}}\n"
            "  - state(working): $theme.lighter\n"
            "- app(zsh): {include: title_only}\n"
        )
        state = self.directory / ".tuicolors-state"
        self.record_state(state, "codex", "live", "working")
        read_config(self.config)
        before = {path: path.read_bytes() for path in (state, self.config)}
        with patch.dict(os.environ, {"CODEX_SESSION_ID": "live"}):
            names = yaml.safe_load(inspection.describe(
                self.directory, ["theme.name", "app(zsh).theme.name"], "codex"
            ))
            self.assertEqual(names, {"theme.name": "current",
                                     "app(zsh).theme.name": "title_only"})
            theme = yaml.safe_load(inspection.describe(self.directory, ["theme"], "codex"))
            self.assertEqual(theme["name"], "current")
            self.assertEqual(theme["lighter"]["colors"], {"bg": "yellow", "font": "black"})
            settings = yaml.safe_load(inspection.describe(self.directory, [], "codex"))
            self.assertIn("app(codex)", settings)
            self.assertEqual(settings["app(zsh)"]["theme"]["name"], "title_only")
            result = yaml.safe_load(inspection.describe(
                self.directory, ["colors.bg", "dir(.).app(co*).state(*).colors.bg"], "codex"
            ))
        self.assertEqual(result["colors.bg"], "#ffff00")
        self.assertEqual(result["dir(.).app(co*).state(*).colors.bg"], {
            "codex": {"working": "#ffff00", "completed": "#000080"},
        })
        self.assertEqual({path: path.read_bytes() for path in before}, before)
        with self.assertRaisesRegex(ValueError, "order"):
            inspection.describe(self.directory, ["state(working).app(codex).colors"], "codex")

    # @proves s-k1w7vh
    # {#ut-d2r4j8}
    def test_set_idle_timeouts_in_specific_and_wildcard_state_scopes(self):
        self.config.write_text("app(codex): {timeouts: {idle: [120000]}}\n")
        target = ("in", str(self.directory))
        self.assertEqual(self.invoke(
            "set", "app(codex).state(*).timeouts.idle", "[60000]", *target,
        ), (0, "", ""))
        self.assertEqual(self.invoke(
            "set", "app(codex).state(blocked).timeouts.idle", "[30000]",
            *target,
        ), (0, "", ""))
        settings = Config(self.directory).for_app("codex")
        self.assertEqual(settings.idle_timeouts, (120.0,))
        self.assertEqual(settings.idle_timeouts_for("working"), (60.0,))
        self.assertEqual(settings.idle_timeouts_for("blocked"), (30.0,))

    # @proves s-s9d1ht
    # {#ut-r5g3x6}
    def test_clear_state_idle_timeouts_restores_inherited_thresholds(self):
        self.config.write_text(
            "app(codex):\n"
            "  timeouts: {idle: [120000]}\n"
            "  state(*): {timeouts: {idle: [60000]}}\n"
            "  state(blocked): {timeouts: {idle: []}, colors: {bg: blue}}\n"
        )
        target = ("in", str(self.directory))
        self.assertEqual(self.invoke(
            "clear", "app(codex).state(blocked).timeouts.idle", *target,
        ), (0, "", ""))
        settings = Config(self.directory).for_app("codex")
        self.assertEqual(settings.idle_timeouts_for("blocked"), (60.0,))
        self.assertEqual(settings.color("blocked"), [("blue", None)])
        self.assertEqual(self.invoke(
            "clear", "app(codex).state(*).timeouts.idle", *target,
        ), (0, "", ""))
        settings = Config(self.directory).for_app("codex")
        self.assertEqual(settings.idle_timeouts, (120.0,))
        self.assertEqual(settings.idle_timeouts_for("blocked"), (120.0,))

    # @proves s-r6t1mv
    # {#ut-z6m9p2}
    def test_describe_state_idle_timeouts_uses_effective_milliseconds(self):
        (self.home / ".tuicolors").write_text(
            "timeouts: {idle: [120000, 600000]}\n"
        )
        self.config.write_text(
            "app(codex):\n"
            "  state(blocked): {timeouts: {idle: [30000, 60000.5]}}\n"
            "  state(completed): {timeouts: {idle: []}}\n"
        )
        for state, expected in (
            ("blocked", [30000, 60000.5]), ("completed", []),
            ("working", [120000, 600000]),
        ):
            with self.subTest(state=state):
                field = (f"dir({self.directory}).app(codex)"
                         f".state({state}).timeouts.idle")
                code, output, error = self.invoke("describe", field)
                self.assertEqual((code, error), (0, ""))
                self.assertEqual(yaml.safe_load(output), expected)

        self.config.write_text(serialize_config([
            *ordered_rows(read_config(self.config)), {"timeouts": {"idle": [90000]}},
        ]))
        field = (f"dir({self.directory}).app(codex)"
                 ".state(blocked).timeouts.idle")
        code, output, error = self.invoke("describe", field)
        self.assertEqual((code, error), (0, ""))
        self.assertEqual(yaml.safe_load(output), [90000])

    # @proves s-rr6mt8
    # @proves s-qm5kx7
    # @proves s-tc0164
    # @proves s-w6k9nx
    # {#ut-d6v9kp}
    def test_bundled_home_config_sets_state_roles_and_state_file(self):
        template = Path(cli.__file__).with_name("tuicolors_default")
        (self.home / ".tuicolors").write_bytes(template.read_bytes())
        app = Config(self.directory).for_app("custom")
        self.assertEqual(app.path, self.directory / ".tuicolors-state")
        for state, color in (
            ("working", "0.64 * gray"), ("completed", "black"), ("error", "dark red"),
            ("launched", "black"),
        ):
            for suffix in ("", "-interacted", "-interacted-idle-1"):
                with self.subTest(state=state + suffix):
                    self.assertEqual(app.color(state + suffix, fallback=False), [(color, None)])
        self.assertEqual(read_config(template, persist=False)[:3], [
            {"state(launched)": "$state(completed)"},
            {"state(launched*)": "$state(completed*)"},
            {"include": "theme(default)"},
        ])

    # @proves s-yr5j82
    # @proves s-n4v7jk
    # @proves s-j2n8v6
    # @proves s-a9b3wn
    # @proves s-r1k7mt
    # {#ut-g4v8xj}
    def test_command_manual_specifies_invocations_defaults_and_examples(self):
        manual = (ROOT / "man/man1/tuicolors.1").read_text()
        self.assertIn(".Dt TUICOLORS 1", manual)
        self.assertIn("Terminal input and inactivity select the activity states described in\n"
                      ".Xr tuicolors 5 .", manual)
        for command in (
            "run", "restart", "set", "clear", "pick", "color", "statefile",
            "state", "setup", "install", "uninstall", "theme install",
            "theme list", "theme uninstall", "describe", "describe themes",
            "describe theme", "find themes", "reset", "allow-in-git",
        ):
            self.assertRegex(manual, rf"(?m)^(?:\.It Cm|\.Cm) {command}\b")
        self.assertIn("Its state selector defaults to\n.Sq *", manual)
        self.assertIn("Fl Fl pid", manual)
        self.assertRegex(manual, r"(?im)^\.Ar (?:[\w-]+ )*reason\b")
        self.assertIn("The current directory is the default.", manual)
        self.assertIn("The omitted value is\n.Cm true", manual)
        self.assertIn(".Sh EXAMPLES\n.Bd -literal -offset indent", manual)
        self.assertIn('tuicolors set theme.lighter.colors.bg', manual)
        self.assertIn("installation warns once\nfor that terminal kind", manual)
        self.assertIn("one installation warning per terminal kind and effect", manual)
        self.assertIn("include: app(APP)", manual)
        self.assertIn("List bundled and personal theme names.", manual)
        self.assertIn("Remove a personal theme.", manual)
        self.assertIn(
            "tuicolors set 'state(blocked).colors.bg' "
            "'[[red, lime, stop], 2000, blue, stop]'", manual,
        )

    # @proves s-w3kt8n
    # @proves s-r6xc3n
    # @proves s-zw6c8n
    # @proves s-d7r9k3
    # @proves s-d8q1nw
    # @proves s-k2j8vr
    # @proves s-j7m4qh
    # @proves s-j4x2kg
    # @proves s-s8mz4x
    # @proves s-k4w8vz
    # @proves s-t2gv9c
    # @proves s-p8f4cw
    # @proves s-x3a7pn
    # @proves s-z2w6jb
    # @proves s-q9c4zr
    # @proves s-f4j9ux
    # @proves s-v7a3qx
    # @proves s-h3z2ak
    # @proves s-h6v3qf
    # @proves s-g1c7vn
    # @proves s-k3r8mz
    # {#ut-j4rm8c}
    def test_configuration_manual_documents_behavior_and_formats(self):
        manual = (ROOT / "man/man5/tuicolors.5").read_text()
        self.assertIn(".Dt TUICOLORS 5", manual)
        self.assertIn(".Pa ~/.tuicolors\nfirst, then configuration files", manual)
        self.assertIn("the last matching rule wins for each color", manual)
        for syntax in ("dir", "app", "state"):
            self.assertIn(f".It Ic {syntax} Ns Pq Ar pattern", manual)
        self.assertIn("dir(*).app(codex).state(working).colors", manual)
        for field in ("colors", "cursor", "selection", "title", "wallpaper",
                      "shader", "state-file", "theme", "include", "allow-in-git"):
            self.assertRegex(manual, rf"(?m)^\.(?:It )?Ic {field}")
        for example in ("#050505", "(12,23,45)", "0.8 * blue", "500 ms default"):
            self.assertIn(example, manual)
        self.assertIn(f"version: {VERSION}", manual)
        for name in ("states:", "app(codex):", "state(example-session):", "state:", "pid:", "timestamp:",
                     "reason:"):
            self.assertIn(name, manual)
        self.assertIn(".Sh ANSI PALETTE", manual)
        self.assertIn("black , red , green , yellow , blue , purple , cyan ,\nand", manual)
        self.assertIn("Each indexed ANSI color is shared by foreground and background.", manual)
        self.assertIn(".Ql colors: $theme.lighter.palette.black", manual)
        self.assertIn("state(blocked): [$theme.darker, 600, $theme.lighter, 400]", manual)
        self.assertIn("total play time of the preceding pattern", manual)
        self.assertIn("preserves the pattern's internal frame timing", manual)
        self.assertIn("[[red, lime, stop], 2000, blue, stop]", manual)
        self.assertIn("red for 500 ms, green for 1500 ms, then blue indefinitely", manual)
        self.assertIn(".Sh ACTIVITY STATES", manual)
        activity = manual.split(".Sh ACTIVITY STATES\n", 1)[1]
        self.assertIn("Input in the monitored terminal selects", activity)
        self.assertIn("Display rules match the displayed state name.",
                      activity)
        self.assertIn(".Ql state(blocked)\ndoes not match\n"
                      ".Ic blocked-interacted .", activity)
        self.assertIn(
            "- state(blocked*): {colors: {bg: red, font: white}}\n"
            "- state(blocked-interacted): {colors: {bg: blue}}\n",
            activity,
        )
        self.assertIn(".Ic -idle-1", activity)
        self.assertIn(".Ic -idle-2", activity)
        self.assertIn(".Ic -interacted-idle", activity)
        self.assertIn(".Ic -interacted-idle-1", activity)
        self.assertIn(".Ic -interacted-idle-2", activity)
        self.assertIn("Before the first keypress, timeout rules match the "
                      "reported state.", activity)
        self.assertIn("After a keypress, timeout rules match the reported "
                      "state with", activity)
        self.assertIn("Each schedule applies throughout its own idle levels.",
                      activity)
        self.assertIn(".Pa ~/.tuicolors", activity)
        self.assertIn("in a directory, app, or state scope", activity)
        self.assertIn("An explicit empty list disables inherited idle thresholds",
                      activity)
        self.assertIn("milliseconds from entry into the base state", activity)
        self.assertIn("most recent observed terminal input", activity)
        example = activity.split(".Bd -literal -offset indent\n", 1)[1]
        settings = yaml.safe_load(example.split(".Ed\n", 1)[0])
        if isinstance(settings, dict):
            settings = settings["rules"]
        self.assertEqual(settings[0]["timeouts"]["idle"], [120000, 600000, 900000])
        app = settings[1]["app(codex)"]
        self.assertEqual(app["state(blocked)"]["colors"], [
            "$theme.lighter", "$theme.darker",
        ])
        self.assertEqual(app["state(blocked)"]["timeouts"]["idle"],
                         [30000, 120000])
        self.assertEqual(app["state(blocked-interacted)"]["colors"],
                         "$theme.darker.colors")
        self.assertEqual(app["state(blocked-interacted)"]["timeouts"]["idle"],
                         [15000, 60000])
        self.assertEqual(app["state(blocked-idle)"], "$state(blocked)")
        self.assertIn("state(blocked-idle-1)", app)
        self.assertIn(
            "- state(blocked*): {timeouts: {idle: [1, 2, 3, 4]}}\n",
            activity,
        )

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
