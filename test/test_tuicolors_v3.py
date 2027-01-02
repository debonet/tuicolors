from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import pty
import re
import select
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))

from tuicolors_bootstrap import ROOT, add_module_paths

add_module_paths()

from tuicolors_apps import codex, zsh
from tuicolors_colors import checked_frames, resolve
from tuicolors_config import Config, config_sources
from tuicolors_files import VERSION
import tuicolors_state
from tuicolors_state import read_states, selected_state


CLI = ROOT / "bin" / "tuicolors"
CLI_SOURCE = ROOT / "modules" / "cli-and-integrations" / "src"
HOME_TEMPLATE = CLI_SOURCE / "tuicolors_default"
STOCK_THEMES = ROOT / "modules" / "default-theme-pack"
FIXTURE_APP_PIDS = {
    app: 1_000_000 + index
    for index, app in enumerate(("editor", "shell", "codex", "app-0", "app-1"))
}
FIXTURE_APPS = {pid: app for app, pid in FIXTURE_APP_PIDS.items()}


class TuicolorsTests(unittest.TestCase):
    def setUp(self):
        (ROOT / "tmp").mkdir(exist_ok=True)
        temporary = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        # Keep fixture Git ignore updates inside the temporary directory.
        (self.root / ".git").mkdir()
        self.home = self.root / "home"
        self.home.mkdir()
        (self.home / ".tuicolors").write_bytes(HOME_TEMPLATE.read_bytes())
        self.write_config(self.root / ".tuicolors", {"directory-*": [{"app-*": [{"state-file": ".tuicolors-state"}]}]})
        self.directory = self.root / "project"
        self.directory.mkdir()
        self.config = self.directory / ".tuicolors"
        self.states = self.directory / ".tuicolors-state"
        self.env = os.environ | {
            "TERM_PROGRAM": "ghostty", "XDG_RUNTIME_DIR": str(self.root / "runtime"),
            "XDG_CONFIG_HOME": str(self.root / "config"),
            "XDG_STATE_HOME": str(self.root / "state"), "HOME": str(self.home),
            "SHELL": "/bin/sh",
        }
        self.env.pop("CODEX_SESSION_ID", None)
        self.env.pop("CLAUDE_CODE_SESSION_ID", None)
        self.env.pop("CLAUDECODE", None)
        home = patch.dict(os.environ, {"HOME": self.env["HOME"]})
        home.start()
        self.addCleanup(home.stop)
        self.env["PATH"] = f"{Path(sys.executable).parent}:{self.env['PATH']}"
        # The scratch directory is inside the checkout. Keep its tests from
        # inheriting the checkout's live configuration or installed themes.
        (self.root / "sitecustomize.py").write_text(
            "from datetime import datetime, timezone\n"
            "from pathlib import Path\n"
            "from tuicolors_bootstrap import add_module_paths\n"
            "add_module_paths()\n"
            "import tuicolors_config\n"
            "import tuicolors_state\n"
            "from tuicolors_platforms import macos_ghostty\n"
            "macos_ghostty.start_repaint = lambda fd, lock: None\n"
            "root = Path(__file__).resolve().parent\n"
            "config_sources = tuicolors_config.config_sources\n"
            "def fixture_sources(directory, user_config=None):\n"
            "    return [p for p in config_sources(directory, user_config) if p.is_relative_to(root)]\n"
            "tuicolors_config.config_sources = fixture_sources\n"
            f"fixture_pids = {FIXTURE_APP_PIDS!r}\n"
            f"fixture_apps = {FIXTURE_APPS!r}\n"
            "resolve_owner = tuicolors_state._resolve_owner_pid\n"
            "process_info = tuicolors_state._process_info\n"
            "def fixture_owner(app, record):\n"
            "    return fixture_pids[app] if app in fixture_pids else resolve_owner(app, record)\n"
            "def fixture_process(pid):\n"
            "    if pid not in fixture_apps:\n"
            "        return process_info(pid)\n"
            "    return tuicolors_state.ProcessInfo(fixture_apps[pid], 1, datetime(2000, 1, 1, tzinfo=timezone.utc))\n"
            "tuicolors_state._resolve_owner_pid = fixture_owner\n"
            "tuicolors_state._process_info = fixture_process\n"
        )
        self.env["PYTHONPATH"] = os.pathsep.join((str(self.root), str(CLI.parent)))
        sources = patch("tuicolors_config.config_sources", side_effect=self.fixture_sources)
        sources.start()
        self.addCleanup(sources.stop)
        process_info = tuicolors_state._process_info

        def fixture_process(pid):
            if pid in FIXTURE_APPS:
                return tuicolors_state.ProcessInfo(
                    FIXTURE_APPS[pid], 1, datetime(2000, 1, 1, tzinfo=timezone.utc),
                )
            return process_info(pid)

        processes = patch.object(tuicolors_state, "_process_info", fixture_process)
        processes.start()
        self.addCleanup(processes.stop)

    def fixture_sources(self, directory, user_config=None):
        return [path for path in config_sources(directory, user_config) if path.is_relative_to(self.root)]

    def cli(self, *args, event=None, cwd=None, ok=True, caller=None):
        env = dict(self.env)
        if caller == "codex":
            env["CODEX_SESSION_ID"] = "scope-test-session"
        command = [sys.executable, "-B", CLI, *args]
        if args and args[0] in {"set", "color", "statefile", "pick"}:
            # Keep the shell as the caller even if it can optimize its final command.
            command = ["/bin/sh", "-c", '"$@"; exit $?', "sh", *command]
        result = subprocess.run(
            command, cwd=cwd or self.directory, env=env,
            input=json.dumps(event) if event is not None else "", text=True, capture_output=True, timeout=10,
        )
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return result

    def state(self, path=None):
        document = yaml.safe_load((path or self.states).read_bytes())
        return self.session_values(document)

    @staticmethod
    def session_values(document):
        return {
            app: {session: record["state"] for session, record in sessions.items()}
            for app, sessions in read_states(document).items()
        }

    @staticmethod
    def load_config_rules(text):
        document = yaml.safe_load(text)
        if isinstance(document, dict) and "version" in document:
            return document["rules"]
        return document

    def write_config(self, path, document):
        path.write_text(yaml.safe_dump({"version": VERSION, "rules": document}, sort_keys=False))

    def use_exact_home_palette(self):
        self.write_config(self.home / ".tuicolors", {
            "include": "default",
            "state(working)": "$theme.lighter",
            "state(completed)": "$theme.darker",
        })

    def config_sections(self, document, *keys):
        sections = [document]
        for key in keys:
            sections = [
                row[key]
                for section in sections
                for row in (section if isinstance(section, list) else [section])
                if isinstance(row, dict) and key in row
            ]
        return sections

    # @proves s-h7r2km
    # @proves s-r9j5hq
    # @proves s-tk8n3q
    # {#it-m6t9yx}
    def test_describe_expands_a_homebrew_function_in_application_scope(self):
        prefix = self.root / "brew"
        registry = prefix / "share/tuicolors/functions"
        registry.mkdir(parents=True)
        self.env["TUICOLORS_HOMEBREW_PREFIX"] = str(prefix)
        formula = prefix / "Cellar/project-palette/1.0/share/tuicolors/functions"
        formula.mkdir(parents=True)
        executable = formula / "project_palette"
        executable.write_text(
            "#!/bin/sh\n"
            "case \"${1##*/}/$2/$3\" in\n"
            "  'project space/editor/working') color='#16394a' ;;\n"
            "  'project space/editor/completed') color='#10232c' ;;\n"
            "  *) exit 11 ;;\n"
            "esac\n"
            "printf 'colors: {bg: \"%s\", font: red}\\n' \"$color\"\n",
            encoding="utf-8",
        )
        executable.chmod(0o755)
        (registry / executable.name).symlink_to(executable)
        directory = self.root / "project space"
        directory.mkdir()
        self.write_config(directory / ".tuicolors", {"app(editor)": [
            {"include": "function(project_palette)"},
            {"state(working)": {"colors": {"font": "white"}}},
        ]})

        for state, background, foreground in (
            ("working", "#16394a", "#ffffff"),
            ("completed", "#10232c", "#ff0000"),
        ):
            with self.subTest(state=state):
                query = f"app(editor).state({state}).colors"
                result = self.cli("describe", query, cwd=directory)
                self.assertEqual(yaml.safe_load(result.stdout), {
                    "bg": background, "font": foreground,
                })
        result = self.cli("describe", "app(viewer).state(working).theme.name", cwd=directory)
        self.assertEqual(yaml.safe_load(result.stdout), "default")

    def ignored_by_git(self, path):
        result = subprocess.run(
            ["git", "check-ignore", "-q", "--no-index", str(path.relative_to(self.directory))], cwd=self.directory,
        )
        self.assertIn(result.returncode, (0, 1))
        return result.returncode == 0

    # @proves s-tc0043
    # @proves s-tc0044
    # @proves s-tc0045
    # @proves s-tc0052
    # {#it-h7ifjh}
    def test_documented_color_forms_and_sequence(self):
        self.assertEqual(resolve("red"), "#ff0000")
        self.assertEqual(resolve(".8 * blue"), "#0000cc")
        self.assertEqual(resolve("dark dark #FF0000"), "#a30000")
        self.assertEqual(resolve("light 2 * white"), "#ffffff")
        sequence = checked_frames("(12,23,45), 1000, blue, .4 * light 2 * #005500, 250")
        self.assertEqual([(resolve(color), seconds) for color, seconds in sequence],
                         [("#0c172d", 1), ("#0000ff", 0.5), ("#005200", 0.25)])
        self.assertEqual(checked_frames("(12, 23, 45)"), [("(12, 23, 45)", None)])
        self.assertEqual(checked_frames("dark dark gray"), [("dark dark gray", None)])

    # @proves s-tc0044
    # @proves s-tc0040
    # @proves s-tc0041
    # @proves s-tc0042
    # @proves s-tc0052
    # {#it-llz51a}
    def test_catalog_color_names_accept_case_and_arbitrary_separators(self):
        variants = ("Long Distance", "LONG-DISTANCE", "longdistance", "long_distance",
                    "long.distance", "long⚡distance", "long$distance", "long $distance", "long,distance")
        for name in variants:
            with self.subTest(name=name):
                (color, duration), = checked_frames(name)
                self.assertIsNone(duration)
                self.assertEqual(resolve(color), "#6f456e")
        self.assertEqual(resolve("amber"), "#893101")
        self.assertEqual(resolve("goldenamber"), "#ffbf00")
        self.assertEqual(resolve("blue"), "#0000ff")
        self.assertEqual(resolve("rebeccapurple"), "#663399")
        self.assertEqual(resolve("Payne’s gray"), "#536878")
        self.assertEqual(resolve("dark long.distance"), "#593758")
        self.assertEqual(checked_frames(["blue", "gray"]), [("blue", 0.5), ("gray", 0.5)])

    # @proves s-tc0036
    # @proves s-tc0040
    # @proves s-tc0041
    # @proves s-tc0056
    # @proves s-tc0060
    # {#it-te5x6m}
    def test_catalog_names_and_explicit_shades_resolve_through_config(self):
        self.write_config(self.config, {
            "accent": "red",
            "app(codex)": [
                {"state(working)": {"colors": {"bg": "dark.red", "font": "RebeccaPurple"}}},
                {"state(blocked)": {"colors": {"bg": ["dark $accent", "Blue,Gray"]}}},
            ],
        })
        fields = ("app(codex).state(working).colors", "app(codex).state(blocked).colors.bg")
        self.assertEqual(yaml.safe_load(self.cli("describe", *fields).stdout), {
            fields[0]: {"bg": "#8b0000", "font": "#663399"},
            fields[1]: ["#cc0000", 500, "#6699cc", 500],
        })

    # @proves s-rr6mt8
    # @proves s-qm5kx7
    # @proves s-tc0164
    # {#it-0nanuc}
    def test_installer_template_applies_when_read_from_home(self):
        with patch("tuicolors_config.config_sources", return_value=[self.home / ".tuicolors", self.config]):
            defaults = Config(self.directory, home=self.home)
            config = defaults.for_app("custom")
        self.assertEqual(config.path, self.states)
        self.assertEqual(resolve(config.color("working")[0][0]), "#525252")
        self.assertEqual(resolve(config.color("completed")[0][0]), "#000000")
        self.assertIsNone(config.color("working", channel="font"))
        self.assertEqual(resolve(config.color("error")[0][0]), "#8b0000")
        self.assertEqual(config.color("active"), config.color("working"))

    # @proves s-tc0046
    # @proves s-tc0047
    # @proves s-tc0048
    # @proves s-tc0049
    # @proves s-tc0060
    # @proves s-5c0027
    # {#it-60fa3v}
    def test_hsv_opposites_apply_inside_out_and_to_referenced_frames(self):
        self.assertEqual(resolve("opposite_hue (64,128,192)"), "#c08040")
        self.assertEqual(resolve("opposite_saturation (64,128,192)"), "#80a0c0")
        self.assertEqual(resolve("opposite_brightness (64,128,192)"), "#152a3f")
        self.assertEqual(resolve("opposite_brightness 0.8 * red"), "#330000")
        self.assertEqual(resolve("dark opposite_brightness red"), "#000000")
        self.assertEqual(resolve("opposite_brightness light #ececec"), "#000000")
        self.write_config(self.config, [
            {"accent": ["0.8 * red", 300, "0.8 * blue", 400]},
            {"state(working)": {"colors": {"font": "opposite_brightness $accent"}}},
        ])
        frames = self.theme_config().for_app("zsh").color("working", channel="font")
        self.assertEqual([(resolve(color), duration) for color, duration in frames],
                         [("#330000", 0.3), ("#000033", 0.4)])

    # @proves s-tc0021
    # @proves s-tc0022
    # @proves s-tc0015
    # @proves s-tc0020
    # @proves s-5c0001
    # @proves s-tc0027
    # @proves s-tc0028
    # {#it-8olqih}
    def test_layers_match_relative_directories_and_override_fields(self):
        nested = self.directory / "subtree" / "child"
        nested.mkdir(parents=True)
        home_config = self.home / ".tuicolors"
        self.write_config(home_config, {"directory-*": [
            {"app-*": [{"state(error)": {"colors": {"bg": "yellow"}}}]},
            {"app-codex": [{"state(blocked)": {"colors": {"bg": "red"}}}]},
        ]})
        self.write_config(self.config, {
            "directory-subtree/*": [
                {"app-cod*": [{"state(review*)": {"colors": {"bg": "orange"}}}, {"state-file": "logs/codex.yml"}]},
                {"app-codex": [{"state(review-wait)": {"colors": {"bg": "blue"}}}]},
            ],
            "directory-*": [{"app-*": [{"state(review-wait)": {"colors": {"bg": "white"}}}, {"state-file": "state.yml"}]}],
        })
        self.write_config(nested / ".tuicolors", {"directory-.": [
            {"app-codex": [{"state(review*)": {"colors": {"bg": "green"}}}]},
        ]})
        with patch("tuicolors_config.config_sources", return_value=[home_config, self.config, nested / ".tuicolors"]):
            right = Config(nested, home=self.home).for_app("codex")
            editor = Config(nested, home=self.home).for_app("editor")
        with patch("tuicolors_config.config_sources", return_value=[home_config, self.config]):
            other = Config(self.directory, home=self.home).for_app("codex")
        self.assertEqual(right.path, nested / "logs/codex.yml")
        self.assertEqual(other.path, self.directory / "state.yml")
        self.assertEqual(right.color("review-wait"), [("green", None)])
        self.assertEqual(right.color("review-next"), [("green", None)])
        self.assertEqual(right.color("error"), [("yellow", None)])
        self.assertEqual(right.color("blocked"), [("red", None)])
        self.assertEqual(other.color("review-wait"), [("white", None)])
        self.assertEqual(editor.path, nested / "state.yml")

    # @proves s-5c0056
    # @proves s-5c0057
    # @proves s-5c0044
    # @proves s-tc0116
    # @proves s-v5q8kn
    # @proves s-kg7jra
    # @proves s-tc0159
    # @proves s-v2f9gt
    # {#it-sazv9y}
    def test_cli_writes_nested_configuration_and_separate_app_states(self):
        self.cli("set", "app(editor).state(lint*).colors.bg", "blue, 1000, red")
        self.cli("set", "dir(child/*).state(completed).colors.bg", "cyan")
        self.cli("set", "app(editor).state-file", "logs/editor.yml")
        before = self.config.read_bytes()
        document = self.load_config_rules(before)
        self.assertEqual(self.config_sections(
            document, "dir(*)", "app(editor)", "state(*)", "state-file",
        ), ["logs/editor.yml"])
        self.assertEqual(self.config_sections(
            document, "dir(*)", "app(editor)", "state(lint*)", "colors", "bg",
        ), ["blue, 1000, red"])
        self.assertEqual(self.config_sections(
            document, "dir(child/*)", "app(*)", "state(completed)", "colors", "bg",
        ), ["cyan"])
        self.cli("state", "--app", "editor", "--session", "window1",
                 "linting", "Checking editor files")
        self.cli("state", "--app", "shell", "--session", "42",
                 "working", "Running shell command")
        self.assertEqual(self.config.read_bytes(), before)
        self.assertEqual(self.state(self.directory / "logs/editor.yml"), {"editor": {"window1": "linting"}})
        self.assertEqual(self.state(), {"shell": {"42": "working"}})
        config = Config(self.directory, home=self.home)
        self.assertEqual(selected_state(config), ("editor", "linting"))
        self.cli("state", "--app", "editor", "--session", "window1", "--clear")
        self.assertEqual(selected_state(config), ("shell", "working"))

    # @proves s-f4q3bp
    # @proves s-g7xc21
    # @proves s-d3cev8
    # @proves s-f9m2xa
    # {#it-gp7fy6}
    def test_state_paths_route_exact_sessions_to_the_configured_file(self):
        target = self.directory / "alternate folder"
        target.mkdir()
        self.cli("set", "app(editor).state-file", "editor-state.yml",
                 "in", target.name)
        config = target / ".tuicolors"
        before = config.read_bytes()
        state_file = target / "editor-state.yml"
        path = "state.app(editor).session(Build.*)"

        self.cli("set", path, "true", "Build started", "in", target.name)
        self.cli("set", "state.app(editor).session(Build.42)", "working",
                 "Build started", "in", target.name)
        self.assertEqual(self.state(state_file), {
            "editor": {"Build.*": "true", "Build.42": "working"},
        })

        self.cli("clear", path, "in", target.name)
        self.assertEqual(self.state(state_file), {
            "editor": {"Build.42": "working"},
        })
        self.assertEqual(config.read_bytes(), before)
        self.assertFalse(self.config.exists())
        self.assertFalse(self.states.exists())
        self.assertFalse((target / ".tuicolors-state").exists())

    # @proves s-tc0147
    # @proves s-n4vb9q
    # {#it-wdq9xw}
    def test_reset_empties_only_the_target_config(self):
        self.config.write_text("invalid YAML: [")
        self.cli("state", "--app", "editor", "--session", "window",
                 "working", "Checking editor files", cwd=self.root)
        ancestor = self.root / ".tuicolors"
        ancestor_before = ancestor.read_bytes()
        child = self.directory / "child"
        child.mkdir()
        child_config = child / ".tuicolors"
        child_config.write_text("include: default\n")
        self.cli("reset", "child")
        self.assertEqual(yaml.safe_load(child_config.read_bytes()),
                         {"version": VERSION, "rules": []})
        self.assertEqual(self.config.read_text(), "invalid YAML: [")
        child_config.write_text("include: default\n")
        self.cli("reset", "child", "in", ".", ok=False)
        self.assertEqual(child_config.read_text(), "include: default\n")
        self.assertEqual(self.config.read_text(), "invalid YAML: [")
        self.cli("reset", "in", "child")
        self.assertEqual(yaml.safe_load(child_config.read_bytes()),
                         {"version": VERSION, "rules": []})
        self.cli("reset")
        self.assertEqual(yaml.safe_load(self.config.read_bytes()),
                         {"version": VERSION, "rules": []})
        self.assertEqual(ancestor.read_bytes(), ancestor_before)
        self.assertEqual(self.state(self.root / ".tuicolors-state"), {"editor": {"window": "working"}})
        self.cli("reset", "missing", ok=False)
        self.assertFalse((self.directory / "missing").exists())

    # @proves s-tc0147
    # @proves s-tc0148
    # @proves s-c4k8ve
    # {#it-ybtg9z}
    def test_reset_home_rebuilds_template_and_installed_plugin_defaults(self):
        config = self.home / ".tuicolors"
        template = HOME_TEMPLATE.read_bytes()
        codex_dir = self.home / "codex-config"
        self.env["CODEX_HOME"] = str(codex_dir)
        config.write_text("invalid YAML: [")
        self.cli("reset", "~/")
        self.assertEqual(self.load_config_rules(config.read_bytes()),
                         self.load_config_rules(template))
        self.assertEqual(yaml.safe_load(config.read_bytes())["version"], VERSION)

        self.cli("install", "codex")
        hooks = codex_dir / "hooks.json"
        hooks_before = hooks.read_bytes()
        installed_defaults = config.read_bytes()
        theme = Path(self.env["XDG_CONFIG_HOME"]) / "tuicolors" / "themes" / "app_codex"
        self.assertFalse(theme.exists())
        config.write_text("app(codex):\n  colors: {bg: orange}\n")
        self.cli("reset", "in", "~/")
        self.assertEqual(config.read_bytes(), installed_defaults)
        self.assertFalse(theme.exists())
        config.write_text("invalid YAML: [")
        self.cli("reset", cwd=self.home)
        self.assertEqual(config.read_bytes(), installed_defaults)
        self.assertEqual(hooks.read_bytes(), hooks_before)
        self.assertEqual(self.config_sections(self.load_config_rules(installed_defaults), "include"),
                         ["app(codex)", "theme(default)"])

    # @proves s-tc0098
    # @proves s-tc0129
    # {#it-rhtd1j}
    def test_set_random_theme_in_home_edits_only_home(self):
        self.install_theme("shore", "- state(review): {colors: {bg: teal}}\n")
        self.write_config(self.config, {"name": "project"})
        local_before = self.config.read_bytes()
        result = self.cli("set", "theme", "random", "in", "~/")
        selected = result.stdout.strip()
        self.assertIn(selected, self.cli("theme", "list").stdout.splitlines())
        self.assertEqual(self.config.read_bytes(), local_before)
        home_config = self.load_config_rules((self.home / ".tuicolors").read_text())
        self.assertEqual(self.config_sections(home_config, "dir(*)", "include"),
                         [f"theme({selected})"])

    # @proves s-tc0130
    # @proves s-tc0129
    # @proves s-v9pr6b
    # {#it-9vuz0g}
    def test_config_edits_in_other_directory_use_its_scope(self):
        target = self.directory / "alternate folder"
        target.mkdir()
        child = target / "child"
        child.mkdir()
        (target / ".git").mkdir()
        relative = target.name
        self.cli("set", "dir(.).app(editor).state(working).colors.bg",
                 "dark blue", "in", relative)
        self.cli("set", "app(editor).state(completed).colors.bg", "green",
                 "in", str(target))
        self.cli("set", "color", "bg", "red", "in", relative, caller="codex")
        self.cli("set", "app(editor).state-file", "editor-state.yml", "in", relative)
        self.cli("allow-in-git", "in", relative)
        self.assertFalse(self.config.exists())
        editor = self.theme_config(target).for_app("editor")
        self.assertEqual(editor.color("working"), [("dark blue", None)])
        self.assertEqual(editor.color("completed"), [("green", None)])
        self.assertEqual(editor.path, target / "editor-state.yml")
        self.assertNotEqual(self.theme_config(child).for_app("editor").color("working"), editor.color("working"))
        self.assertEqual(self.theme_config(target).for_app("codex").color("working"), [(".1*red", None)])
        self.assertTrue(self.load_config_rules((target / ".tuicolors").read_text())["allow-in-git"])
        self.cli("color", "blue", "in", "missing", ok=False)
        self.assertFalse((self.directory / "missing").exists())
        self.cli("set", "app(in).state(*).colors.bg", "red")
        self.assertEqual(self.theme_config().for_app("in").color("working"), [("red", None)])

    # @proves s-b7j2fm
    # @proves s-y2x1ft
    # @proves s-v9r5az
    # @proves s-h5d9wv
    # @proves s-y6k3jb
    # @proves s-t8z4mc
    # @proves s-a6x8m3
    # @proves s-h8g4t5
    # {#it-yw6dpn}
    def test_scoped_assignments_use_canonical_paths_and_context_defaults(self):
        self.write_config(self.config, {
            "theme": {"lighter": {"colors": {"bg": "navy", "font": "white"}}},
            "app(codex)": {"state(foo)": {"cursor": {"shape": "bar"}}},
        })
        self.cli("set", "state(foo).colors", "$theme.lighter", caller="codex")
        document = self.load_config_rules(self.config.read_bytes())
        keys = ("dir(*)", "app(codex)", "state(foo)")
        self.assertEqual(self.config_sections(document, *keys, "colors"),
                         ["$theme.lighter"])
        self.assertEqual(self.config_sections(document, *keys, "cursor", "shape"),
                         ["bar"])
        self.assertEqual(self.config_sections(document, "app(codex)"), [])
        self.cli("set", "dir(*).app(codex).state(foo).colors", "$theme.lighter")
        document = self.load_config_rules(self.config.read_bytes())
        self.assertEqual(self.config_sections(document, *keys, "colors"),
                         ["$theme.lighter"])
        applied = self.theme_config().for_app("codex")
        self.assertEqual(applied.color("foo"), [("navy", None)])
        self.assertEqual(applied.color("foo", channel="font"), [("white", None)])

        self.cli("set", "dir(.).colors", "$theme.darker")
        self.cli("set", "app(codex).colors", "$theme.lighter")
        document = self.load_config_rules(self.config.read_bytes())
        self.assertEqual(self.config_sections(
            document, "dir(.)", "app(*)", "state(*)", "colors",
        ), ["$theme.darker"])
        self.assertEqual(self.config_sections(
            document, "dir(*)", "app(codex)", "state(*)", "colors",
        ), ["$theme.lighter"])
        before = self.config.read_bytes()
        for flag in ("--app", "--dir"):
            self.cli("set", flag, "*", "colors", "$theme.lighter", ok=False)
        self.assertEqual(self.config.read_bytes(), before)

        self.cli("state", "--session", "window", "working", "Checking files",
                 "--app", "editor")
        self.assertEqual(self.state(), {"editor": {"window": "working"}})

    # @proves s-f84n2p
    # @proves s-b29ax6
    # @proves s-x4f8w2
    # {#it-h9f8zx}
    def test_clear_removes_local_cursor_colors_and_restores_inheritance(self):
        target = self.directory / "alternate folder"
        target.mkdir()
        self.cli("set", "app(codex).cursor.colors", "{bg: blue, font: white}")
        before = self.config.read_bytes()
        self.cli("set", "app(codex).cursor.colors", "{bg: red, font: black}",
                 "in", target.name)
        self.cli("set", "app(codex).cursor.shape", "bar", "in", target.name)

        def cursor_settings():
            visuals = self.theme_config(target).for_app("codex").visuals("working")
            return {field: value for field, value in visuals.items()
                    if field.startswith("cursor.")}

        self.assertEqual(
            cursor_settings(),
            {"cursor.colors.bg": [("red", None)],
             "cursor.colors.font": [("black", None)], "cursor.shape": "bar"},
        )

        self.cli("clear", "cursor.colors", "in", target.name, caller="codex")
        self.assertEqual(
            cursor_settings(),
            {"cursor.colors.bg": [("blue", None)],
             "cursor.colors.font": [("white", None)], "cursor.shape": "bar"},
        )
        self.assertEqual(self.config.read_bytes(), before)

    # @proves s-kg7jra
    # @proves s-tc0158
    # {#it-13e75b}
    def test_state_default_session_is_parent_pid(self):
        self.env["CODEX_SESSION_ID"] = "something-else"
        self.cli("state", "--app", "editor", "indexing", "Building index")
        self.assertEqual(self.state(), {"editor": {str(os.getpid()): "indexing"}})

    # @proves s-v9c6mx
    # @proves s-f4q3bp
    # @proves s-j7q2cm
    # @proves s-w2v9f3
    # {#it-f3r6dc}
    def test_state_commands_require_a_reason_and_store_the_versioned_record(self):
        address = "state.app(editor).session(compile)"
        self.cli("set", address, "working", ok=False)
        self.cli("state", "--app", "editor", "--session", "compile",
                 "working", "", ok=False)
        self.assertFalse(self.states.exists())
        pid = os.getpid()
        self.cli("set", address, "working", "Compiling the editor",
                 "--pid", str(pid))

        file = yaml.safe_load(self.states.read_bytes())
        self.assertEqual(file["version"], self.cli("--version").stdout.strip())
        record = file["states"]["app(editor)"]["state(compile)"]
        self.assertEqual(record["state"], "working")
        self.assertEqual(record["pid"], pid)
        self.assertEqual(record["reason"], "Compiling the editor")
        self.assertTrue(record["timestamp"])

    # @proves s-5c0063
    # @proves s-5c0064
    # @proves s-5c0065
    # @proves s-c9v4fk
    # {#it-z2x9cm}
    def test_describe_migrates_legacy_config_and_resets_legacy_states(self):
        self.config.write_text(
            "status(completed): {colors: {bg: teal}}\n"
            "status(working): $status(completed)\n"
            "note: Migration keeps ordinary settings\n"
        )
        self.states.write_text("states:\n- editor:\n  - compile: blocked\n")

        result = self.cli("describe", "app(editor).state(working).colors.bg")
        self.assertEqual(yaml.safe_load(result.stdout), "#008080")
        self.assertEqual(yaml.safe_load(self.config.read_bytes()), {
            "version": VERSION,
            "rules": {
                "state(completed)": {"colors": {"bg": "teal"}},
                "state(working)": "$state(completed)",
                "note": "Migration keeps ordinary settings",
            },
        })
        self.assertEqual(yaml.safe_load(self.states.read_bytes()), {
            "version": VERSION, "states": {},
        })

    # @proves s-z9md5v
    # {#it-b2q6sv}
    def test_empty_state_session_uses_the_same_parent_for_set_and_clear(self):
        path = "state.app(editor).session()"
        script = (
            '"$1" -B "$2" set "$3" indexing "Building index" && '
            'cat .tuicolors-state && '
            '"$1" -B "$2" clear "$3" && printf "%s\\n" "$$"'
        )
        result = subprocess.run(
            ["/bin/sh", "-c", script, "sh", sys.executable, CLI, path],
            cwd=self.directory, env=self.env, text=True, capture_output=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        state_snapshot, pid = result.stdout.rstrip("\n").rsplit("\n", 1)
        self.assertEqual(self.session_values(yaml.safe_load(state_snapshot)), {
            "editor": {pid: "indexing"},
        })
        self.assertEqual(self.state(), {})

    # @proves s-tc0030
    # @proves s-tc0032
    # @proves s-tc0035
    # {#it-e6c9hl}
    def test_saving_config_adds_ignore_rules_once_at_the_repository_root(self):
        (self.directory / ".git").mkdir()
        ignore = self.directory / ".gitignore"
        ignore.write_text("# Existing rule\ncache/")
        child = self.directory / "child"
        child.mkdir()
        self.cli("color", "invalid color", cwd=child, ok=False)
        self.assertEqual(ignore.read_text(), "# Existing rule\ncache/")
        self.cli("set", "color", "bg", "blue", cwd=child, caller="codex")
        self.cli("set", "app(codex).state-file", "codex-state.yml", cwd=child)
        self.assertEqual(ignore.read_text(),
                         "# Existing rule\ncache/\n.tuicolors\n.tuicolors.lock\n.tuicolors-state\n.tuicolors-state.lock\n")
        self.assertFalse((child / ".gitignore").exists())

    # @proves s-tc0034
    # @proves s-tc0035
    # @proves s-tc0152
    # {#it-aphzay}
    def test_allow_in_git_exempts_only_the_selected_config(self):
        subprocess.run(["git", "init", "-q"], cwd=self.directory, check=True)
        child = self.directory / "child [shared]"
        child.mkdir()
        self.cli("color", "blue")
        self.cli("color", "green", cwd=child)
        self.cli("allow-in-git", cwd=child)
        self.cli("allow-in-git", cwd=child)

        self.assertFalse(self.ignored_by_git(child / ".tuicolors"))
        self.assertTrue(self.ignored_by_git(child / ".tuicolors.lock"))
        self.assertTrue(self.ignored_by_git(self.config))
        self.assertTrue(self.load_config_rules((child / ".tuicolors").read_text())["allow-in-git"])
        self.assertEqual((self.directory / ".gitignore").read_text().count("# tuicolors allow-in-git"), 1)

        self.cli("allow-in-git", "false", cwd=child)
        self.assertTrue(self.ignored_by_git(child / ".tuicolors"))
        self.assertEqual((self.directory / ".gitignore").read_text(),
                         ".tuicolors\n.tuicolors.lock\n.tuicolors-state\n.tuicolors-state.lock\n")
        self.cli("allow-in-git")
        self.cli("color", "red", cwd=child)
        self.assertFalse(self.ignored_by_git(self.config))
        self.assertTrue(self.ignored_by_git(child / ".tuicolors"))

    # @proves s-tc0033
    # @proves s-tc0034
    # {#it-mid4zc}
    def test_home_git_policy_defaults_each_config_and_keeps_state_ignored(self):
        subprocess.run(["git", "init", "-q"], cwd=self.directory, check=True)
        child = self.directory / "private project"
        child.mkdir()
        self.cli("allow-in-git", "true", "in", "~/")
        self.cli("color", "blue")
        self.cli("allow-in-git", "false", cwd=child)
        self.assertFalse(self.ignored_by_git(self.config))
        self.assertTrue(self.ignored_by_git(child / ".tuicolors"))
        self.assertTrue(self.ignored_by_git(self.directory / ".tuicolors.lock"))
        self.assertTrue(self.ignored_by_git(child / ".tuicolors-state"))
        self.assertTrue(self.ignored_by_git(child / ".tuicolors-state.lock"))
        rules = (self.directory / ".gitignore").read_text().splitlines()
        self.assertNotIn(".tuicolors", rules)

        self.cli("allow-in-git", "true", cwd=child)
        self.assertFalse(self.ignored_by_git(child / ".tuicolors"))
        self.assertTrue(self.ignored_by_git(child / ".tuicolors-state"))

    # @proves s-tc0030
    # @proves s-tc0031
    # {#it-fqskiw}
    def test_state_writes_add_ignore_rules_before_any_config_edit(self):
        subprocess.run(["git", "init", "-q"], cwd=self.directory, check=True)
        self.cli("state", "--app", "editor", "--session", "1",
                 "working", "Checking files")
        ignore = self.directory / ".gitignore"
        self.assertEqual(ignore.read_text(), ".tuicolors-state\n.tuicolors-state.lock\n")
        self.assertTrue(self.ignored_by_git(self.states))
        self.assertTrue(self.ignored_by_git(self.directory / ".tuicolors-state.lock"))
        self.assertFalse(self.ignored_by_git(self.config))

        self.write_config(self.config, {"state-file": "logs [editor]/state.yml", "allow-in-git": True})
        self.cli("state", "--app", "editor", "--session", "1",
                 "working", "Checking files")
        self.assertTrue(self.ignored_by_git(self.directory / "logs [editor]/state.yml"))
        self.assertTrue(self.ignored_by_git(self.directory / "logs [editor]/state.yml.lock"))
        self.assertFalse(self.ignored_by_git(self.directory / "state.yml"))

    # @proves s-tc0171
    # @proves s-tc0172
    # @proves s-tc0173
    # @proves s-tc0186
    # @proves s-tc0187
    # @proves s-tc0141
    # @proves s-g6m4xz
    # {#it-x0n3cd}
    def test_set_color_bg_inherits_each_app_preset_unless_overridden(self):
        self.cli("set", "app(codex).state(working).colors.bg", "red")
        self.cli("set", "dir(.).app(codex).state-file", "codex.yml")
        self.cli("set", "color", "bg", "blue")
        self.cli("set", "color", "bg", "blue", caller="codex")
        config = Config(self.directory, home=self.home)
        presets = {
            "codex": (".1*blue", ".2*blue", ["#000033", "#00001a"]),
            "zsh": (".25*blue", ".5*blue", ["#000080", "#800000"]),
        }
        for app, (working, completed, blocked) in presets.items():
            settings = config.for_app(app)
            self.assertEqual(settings.color("working"), [(working, None)])
            self.assertEqual(settings.color("completed"), [(completed, None)])
            frames = settings.color("blocked")
            self.assertEqual([(resolve(color), dwell) for color, dwell in frames],
                             [(color, 0.5) for color in blocked])
        self.assertEqual(config.for_app("codex").path, self.directory / "codex.yml")
        child = self.directory / "child"
        child.mkdir()
        self.assertEqual(Config(child, home=self.home).for_app("codex").color("working"), [(".1*blue", None)])
        self.cli("set", "dir(.).app(codex).state(working).colors.bg",
                 ".1*green", cwd=child)
        self.assertEqual(Config(child, home=self.home).for_app("codex").color("working"), [(".1*green", None)])
        grandchild = child / "grandchild"
        grandchild.mkdir()
        self.assertEqual(Config(grandchild, home=self.home).for_app("codex").color("working"), [(".1*blue", None)])
        before = self.config.read_bytes()
        self.cli("set", "color", "bg", "blue, red", ok=False, caller="codex")
        self.assertEqual(self.config.read_bytes(), before)

    # @proves s-tc0174
    # @proves s-tc0176
    # @proves s-tc0190
    # @proves s-tc0142
    # @proves s-p7mj3v
    # @proves s-s8v5kp
    # {#it-xgj9ae}
    def test_set_accepts_each_color_form_and_chooses_the_app_preset(self):
        self.use_exact_home_palette()
        self.env.pop("CODEX_SESSION_ID", None)
        self.cli("set", "color", "blue")
        self.env["CODEX_SESSION_ID"] = "active-codex"
        self.cli("set", "color", "bg", "red")
        self.cli("set", "color", "font", "white")
        config = Config(self.directory, home=self.home)
        self.assertEqual(config.for_app("zsh").color("working"), [("1.2 * blue", None)])
        codex_colors = config.for_app("codex")
        self.assertEqual(codex_colors.color("working"), [(".1*red", None)])
        self.assertEqual(codex_colors.color("completed", channel="font"), [("dark white", None)])
        self.assertEqual(codex_colors.color("blocked", channel="font"), [("dark white", 0.5), ("white", 0.5)])

        self.env.pop("CODEX_SESSION_ID")
        self.cli("set", "color", "font", "light gray")
        self.cli("set", "app(zsh).state(working-telnet).colors.font", "yellow")
        self.cli("set", "app(zsh).state(working-telnet).colors.bg", "teal")
        self.cli("set", "app(zsh).state(completed-*).colors.bg", "blue")
        self.cli("set", "app(zsh).state(review.pending).colors.bg", "#012345")
        self.cli("set", "error", "maroon", caller="codex")
        self.cli("set", "color", "bg", "working", "black", caller="codex")
        self.cli("set", "color", "font", "working", "green, 200, white", caller="codex")
        config = Config(self.directory, home=self.home)
        codex_colors = config.for_app("codex")
        self.assertEqual(codex_colors.color("error"), [("maroon", None)])
        self.assertEqual(codex_colors.color("working"), [("black", None)])
        self.assertEqual(codex_colors.color("working", channel="font"), [("green", 0.2), ("white", 0.5)])
        zsh_colors = config.for_app("zsh")
        self.assertEqual(zsh_colors.color("working-telnet", channel="font"), [("yellow", None)])
        self.assertEqual(zsh_colors.color("working-telnet"), [("teal", None)])
        self.assertEqual(zsh_colors.color("completed-telnet"), [("blue", None)])
        self.assertEqual(zsh_colors.color("review.pending"), [("#012345", None)])
        self.assertEqual(zsh_colors.color("working-sleep", channel="font"), [("light gray", None)])
        self.assertEqual(zsh_colors.color("error-ls", channel="font"), [("#ff6b6b", None)])

    # @proves s-b7r2q4
    # @proves s-tc0137
    # @proves s-tc0138
    # @proves s-tc0139
    # @proves s-5c0055
    # {#it-3m44gd}
    def test_set_color_writes_inline_palette_after_includes_and_keeps_status_roles(self):
        self.install_theme("shore", "theme:\n  darker: {colors: {bg: black, font: white}}\n"
                           "  lighter: {colors: {bg: white, font: black}}\n")
        self.write_config(self.home / ".tuicolors", [
            {"include": "default"},
            {"state(working)": "$theme.darker"},
            {"state(completed)": "$theme.lighter"},
        ])
        existing = [{"app(codex)": [{"state-file": "codex.yml"}]}, {"include": "shore"}]
        self.write_config(self.config, {"directory(*)": existing})
        self.env["CODEX_SESSION_ID"] = "active-codex"
        self.cli("set", "color", "#4080c0")
        document = self.load_config_rules(self.config.read_text())
        self.assertEqual(self.config_sections(document, "dir(*)", "app(codex)", "theme"), [{
            "description": "set via `tuicolors set color #4080c0`",
            "darker": {"colors": {"bg": "dark #4080c0", "font": "contrast dark #4080c0"}},
            "lighter": {"colors": {"bg": "light #4080c0", "font": "contrast light #4080c0"}},
        }])
        configured = yaml.safe_load(self.cli("describe", "app(codex).state(working).colors",
                                             "app(codex).state(completed).colors").stdout)
        self.assertEqual(configured, {
            "app(codex).state(working).colors": {"bg": "#33669a", "font": "#ffffff"},
            "app(codex).state(completed).colors": {"bg": "#4d9ae6", "font": "#000000"},
        })
        config = self.theme_config()
        self.assertEqual(config.for_app("zsh").color("working"), [("black", None)])
        self.assertEqual(config.for_app("codex").path, self.directory / "codex.yml")
        before = self.config.read_bytes()
        self.cli("set", "color", "#4080c0")
        self.assertEqual(self.config.read_bytes(), before)
        self.cli("set", "color", "blue, red", ok=False)
        self.assertEqual(self.config.read_bytes(), before)

    # @proves s-f8z3bh
    # @proves s-ht8p5r
    # {#it-kq4f8b}
    def test_set_colors_alias_and_removed_commands(self):
        self.write_config(self.config, {"include": "default"})
        original = self.config.read_bytes()
        for parts in (("blue",), ("bg", "blue"), ("font", "white"),
                      ("bg", "completed", "teal"), ("font", "blocked", "yellow")):
            with self.subTest(parts=parts):
                self.config.write_bytes(original)
                self.cli("set", "color", *parts, caller="codex")
                canonical = self.config.read_bytes()
                self.config.write_bytes(original)
                self.cli("set", "colors", *parts, caller="codex")
                self.assertEqual(self.config.read_bytes(), canonical)
        current = self.config.read_bytes()
        for removed in ("setcolor", "setcolors"):
            with self.subTest(removed=removed):
                self.assertIn(
                    "invalid choice",
                    self.cli(removed, "codex", "blue", ok=False).stderr,
                )
                self.assertEqual(self.config.read_bytes(), current)

        self.cli("set", "colors", "{bg: teal, font: white}", caller="codex")
        applied = self.theme_config().for_app("codex")
        self.assertEqual(applied.color("unlisted"), [("teal", None)])
        self.assertEqual(applied.color("unlisted", channel="font"), [("white", None)])

    # @proves s-tc0054
    # @proves s-q5cc6n
    # @proves s-v9r5az
    # @proves s-y6k3jb
    # @proves s-d7wq4m
    # @proves s-bh4p2m
    # {#it-j6m5wb}
    def test_set_variables_accepts_yaml_and_uses_selected_scopes(self):
        subprocess.run(["git", "init", "-q"], cwd=self.directory, check=True)
        self.cli("set", "metadata", "{enabled: true, count: 3}")
        self.cli("set", "metadata.count", "9")
        self.cli("set", "accent", "navy")
        self.cli("set", "app(editor).accent", "white")
        self.assertTrue(self.ignored_by_git(self.config))
        self.cli("set", "allow-in-git", "true")
        self.assertFalse(self.ignored_by_git(self.config))
        child = self.directory / "child"
        child.mkdir()
        for directory in (self.directory, child):
            for app, accent in (("editor", "white"), ("zsh", "navy")):
                with self.subTest(directory=directory, app=app):
                    summary = self.cli("describe", f"app({app}).metadata",
                                       f"app({app}).accent", cwd=directory)
                    self.assertEqual(yaml.safe_load(summary.stdout), {
                        f"app({app}).metadata": {"enabled": True, "count": 9},
                        f"app({app}).accent": accent,
                    })

    # @proves s-v9pr6b
    # @proves s-f4sy8x
    # @proves s-r6mg2t
    # @proves s-jx3z6n
    # {#it-p5t3ka}
    def test_set_variable_updates_one_theme_channel(self):
        self.install_theme(
            "shore",
            "theme:\n"
            "  lighter: {colors: {bg: white, font: black}}\n"
            "  darker: {colors: {bg: blue, font: white}}\n",
        )
        self.write_config(self.config, {"include": "shore"})
        original = self.config.read_bytes()
        child = self.directory / "child"
        child.mkdir()
        child_config = child / ".tuicolors"
        self.write_config(child_config, {"directory(.)": [
            {"app(editor)": [{"theme": "shore"}]},
        ]})
        path = "theme.lighter.colors.bg"
        self.cli("set", "dir(.).app(editor)." + path, "#123456",
                 "in", "child")
        self.assertEqual(
            self.theme_config(child).for_app("editor").color("working", channel="font"),
            [("black", None)],
        )
        self.cli("set", "dir(.).app(editor).theme.lighter.colors.font",
                 "yellow", "in", "child")
        self.assertEqual(self.config.read_bytes(), original)
        config = self.theme_config(child)
        editor = config.for_app("editor")
        self.assertEqual(editor.color("working"), [("#123456", None)])
        self.assertEqual(editor.color("working", channel="font"), [("yellow", None)])
        self.assertEqual(editor.color("completed"), [("blue", None)])
        self.assertEqual(config.for_app("zsh").color("working"), [("white", None)])
        document = self.load_config_rules(child_config.read_bytes())
        self.assertIn("shore", self.config_sections(document, "dir(.)", "app(editor)", "theme"))
        grandchild = child / "grandchild"
        grandchild.mkdir()
        self.assertEqual(
            self.theme_config(grandchild).for_app("editor").color("working"),
            [("white", None)],
        )
        before = child_config.read_bytes()
        for invalid_path, value in ((path, "#123"), (path, "[red,"),
                                    ("theme..colors.bg", "#010203")):
            self.cli("set", invalid_path, value, cwd=child, ok=False)
            self.assertEqual(child_config.read_bytes(), before)

    # @proves s-a5v8ph
    # @proves s-t7x6kn
    # @proves s-w3v8cz
    # {#it-7mj1wt}
    def test_invalid_inputs_leave_files_intact(self):
        self.cli("color", "red")
        before = self.config.read_bytes()
        for value in ("500", "blue, 0", "(300,0,0)", ".4 * light", "blue,,red", "no-such-color"):
            self.cli("color", value, ok=False)
            self.assertEqual(self.config.read_bytes(), before)
        self.cli("statefile", ".tuicolors", ok=False)
        self.cli("statefile", "/dev/null", ok=False)
        self.assertEqual(self.config.read_bytes(), before)
        self.states.write_text("states: [\n")
        self.cli("state", "--app", "editor", "--session", "42",
                 "working", "Checking files", ok=False)
        self.assertEqual(self.states.read_text(), "states: [\n")

    # @proves s-e2m5bk
    # @proves s-5c0014
    # {#it-0kafxh}
    def test_color_repairs_a_hex_value_parsed_as_a_yaml_comment(self):
        self.config.write_text(
            f"version: {VERSION}\n"
            "rules:\n"
            "  directory-*:\n"
            "  - app-codex:\n"
            "    - state(working):\n"
            "        colors:\n"
            "          bg: #050505\n"
        )
        with self.assertRaisesRegex(ValueError, r"\.tuicolors:6: state\(working\)\.colors\.bg.*Quote hexadecimal"):
            Config(self.directory, home=self.home)
        self.cli("set", "app(codex).state(working).colors.bg", "#050505")
        value, duration = Config(self.directory, home=self.home).for_app("codex").color("working")[0]
        self.assertEqual((resolve(value), duration), ("#050505", None))

    # @proves s-tc0029
    # @proves s-tc0127
    # @proves s-tc0192
    # @proves s-5c0060
    # {#it-5839lo}
    def test_cli_migrates_old_color_prefixes_to_structured_state(self):
        self.write_config(self.config, {"directory-*": [{"app-zsh": [
            {"color-working*": "blue"}, {"colordef-working-telnet": "green"},
            {"bgcolor-completed": "orange"}, {"fontcolor-completed": "$color-bg-completed"},
        ]}]})
        self.assertEqual(Config(self.directory).for_app("zsh").color("working-telnet"), [("green", None)])
        self.cli("set", "app(zsh).state(working-telnet).colors.bg", "red")
        settings = Config(self.directory).for_app("zsh")
        self.assertEqual(settings.color("working-telnet"), [("red", None)])
        self.assertEqual(settings.color("working-ssh"), [("blue", None)])
        self.assertNotRegex(self.config.read_text(), r"- (?:color|colordef|bgcolor|fontcolor)-")
        document = self.load_config_rules(self.config.read_text())
        self.assertIn("red", self.config_sections(
            document, "dir(*)", "app(zsh)", "state(working-telnet)", "colors", "bg",
        ))
        self.assertIn("$state(completed).colors.bg", self.config_sections(
            document, "dir(*)", "app(zsh)", "state(completed)", "colors", "font",
        ))
        self.assertEqual(settings.color("completed", channel="font"), [("orange", None)])

    # @proves s-tc0036
    # @proves s-tc0192
    # @proves s-5c0060
    # {#it-kyyxcg}
    def test_all_legacy_status_colors_migrate_without_losing_either_channel(self):
        colors = {"bg": "navy", "font": "white"}
        states = ("working", "completed", "blocked", "error")
        legacy = {f"{channel}-color-{state}": color for state in states for channel, color in colors.items()}
        legacy[f"font-color-{states[-1]}"] = f"$bg-color-{states[-1]}"
        self.write_config(self.config, {"directory(*)": {"app(editor)": legacy}})
        report = self.cli("describe").stdout
        theme = self.install_theme("legacy", yaml.safe_dump(legacy)).read_text()
        self.cli("set", "app(editor).state(working).colors.bg", "teal")
        for text in (report, theme, self.config.read_text()):
            for key in legacy:
                self.assertNotIn(key, text)
        editor = self.theme_config().for_app("editor")
        for state in states:
            self.assertEqual(editor.color(state), [("teal" if state == "working" else "navy", None)])
            self.assertEqual(editor.color(state, channel="font"), [("navy" if state == "error" else "white", None)])

    # @proves s-tc0117
    # {#it-jyj0q3}
    def test_concurrent_session_writes_do_not_erase_each_other(self):
        def update(index):
            self.cli("state", "--app", f"app-{index % 2}", "--session",
                     str(index), "working", f"Running task {index}")
        with ThreadPoolExecutor(max_workers=5) as pool:
            list(pool.map(update, range(12)))
        self.assertEqual(self.state(), {
            "app-0": {str(index): "working" for index in range(0, 12, 2)},
            "app-1": {str(index): "working" for index in range(1, 12, 2)},
        })

    # @proves s-tc0181
    # @proves s-tc0178
    # @proves s-k2m7fv
    # @proves s-tc0180
    # @proves s-tc0182
    # @proves s-c2j9pn
    # {#it-g8cxqa}
    def test_codex_hooks_keep_explicit_block_and_only_own_session(self):
        prompt = "Read both configurations and compare the selected state. " * 4

        def hook(event, session, **payload):
            return self.cli("hook", "codex", cwd=self.root, event={
                "hook_event_name": event, "session_id": session, "cwd": str(self.directory),
                **payload,
            })
        output = json.loads(hook("SessionStart", "session1").stdout)
        self.assertIn("--app codex --session session1 blocked", output["hookSpecificOutput"]["additionalContext"])
        self.assertFalse(self.states.exists())
        hook("UserPromptSubmit", "session1")
        hook("UserPromptSubmit", "session2", prompt=prompt)
        self.cli("state", "--app", "codex", "--session", "session1",
                 "blocked", "Waiting for the project path")
        hook("Stop", "session1")
        hook("Interrupt", "session2")
        self.assertEqual(self.state(), {"codex": {"session1": "blocked", "session2": "completed"}})
        records = read_states(yaml.safe_load(self.states.read_bytes()))["codex"]
        self.assertEqual(records["session1"]["reason"], "Waiting for the project path")
        self.assertEqual(records["session2"]["reason"], prompt[:120])
        hook("UserPromptSubmit", "session1")
        self.assertEqual(self.state()["codex"]["session1"], "working")
        hook("SessionEnd", "session1")
        self.assertEqual(self.state(), {"codex": {"session2": "completed"}})

    # @proves s-tc0192
    # {#it-g517d0}
    def test_v2_codex_color_overrides_are_read_and_converted_on_edit(self):
        self.config.write_text("color-working: '#18080a'\ncolor-blocked: [dark title, very dark directory]\nworking: []\n")
        before = Config(self.directory, home=self.home).for_app("codex")
        self.assertEqual(before.color("working"), [("#18080a", None)])
        self.assertEqual(before.color("blocked"), [("dark title", 0.5), ("dark dark directory", 0.5)])
        self.cli("set", "app(codex).state(error).colors.bg", "magenta")
        document = self.load_config_rules(self.config.read_text())
        self.assertEqual(self.config_sections(
            document, "dir(*)", "app(codex)", "state(error)", "colors", "bg",
        ), ["magenta"])
        self.assertEqual(Config(self.directory, home=self.home).for_app("codex").color("working"), before.color("working"))

    # @proves s-h3f6wb
    # {#it-26m8zz}
    def test_integrations_install_and_uninstall_independently(self):
        self.directory.joinpath(".zshrc").write_text("# existing\n")
        other = {"type": "command", "command": "other-hook"}
        hooks = self.directory / "hooks.json"
        hooks.write_text(json.dumps({"hooks": {"Stop": [{"hooks": [other]}]}}))
        with patch.dict(os.environ, {"HOME": str(self.home),
                                     "XDG_CONFIG_HOME": self.env["XDG_CONFIG_HOME"]}):
            for _ in range(2):
                codex.configure(CLI, install=True, home=self.directory)
                zsh.configure(CLI, install=True, home=self.directory)
        self.assertEqual(self.directory.joinpath(".zshrc").read_text().count(zsh.MARKER), 1)
        installed = json.loads(hooks.read_text())["hooks"]
        self.assertEqual(set(installed), set(codex.EVENTS))
        self.assertEqual(len(installed["Stop"]), 2)
        codex.configure(CLI, install=False, home=self.directory)
        self.assertEqual(json.loads(hooks.read_text())["hooks"], {"Stop": [{"hooks": [other]}]})
        self.assertIn(zsh.MARKER, self.directory.joinpath(".zshrc").read_text())
        zsh.configure(CLI, install=False, home=self.directory)
        self.assertEqual(self.directory.joinpath(".zshrc").read_text(), "# existing\n")

    def install_theme(self, name, content, *, replace=False):
        source = self.root / f"{name}.yml"
        source.write_text(content)
        self.cli("theme", "install", *(["--replace"] if replace else []), str(source))
        return Path(self.env["XDG_CONFIG_HOME"]) / "tuicolors" / "themes" / name

    def theme_config(self, directory=None):
        with patch.dict(os.environ, {"XDG_CONFIG_HOME": self.env["XDG_CONFIG_HOME"]}):
            return Config(directory or self.directory, home=self.home)

    # @proves s-tc0076
    # @proves s-tc0077
    # @proves s-tc0078
    # @proves s-tc0107
    # {#it-j3z2xe}
    def test_describe_theme_prints_description_and_yaml_settings(self):
        self.install_theme("shore", "theme:\n  description: Soft blue and cream like morning at the shore.\n"
                           "  lighter:\n    colors: {bg: blue, font: white}\n")
        intro, settings = self.cli("describe", "theme", "shore").stdout.split("\n\n", 1)
        self.assertEqual(intro, "Soft blue and cream like morning at the shore.")
        self.assertEqual(yaml.safe_load(settings), {"theme": {
            "name": "shore",
            "lighter": {"colors": {"bg": "blue", "font": "white"}},
        }})

    # @proves s-tc0068
    # @proves s-tc0103
    # @proves s-tc0104
    # {#it-7onppm}
    def test_describe_themes_lists_names_and_descriptions(self):
        self.install_theme("shore", "theme:\n  description: A cool seaside palette.\n"
                           "  lighter: {colors: {bg: blue}}\n")
        self.install_theme("plain", "- state(working): {colors: {bg: silver}}\n")
        self.config.write_text("invalid YAML: [")
        descriptions = yaml.safe_load(self.cli("describe", "themes").stdout)
        self.assertEqual(list(descriptions), sorted(descriptions))
        self.assertTrue({"default", "plain", "shore", "cobalt_denim"} <= descriptions.keys())
        self.assertIn("grayscale", descriptions["default"])
        self.assertEqual(descriptions["plain"], "No description provided.")
        self.assertEqual(descriptions["shore"], "A cool seaside palette.")

    # @proves s-tc0105
    # @proves s-tc0106
    # @proves s-b5x8n2
    # {#it-voqspn}
    def test_describe_theme_names_the_active_include_for_each_app(self):
        self.install_theme("shore", "theme:\n  description: A cool seaside palette.\n"
                           "  lighter: {colors: {bg: blue, font: white}}\n")
        self.env["CODEX_SESSION_ID"] = "current"
        self.write_config(self.config, {"app(codex)": [
            {"include": "shore"},
            {"theme": {"lighter": {"colors": {"bg": "navy"}}}},
        ]})
        palette = yaml.safe_load(self.cli("describe", "theme").stdout)
        self.assertEqual(palette["name"], "shore")
        self.assertEqual(palette["lighter"]["colors"], {"bg": "navy", "font": "white"})
        self.assertEqual(yaml.safe_load(self.cli("describe", "theme.name").stdout),
                         "shore")
        self.assertEqual(yaml.safe_load(self.cli("describe", "app(zsh).theme.name").stdout), "default")

    # @proves s-p3x5jn
    # @proves s-qf64r9
    # @proves s-tc0114
    # {#it-brihwb}
    def test_describe_fields_use_session_context_and_support_selectors(self):
        self.env["CODEX_SESSION_ID"] = "current"
        self.write_config(self.config, {"app(codex)": {
            "state(working)": {"colors": {"bg": "0.8 * blue", "font": "white"}},
            "state(completed)": {"colors": {"bg": "green"}},
            "state(blocked)": {"colors": {"bg": ["red", 800, "blue", 200]}},
        }})
        self.cli("state", "--app", "codex", "--session", "current",
                 "working", "Resolving colors")
        self.cli("state", "--app", "codex", "--session", "other",
                 "blocked", "Waiting for a color choice")
        self.assertEqual(yaml.safe_load(self.cli("describe", "colors.bg", "colors.font").stdout), {
            "colors.bg": "#0000cc", "colors.font": "#ffffff",
        })
        colors = yaml.safe_load(self.cli("describe", "app(codex).state(*).colors.bg").stdout)
        self.assertEqual(colors["working"], "#0000cc")
        self.assertEqual(colors["completed"], "#008000")
        self.assertEqual(colors["blocked"], ["#ff0000", 800, "#0000ff", 200])
        child = self.directory / "child"
        child.mkdir()
        self.write_config(child / ".tuicolors", {"state(working)": {"colors": {"bg": "yellow"}}})
        self.assertEqual(yaml.safe_load(self.cli("describe", "dir(child).app(codex).state(working).colors.bg").stdout),
                         "#ffff00")

    # @proves s-tc0109
    # @proves s-tc0110
    # @proves s-u2v7c9
    # {#it-5fkp7d}
    def test_describe_stack_combines_palettes_and_keeps_status_order(self):
        self.install_theme("first", "theme:\n  description: A cool palette.\n"
                           "  darker:\n    colors: {bg: navy, font: white}\n")
        self.write_config(self.config, [
            {"include": "first"},
            {"dir(.)": {"app(codex)": [
                {"state(working)": "$theme.darker"},
                {"state(*)": {"colors": {"bg": "blue"}}},
                {"state(working)": {"colors": {"font": "yellow"}}},
            ]}},
            {"dir(child)": {"state(error)": {"colors": {"bg": "red"}}}},
        ])
        report = yaml.safe_load(self.cli("describe").stdout)
        self.assertEqual(report["theme"]["name"], "first")
        self.assertEqual(report["theme"]["description"], "A cool palette.")
        self.assertEqual(report["theme"]["darker"]["colors"], {"bg": "navy", "font": "white"})
        self.assertEqual(report["theme"]["lighter"]["colors"]["bg"], "0.64 * gray")
        self.assertEqual(report["app(codex)"], [
            {"state(working)": "$theme.darker"},
            {"state(*)": {"colors": {"bg": "blue"}}},
            {"state(working)": {"colors": {"font": "yellow"}}},
        ])
        self.assertEqual(report["state(error*)"], {"colors": {"bg": "dark red"}})
        self.assertEqual(yaml.safe_load(self.cli("describe", "theme.darker.colors.bg").stdout), "navy")

    # @proves s-tc0020
    # @proves s-tc0054
    # @proves s-tc0055
    # @proves s-tc0056
    # @proves s-tc0016
    # @proves s-tc0017
    # @proves s-tc0018
    # @proves s-tc0019
    # @proves s-5c0002
    # {#it-3kiad3}
    def test_parenthesized_scopes_match_in_both_orders(self):
        self.config.write_text(
            "app(*):\n"
            "  red: '#881111'\n"
            "  state(blocked): {colors: {bg: $red}}\n"
            "dir(foobar):\n"
            "  red: '#551133'\n"
            "  state(blocked): {colors: {font: white}}\n"
            "directory(baz):\n"
            "  - app(bing):\n"
            "      - something: orange\n"
            "      - state(blocked): {colors: {bg: $something}}\n"
            "app(bop):\n"
            "  - dir(funny*):\n"
            "      - another: teal\n"
            "      - state(blocked): {colors: {bg: $another}}\n"
            "      - app(b?p):\n"
            "          state-file: bop-state.yml\n"
        )
        for name in ("foobar", "baz", "funny_one", "elsewhere"):
            (self.directory / name).mkdir()
        foobar = self.theme_config(self.directory / "foobar").for_app("codex")
        self.assertEqual(foobar.color("blocked"), [("#551133", None)])
        self.assertEqual(foobar.color("blocked", channel="font"), [("white", None)])
        baz = self.theme_config(self.directory / "baz")
        self.assertEqual(baz.for_app("bing").color("blocked"), [("orange", None)])
        self.assertEqual(baz.for_app("bop").color("blocked"), [("#881111", None)])
        funny = self.theme_config(self.directory / "funny_one")
        self.assertEqual(funny.for_app("bop").color("blocked"), [("teal", None)])
        self.assertEqual(funny.for_app("bop").path, self.directory / "funny_one" / "bop-state.yml")
        self.assertEqual(funny.for_app("bip").color("blocked"), [("#881111", None)])
        self.assertEqual(self.theme_config(self.directory / "elsewhere").for_app("bop").color("blocked"),
                         [("#881111", None)])

    # @proves s-5c0002
    # @proves s-tc0072
    # @proves s-tc0073
    # {#it-olxfmg}
    def test_cli_edits_mapping_scopes_and_expands_nested_theme_scopes(self):
        self.install_theme("nested", "- dir(.):\n    state(working): {colors: {font: yellow}}\n")
        self.config.write_text(
            "dir(.):\n"
            "  app(codex):\n"
            "    state(working): {colors: {bg: teal}}\n"
            "  state(completed): {colors: {font: white}}\n"
        )
        self.cli("set", "dir(.).app(codex).theme", "nested")
        self.cli("set", "dir(.).app(codex).state(working).colors.bg", "blue")
        document = self.load_config_rules(self.config.read_text())
        self.assertEqual(self.config_sections(document, "dir(.)", "app(codex)", "include"),
                         ["theme(nested)"])
        self.assertEqual(self.config_sections(
            document, "dir(.)", "app(codex)", "state(working)", "colors", "bg",
        ), ["blue"])
        config = self.theme_config()
        self.assertEqual(config.for_app("codex").color("working", channel="font"), [("yellow", None)])
        self.assertIsNone(config.for_app("zsh").color("working", channel="font"))

    # @proves s-y3k8jm
    # {#it-d7dg4w}
    def test_recursive_scope_aliases_report_the_source(self):
        self.config.write_text(
            f"version: {VERSION}\nrules:\n  app(*): &scope\n    dir(*): *scope\n"
        )
        with self.assertRaisesRegex(ValueError, r"\.tuicolors:4: circular YAML scope"):
            self.theme_config()

    # @proves s-tc0014
    # @proves s-tc0069
    # @proves s-tc0071
    # @proves s-tc0073
    # @proves s-tc0074
    # @proves s-tc0075
    # {#it-vjrruj}
    def test_themes_expand_in_order_and_follow_the_insertion_scope(self):
        self.install_theme("sea_foam", "- state(working): {colors: {bg: teal}}\n- state(blocked): {colors: {font: white}}\n")
        self.install_theme("warm", "- state(working): {colors: {bg: orange}}\n- state(blocked): {colors: {font: yellow}}\n")
        for first, second, expected in (("sea_foam", "warm", "yellow"), ("warm", "sea_foam", "white")):
            self.write_config(self.config, {
                "directory(*)": [{"include": first}, {"include": second}],
            })
            config = self.theme_config()
            self.assertEqual(config.for_app("zsh").color("blocked", channel="font"), [(expected, None)])

        self.install_theme("codex_rules", "- app-codex:\n  - theme: sea_foam\n")
        self.write_config(self.config, {"directory-*": [
            {"theme": "sea_foam"},
            {"theme": "warm"},
            {"theme": "codex_rules"},
            {"state(*)": {"colors": {"font": "red"}}},
            {"app-codex": [{"state(blocked)": {"colors": {"font": "yellow"}}}]},
        ]})
        self.cli("set", "app(editor).theme", "sea_foam")
        config = self.theme_config()
        self.assertEqual(config.for_app("codex").color("blocked", channel="font"), [("yellow", None)])
        self.assertEqual(config.for_app("codex").color("working", channel="font"), [("red", None)])
        self.assertEqual(config.for_app("zsh").color("blocked", channel="font"), [("red", None)])
        self.assertEqual(config.for_app("editor").color("blocked", channel="font"), [("white", None)])
        for app, expected in (("codex", "teal"), ("editor", "teal"), ("zsh", "orange")):
            self.assertEqual(config.for_app(app).color("working"), [(expected, None)])

    # @proves s-tc0093
    # @proves s-tc0094
    # {#it-hwlcmf}
    def test_set_theme_removes_old_includes_and_places_replacement_last(self):
        self.install_theme("warm", "- state(working): {colors: {bg: orange}}\n")
        self.install_theme("editor_theme", "- state(blocked): {colors: {bg: navy}}\n")
        editor = {"app(editor)": [{"include": "editor_theme"}]}
        completed = {"state(completed)": {"colors": {"bg": "teal"}}}
        working = {"state(working)": {"colors": {"bg": "blue"}}}
        self.write_config(self.config, [
            {"include": "old_theme"},
            {"directory(*)": [{"include": "another_old_theme"}, completed]},
            {"app(*)": [{"directory(*)": [{"theme": "legacy_old_theme"}]}]},
            editor,
            {"directory(*)": [{"include": "old_theme"}]},
            working,
        ])
        self.cli("set", "theme", "warm")
        document = self.load_config_rules(self.config.read_text())
        self.assertEqual(self.config_sections(document, "dir(*)", "include"), ["theme(warm)"])
        self.assertNotIn("old_theme", self.config.read_text())
        config = self.theme_config()
        self.assertEqual(config.for_app("zsh").color("working"), [("orange", None)])
        self.assertEqual(config.for_app("editor").color("blocked"), [("navy", None)])
        saved = self.config.read_bytes()
        self.cli("set", "theme", "warm")
        self.assertEqual(self.config.read_bytes(), saved)

    # @proves s-tc0097
    # @proves s-tc0021
    # @proves s-tc0022
    # @proves s-c4s7m2
    # @proves s-tc0091
    # {#it-7f1mlj}
    def test_set_theme_directory_scope_and_git_ignore_policy(self):
        self.install_theme("sea_foam", "- state(working): {colors: {bg: teal}}\n")
        (self.directory / ".git").mkdir()
        child = self.directory / "child"
        child.mkdir()
        self.cli("color", "--state", "working", "blue")
        self.cli("set", "dir(.).app(codex).theme", "sea_foam")
        self.assertEqual(self.theme_config().for_app("codex").color("working"), [("teal", None)])
        self.assertEqual(self.theme_config().for_app("zsh").color("working"), [("blue", None)])
        self.assertEqual(self.theme_config(child).for_app("codex").color("working"), [("blue", None)])
        self.cli("set", "theme", "sea_foam")
        self.assertEqual(self.theme_config(child).for_app("codex").color("working"), [("teal", None)])
        self.assertEqual(self.theme_config(child).for_app("zsh").color("working"), [("teal", None)])
        self.assertEqual((self.directory / ".gitignore").read_text(),
                         ".tuicolors\n.tuicolors.lock\n.tuicolors-state\n.tuicolors-state.lock\n")

    # @proves s-tc0095
    # @proves s-tc0098
    # {#it-4kf1dg}
    def test_set_theme_random_saves_the_selected_installed_name(self):
        installed = {"sea_foam": "teal", "warm": "orange"}
        for name, color in installed.items():
            self.install_theme(name, f"- state(working): {{colors: {{bg: {color}}}}}\n")
        name = self.cli("set", "dir(.).app(codex).theme", "random").stdout.strip()
        self.assertIn(name, self.cli("theme", "list").stdout.splitlines())
        self.assertEqual(self.load_config_rules(self.config.read_text()), {
            "dir(.)": [{"app(codex)": [{"include": f"theme({name})"}]}],
        })
        self.assertEqual(self.theme_config().for_app("codex").values["theme.name"].value, name)

    # @proves s-t6r4kc
    # @proves s-h3m7vp
    # @proves s-x7z1wr
    # {#it-31wk0u}
    def test_codex_theme_replaces_local_rules_and_inherits_installed_blocked_default(self):
        home_config = self.home / ".tuicolors"
        initial = self.load_config_rules(home_config.read_text())
        self.write_config(home_config, [*initial, {"app(zsh)": {"colors": {"font": "white"}}}])
        self.env["CODEX_HOME"] = str(self.home / ".codex")
        for _ in range(2):
            self.cli("install", "codex")
        document = self.load_config_rules(home_config.read_text())
        self.assertEqual(self.config_sections(document, "include"), ["app(codex)", "theme(default)"])
        self.assertEqual(self.config_sections(document, "dir(*)", "app(*)"),
                         self.config_sections(initial, "dir(*)", "app(*)"))
        self.assertEqual(self.config_sections(document, "app(zsh)", "colors", "font"), ["white"])
        self.assertEqual(self.config_sections(document, "dir(*)", "app(codex)", "state(blocked)"),
                         [])

        self.write_config(self.config, {"directory(*)": [
            {"app(codex)": [{"state(working)": {"colors": {"bg": "green"}}}, {"state(blocked)": {"colors": {"bg": "orange"}}}]},
            {"app(codex)": [{"theme": "old_theme"}]},
        ]})
        self.cli("theme", "install", str(STOCK_THEMES / "one_half_dark"))
        self.cli("set", "app(codex).theme", "one_half_dark")
        self.assertEqual(self.load_config_rules(self.config.read_text()), {
            "dir(*)": [{"app(codex)": [{"include": "theme(one_half_dark)"}]}],
        })
        codex_config = self.theme_config().for_app("codex")
        self.assertEqual(codex_config.color("blocked"), [("#364b61", 0.5), ("#282c34", 0.5)])
        self.assertEqual(codex_config.color("blocked", channel="font"), [("#dcdfe4", 0.5), ("#dcdfe4", 0.5)])
        report = yaml.safe_load(self.cli("describe", "app(codex).state(blocked).colors").stdout)
        self.assertEqual(report, {
            "bg": ["#364b61", 500, "#282c34", 500],
            "font": ["#dcdfe4", 500, "#dcdfe4", 500],
        })

    # @proves s-q5p4zk
    # @proves s-tc0185
    # @proves s-r9c7ms
    # {#it-no9fgj}
    def test_codex_installer_migrates_generated_blocked_sequence(self):
        home_config = self.home / ".tuicolors"
        self.env["CODEX_HOME"] = str(self.home / ".codex")
        old = {channel: [f"${channel}-color-{state}" for state in ("working", "completed")]
               for channel in ("bg", "font")}
        separate = [{f"{channel}-color-blocked": frames} for channel, frames in old.items()]
        before = {"state(working)": {"colors": {"bg": "green"}}}
        after = [
            {"state(blocked)": ["$state(working)", 250, "$state(completed)", 750]},
            {"state(blocked)": {"colors": {"font": "yellow"}}},
        ]
        for generated in (
            separate,
            separate[::-1],
            [{"state(blocked)": {"colors": old}}],
            [{"state(blocked)": ["$state(working)", "$state(completed)"]}],
            [{"state(blocked)": ["$state(completed)", "$state(working)"]}],
        ):
            with self.subTest(generated=generated):
                self.write_config(home_config, {
                    "app(codex)": [before, *generated, *after],
                })
                self.cli("install", "codex")
                self.assertEqual(self.load_config_rules(home_config.read_text()), {
                    "include": "app(codex)",
                    "app(codex)": [before, *after],
                })
                migrated = home_config.read_bytes()
                self.cli("install", "codex")
                self.assertEqual(home_config.read_bytes(), migrated)

    # @proves s-tc0062
    # @proves s-5c0036
    # @proves s-tc0066
    # @proves s-5c0028
    # {#it-7oam5y}
    def test_status_sequence_uses_both_channels_and_detects_cycles(self):
        rules = {
            "state(waiting)": ["$state(fetching)", 750, "$state(saving)"],
            "state(fetch*)": {"colors": {"bg": "navy"}},
            "state(saving)": {"colors": {"bg": "green", "font": "white"}},
        }
        self.write_config(self.config, rules)
        editor = self.theme_config().for_app("editor")
        self.assertEqual(editor.color("waiting"), [("navy", 0.75), ("green", 0.5)])
        self.assertEqual(editor.color("waiting", channel="font"), [(None, 0.75), ("white", 0.5)])
        self.write_config(self.config, {**rules, "state(fetching)": ["$state(waiting)"]})
        with self.assertRaisesRegex(ValueError, r"circular color reference.*waiting.*fetching.*waiting"):
            self.theme_config().for_app("editor").color("waiting")

    # @proves s-tc0185
    # @proves s-q6w4mt
    # {#it-nhjtul}
    def test_codex_installer_adds_missing_foreground_default_and_keeps_custom_background(self):
        home_config = self.home / ".tuicolors"
        self.env["CODEX_HOME"] = str(self.home / ".codex")
        custom = {"app(codex)": {"state(blocked)": {"colors": {"bg": "teal"}}}}
        self.write_config(home_config, custom)
        self.cli("install", "codex")
        self.assertEqual(self.load_config_rules(home_config.read_text()), {"include": "app(codex)", **custom})
        config = self.theme_config().for_app("codex")
        self.assertEqual(config.color("blocked"), [("teal", None)])
        self.assertIsNone(config.color("blocked", channel="font"))
        self.assertIsNotNone(config.color("working"))
        palette = {"theme": {
            "lighter": {"colors": {"bg": "blue", "font": "cyan"}},
            "darker": {"colors": {"bg": "navy", "font": "yellow"}},
        }}
        self.write_config(home_config, {**palette, "app(codex)": {
            "state(blocked)": {"colors": {"bg": "teal"}},
        }})
        self.cli("install", "codex")
        config = self.theme_config().for_app("codex")
        self.assertEqual(config.color("blocked"), [("teal", None)])
        self.assertEqual(config.color("blocked", channel="font"), [("cyan", 0.5), ("yellow", 0.5)])

        self.write_config(home_config, {**palette, "app(codex)": {
            "state(blocked)": {"colors": {"font": "white"}},
        }})
        self.cli("install", "codex")
        config = self.theme_config().for_app("codex")
        self.assertEqual(config.color("blocked", channel="font"), [("white", None)])
        self.assertEqual(config.color("blocked"), [("blue", 0.5), ("navy", 0.5)])

    # @proves s-tc0059
    # {#it-j4ma8k}
    def test_home_can_choose_roles_from_a_local_theme(self):
        self.install_theme(
            "palette",
            "colorset:\n"
            "  darker: {bg: '#16213e', font: white}\n"
            "  lighter: {bg: '#314879', font: yellow}\n",
        )
        self.cli("set", "app(codex).theme", "palette")
        local_config = self.config.read_bytes()
        original = self.theme_config().for_app("codex")
        self.assertEqual(original.color("working"), [("#314879", None)])
        self.assertEqual(original.color("completed"), [("#16213e", None)])

        self.write_config(self.home / ".tuicolors", {"dir(*)": [
            {"theme": "default"},
            {"state(completed)": {"colors": {"bg": "$lighter.bg"}}},
            {"state(completed)": {"colors": {"font": "$lighter.font"}}},
            {"state(working)": {"colors": {"bg": "$darker.bg"}}},
            {"state(working)": {"colors": {"font": "$darker.font"}}},
        ]})
        preferred = self.theme_config().for_app("codex")
        self.assertEqual(preferred.color("working"), [("#16213e", None)])
        self.assertEqual(preferred.color("working", channel="font"), [("white", None)])
        self.assertEqual(preferred.color("completed"), [("#314879", None)])
        self.assertEqual(preferred.color("completed", channel="font"), [("yellow", None)])
        self.assertEqual(self.config.read_bytes(), local_config)

    # @proves s-tc0077
    # @proves s-tc0078
    # @proves s-5c0039
    # @proves s-5c0040
    # @proves s-tc0082
    # {#it-gbmom5}
    def test_status_selects_theme_variant_with_optional_scopes(self):
        palette = self.directory / "palette.yml"
        palette.write_text(
            "theme:\n"
            "  darker:\n"
            "    colors: {bg: navy, font: white}\n"
            "    label: nighttime\n"
            "  lighter:\n"
            "    colors: {bg: blue, font: yellow}\n"
        )
        child = self.directory / "child"
        child.mkdir()
        self.config.write_text(
            "- include: ./palette.yml\n"
            "- app(*):\n"
            "  - state(working*): $theme.darker\n"
            "  - state(completed*): $theme.lighter\n"
            "- directory(child):\n"
            "    app(codex):\n"
            "      state(completed*):\n"
            "        colors: {font: pink}\n"
        )
        config = self.theme_config()
        self.assertIn(palette, config.themes.stamps)
        app = config.for_app("editor")
        self.assertEqual(app.color("working-build"), [("navy", None)])
        self.assertEqual(app.color("working-build", channel="font"), [("white", None)])
        self.assertEqual(app.color("completed"), [("blue", None)])
        self.assertEqual(app.color("completed", channel="font"), [("yellow", None)])
        codex_config = self.theme_config(child).for_app("codex")
        self.assertEqual(codex_config.color("completed"), [("blue", None)])
        self.assertEqual(codex_config.color("completed", channel="font"), [("pink", None)])

        original = self.config.read_bytes()
        result = self.cli("statefile", "palette.yml", ok=False)
        self.assertIn("state-file refers to a tuicolors config", result.stderr)
        self.assertEqual(self.config.read_bytes(), original)

        self.cli("set", "app(codex).theme", "default")
        document = self.load_config_rules(self.config.read_text())
        self.assertEqual(self.config_sections(document, "dir(*)", "app(codex)", "include"),
                         ["theme(default)"])
        self.assertEqual(self.theme_config().for_app("editor").color("completed"),
                         [("blue", None)])

    # @proves s-tc0070
    # {#it-2msgwc}
    def test_relative_include_paths_distinguish_files_with_the_same_name(self):
        nested = self.directory / "nested"
        nested.mkdir()
        self.config.write_text("include: ./palette.yml\n")
        (self.directory / "palette.yml").write_text("include: nested/palette.yml\n")
        palette = nested / "palette.yml"
        palette.write_text("colors: {bg: teal}\n")
        self.assertEqual(self.theme_config().for_app("editor").color("working"), [("teal", None)])
        palette.write_text("include: ../palette.yml\n")
        with self.assertRaisesRegex(ValueError, r"\./palette.yml -> nested/palette.yml -> ../palette.yml"):
            self.theme_config()

    # @proves s-tc0026
    # @proves s-tc0036
    # {#it-3tpqeb}
    def test_colorset_fields_override_independently(self):
        self.install_theme("palette", "- colorset:\n    darker: {bg: blue, font: white}\n")
        self.write_config(self.config, {"app(codex)": [
            {"theme": "palette"},
            {"colorset": {"darker": {"font": "yellow"}}},
            {"state(working)": {"colors": {"bg": "$darker.bg"}}},
            {"state(working)": {"colors": {"font": "$darker.font"}}},
        ]})
        codex_config = self.theme_config().for_app("codex")
        self.assertEqual(codex_config.color("working"), [("blue", None)])
        self.assertEqual(codex_config.color("working", channel="font"), [("yellow", None)])

        self.install_theme("invalid", "- colorset:\n    darker: {border: red}\n")
        original = self.config.read_bytes()
        result = self.cli("set", "app(codex).theme", "invalid", ok=False)
        self.assertIn("expected bg or font in colorset, got darker.border", result.stderr)
        self.assertEqual(self.config.read_bytes(), original)

    # @proves s-tc0095
    # @proves s-tc0092
    # {#it-sqamyy}
    def test_set_app_theme_replaces_app_first_rules_and_keeps_other_scopes(self):
        self.install_theme("palette", "- state(working): {colors: {bg: blue}}\n")
        self.write_config(self.config, {
            "app(codex)": {
                "state(working)": {"colors": {"bg": "red"}},
                "directory(*)": {"colors": {"font": "yellow"}},
                "directory(special)": {"state(working)": {"colors": {"bg": "teal"}}},
            },
            "directory(*)": [
                {"app(codex)": {"state(working)": {"colors": {"bg": "green"}}}},
                {"app(zsh)": {"colors": {"font": "white"}}},
            ],
        })
        self.cli("set", "app(codex).theme", "palette")
        document = self.load_config_rules(self.config.read_text())
        self.assertEqual(self.config_sections(document, "dir(*)", "app(codex)", "include"),
                         ["theme(palette)"])
        self.assertEqual(self.theme_config().for_app("zsh").color("working", channel="font"),
                         [("white", None)])
        self.assertEqual(self.theme_config().for_app("codex").color("working"), [("blue", None)])
        self.assertEqual(self.config_sections(
            document, "app(codex)", "dir(special)", "state(working)", "colors", "bg",
        ), ["teal"])

    # @proves s-5c0026
    # @proves s-tc0059
    # {#it-277ff2}
    def test_color_references_use_app_overrides_from_later_config_layers(self):
        home_config = self.home / ".tuicolors"
        initial = self.load_config_rules(home_config.read_text())
        self.write_config(home_config, [*initial, {"directory-*": [
            {"app-codex": [{"state(blocked)": {"colors": {"bg": ["$state(working).colors.bg", "$state(completed).colors.bg"]}}}]},
        ]}])
        self.cli("set", "app(codex).state(working).colors.bg", "blue", cwd=self.root)
        self.install_theme("sea_foam", "- state(working*): {colors: {bg: teal}}\n- state(completed): {colors: {bg: green}}\n")
        self.cli("set", "app(codex).theme", "sea_foam")
        child = self.directory / "child"
        child.mkdir()
        self.cli("set", "app(codex).state(completed).colors.bg", "white", cwd=child)

        self.assertEqual(self.theme_config(self.root).for_app("codex").color("blocked"),
                         [("blue", 0.5), ("black", 0.5)])
        self.assertEqual(self.theme_config().for_app("codex").color("blocked"), [("teal", 0.5), ("green", 0.5)])
        self.assertEqual(self.theme_config(child).for_app("codex").color("blocked"),
                         [("teal", 0.5), ("white", 0.5)])
        self.assertIsNone(self.theme_config(child).for_app("editor").color("blocked"))

    # @proves s-5c0026
    # @proves s-tc0060
    # @proves s-5c0027
    # @proves s-j9f4m6
    # {#it-0y6023}
    def test_color_references_expand_sequences_and_keep_explicit_timing(self):
        self.cli("set", "app(codex).state(working).colors.font", "yellow, 1000, white, 250")
        self.cli("set", "app(codex).state(completed).colors.bg", "$state(working).colors.font")
        self.cli("set", "app(codex).state(blocked).colors.bg",
                 "dark $state(completed).colors.bg, 700, blue")
        app = self.theme_config().for_app("codex")
        self.assertEqual(app.color("completed"), [("yellow", 1.0), ("white", 0.25)])
        blocked = self.cli("describe", "app(codex).state(blocked).colors.bg")
        self.assertEqual(yaml.safe_load(blocked.stdout), [
            ["#cccc00", 1000, "#cccccc", 250], 700, "#0000ff", 500,
        ])

    # @proves s-5c0030
    # @proves s-tc0062
    # {#it-7yc2k5}
    def test_color_references_report_cycles_and_undefined_colors(self):
        self.config.write_text(
            f"version: {VERSION}\n"
            "rules:\n"
            "  directory-*:\n"
            "  - app-codex:\n"
            "    - state(working): {colors: {bg: $state(working).colors.font}}\n"
            "    - state(working): {colors: {font: $state(working).colors.bg}}\n"
            "    - state(completed): {colors: {bg: $state(undetermined).colors.bg}}\n"
        )
        app = self.theme_config().for_app("codex")
        with self.assertRaisesRegex(ValueError, r"\.tuicolors:5: circular.*\$state\(working\)\.colors\.bg -> \$state\(working\)\.colors\.font -> \$state\(working\)\.colors\.bg"):
            app.color("working")
        with self.assertRaisesRegex(ValueError, r"\.tuicolors:7: .*undefined color reference \$state\(undetermined\)\.colors\.bg"):
            app.color("completed")

    # @proves s-tc0054
    # @proves s-5c0011
    # @proves s-tc0055
    # @proves s-tc0056
    # {#it-je53s3}
    def test_named_values_inherit_and_override_by_directory_and_app(self):
        bar = self.directory / "bar"
        bar.mkdir()
        self.write_config(self.config, {
            "directory-*": [{"app-*": [
                {"red": "#ff0000"},
                {"metadata": {"count": 12, "enabled": True, "label": None}},
                {"colors": {"font": "$red"}},
            ]}],
            "directory-bar": [
                {"app-*": [{"red": "#884444"}]},
                {"app-codex": [{"colors": {"bg": "dark $red"}}]},
            ],
        })
        codex = self.theme_config(bar).for_app("codex")
        for state in ("working", "completed", "blocked", "custom"):
            self.assertEqual(resolve(codex.color(state)[0][0]), "#6d3636")
            self.assertEqual(codex.color(state, channel="font"), [("#884444", None)])
        self.assertEqual(self.theme_config().for_app("codex").color("working", channel="font"),
                         [("#ff0000", None)])
        zsh = self.theme_config(bar).for_app("zsh")
        self.assertEqual(zsh.color("working-ls"), [("0.64 * gray", None)])
        self.assertEqual(zsh.color("working-ls", channel="font"), [("#884444", None)])

    # @proves s-tc0058
    # @proves s-tc0062
    # {#it-82lm7z}
    def test_named_values_resolve_through_themes_and_report_invalid_values(self):
        self.install_theme("palette", "- accent: blue\n- colors: {bg: $accent}\n")
        self.cli("set", "theme", "palette")
        self.write_config(self.config, {"directory-*": [
            {"theme": "palette"},
            {"app-codex": [{"alias": ["yellow", 100, "white"]}, {"accent": "$alias"}]},
            {"app-zsh": [{"accent": {"not_a_color": "green"}}]},
            {"app-editor": [{"accent": "$second"}, {"second": "$accent"}]},
        ]})
        config = self.theme_config()
        self.assertEqual(config.for_app("codex").color("working"), [("yellow", 0.1), ("white", 0.5)])
        self.assertEqual(config.for_app("terminal").color("working"), [("blue", None)])
        with self.assertRaisesRegex(ValueError, r"accent: expected a color or a sequence"):
            config.for_app("zsh").color("working")
        with self.assertRaisesRegex(ValueError, r"\$accent -> \$second -> \$accent"):
            config.for_app("editor").color("working")

    # @proves s-tc0096
    # @proves s-tc0099
    # {#it-hwevrv}
    def test_theme_validation_preserves_configuration_and_reports_sources(self):
        self.cli("color", "blue")
        before = self.config.read_bytes()
        self.install_theme("apps", "- app-codex:\n  - state(working): {colors: {bg: teal}}\n")
        self.install_theme("wrapper", "- theme: apps\n")
        result = self.cli("set", "app(zsh).theme", "wrapper", ok=False)
        self.assertIn("apps:1: app scopes cannot directly contain other app scopes", result.stderr)
        self.assertIn("theme(wrapper) -> apps", result.stderr)
        self.assertEqual(self.config.read_bytes(), before)

        path = self.install_theme("bad_color", "- state(working): {colors: {font: no-such-color}}\n")
        result = self.cli("set", "dir(child).theme", "bad_color", ok=False)
        self.assertIn(f"{path}:1: state(working).colors.font:", result.stderr)
        self.assertEqual(self.config.read_bytes(), before)

        path.write_text("- theme:apps\n")
        result = self.cli("set", "theme", "bad_color", ok=False)
        self.assertIn(f"{path}:1: Write theme: apps", result.stderr)
        self.assertEqual(self.config.read_bytes(), before)
        self.config.write_text(f"version: {VERSION}\nrules:\n  directory-*:\n  - theme:apps\n")
        with self.assertRaisesRegex(ValueError, r"\.tuicolors:4: Write theme: apps"):
            self.theme_config()

    # @proves s-tc0100
    # {#it-rxzkj7}
    def test_theme_includes_report_missing_files_and_cycles_across_scopes(self):
        self.install_theme("outer", "- app-codex:\n  - theme: inner\n")
        self.install_theme("inner", "- theme: missing\n")
        result = self.cli("set", "theme", "outer", ok=False)
        self.assertIn("theme 'missing' is not installed", result.stderr)
        self.assertIn("theme(outer) -> inner -> missing", result.stderr)
        self.assertFalse(self.config.exists())

        self.install_theme("inner", "- theme: outer\n", replace=True)
        result = self.cli("set", "theme", "outer", ok=False)
        self.assertIn("circular theme include", result.stderr)
        self.assertIn("theme(outer) -> inner -> outer", result.stderr)
        self.assertFalse(self.config.exists())

    # @proves s-tc0087
    # @proves s-tc0088
    # @proves s-tc0089
    # {#it-xwybgk}
    def test_theme_uninstall_keeps_references_other_themes_and_app_integrations(self):
        self.env["CODEX_HOME"] = str(self.directory)
        self.cli("install", "codex")
        zsh.configure(CLI, install=True, home=self.directory)
        hooks = [self.directory / "hooks.json", self.directory / ".zshrc"]
        original_hooks = [path.read_bytes() for path in hooks]
        first = self.install_theme("first", "- state(working): {colors: {bg: teal}}\n")
        second = self.install_theme("second", "- state(working): {colors: {bg: orange}}\n")
        source = self.root / "first.yml"
        source.write_text("- state(working): {colors: {bg: blue}}\n")
        result = self.cli("theme", "install", str(source), ok=False)
        self.assertIn("--replace", result.stderr)
        source.write_text("- theme:second\n")
        result = self.cli("theme", "install", "--replace", str(source), ok=False)
        self.assertIn(f"{source}:1: Write theme: second", result.stderr)
        self.assertIn("teal", first.read_text())
        catalog = set(self.cli("theme", "list").stdout.splitlines())
        self.assertTrue({"default", "first", "second"} <= catalog)
        self.cli("set", "theme", "first")
        before = self.config.read_bytes()

        self.cli("theme", "uninstall", "first")
        self.assertFalse(first.exists())
        self.assertTrue(second.exists())
        self.assertEqual(set(self.cli("theme", "list").stdout.splitlines()), catalog - {"first"})
        self.assertEqual(self.config.read_bytes(), before)
        self.assertEqual([path.read_bytes() for path in hooks], original_hooks)

    @staticmethod
    def background(color):
        return f"\x1b]11;{color}\x1b\\".encode()

    def start_terminal(self, command, *arguments):
        pid, fd = pty.fork()
        if pid == 0:
            os.chdir(self.directory)
            os.execve(command, [command, *arguments], self.env)

        def close():
            os.close(fd)
            if os.waitpid(pid, os.WNOHANG)[0] == 0:
                os.kill(pid, signal.SIGTERM)
                os.waitpid(pid, 0)

        self.addCleanup(close)
        return pid, fd

    def terminal_output(self, fd, marker, timeout=5):
        data = bytearray()
        deadline = time.monotonic() + timeout
        while marker not in data:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not select.select([fd], [], [], remaining)[0]:
                self.fail(f"terminal did not produce {marker!r}. Received {data!r}")
            chunk = os.read(fd, 4096)
            if not chunk:
                self.fail(f"terminal closed while waiting for {marker!r}. Received {data!r}")
            data.extend(chunk)
        return bytes(data)

    # @proves s-tc0133
    # @proves s-tc0135
    # {#it-4all30}
    @unittest.skipUnless(sys.platform == "darwin", "Ghostty monitor requires macOS")
    def test_restart_uses_the_new_executable_on_every_running_terminal(self):
        self.cli("color", "--state", "completed", "blue")
        command = '"$1" -B "$2"; exec /bin/sleep 30'
        terminals = [self.start_terminal("/bin/sh", "-c", command, "sh", sys.executable, str(CLI))[1]
                     for _ in range(2)]
        blue = self.background("#0000ff")
        for fd in terminals:
            self.terminal_output(fd, blue)

        release = self.root / "new release"
        updated = release / "bin" / "tuicolors"
        ignore = shutil.ignore_patterns("__pycache__", "*.pyc", ".git", "test", "specs")
        shutil.copytree(ROOT / "bin", release / "bin", ignore=ignore)
        shutil.copytree(ROOT / "modules", release / "modules", ignore=ignore)
        implementation = release / CLI_SOURCE.relative_to(ROOT) / "tuicolors_cli.py"
        entry = "            return run_monitor(args.fd, args.lock, args.directory, args.context, terminal)"
        source = implementation.read_text()
        self.assertIn(entry, source)
        implementation.write_text(
            source.replace(entry, "            os.write(args.fd, b'LATEST')\n" + entry)
        )
        env = self.env | {
            "PYTHONPATH": os.pathsep.join((str(self.root), str(updated.parent))),
        }
        result = subprocess.run([sys.executable, "-B", updated, "restart"], cwd=self.directory,
                                env=env, text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count("Restarted tuicolors monitor"), 2)
        for fd in terminals:
            self.assertIn(b"LATEST", self.terminal_output(fd, blue))

    # @proves s-tc0012
    # {#it-0pr82a}
    @unittest.skipUnless(sys.platform == "darwin", "Ghostty monitor requires macOS")
    def test_monitor_leaves_terminal_colors_alone_until_a_config_exists(self):
        (self.home / ".tuicolors").unlink()
        (self.root / ".tuicolors").unlink()
        command = '"$1" -B "$2"; printf READY; exec /bin/sleep 30'
        _, fd = self.start_terminal("/bin/sh", "-c", command, "sh", sys.executable, str(CLI))
        initial = self.terminal_output(fd, b"READY")
        if select.select([fd], [], [], 0.3)[0]:
            initial += os.read(fd, 4096)
        self.assertNotIn(b"\x1b]", initial)

        self.cli("color", "--state", "completed", "blue")
        self.terminal_output(fd, self.background("#0000ff"))
        self.config.unlink()
        self.terminal_output(fd, b"\x1b]111\x1b\\")

    # @proves s-tc0001
    # @proves s-tc0132
    # {#it-6gcynl}
    @unittest.skipUnless(sys.platform == "darwin", "Ghostty monitor requires macOS")
    def test_no_args_starts_own_monitor_and_long_frame_is_reasserted(self):
        self.cli("color", "--state", "completed", "red, 1700, blue, 1000")
        command = '"$1" -B "$2"; "$1" -B "$2" run; exec /bin/sleep 30'
        _, fd = self.start_terminal("/bin/sh", "-c", command, "sh", sys.executable, str(CLI))
        first = self.terminal_output(fd, b"already running")
        red, blue = self.background("#ff0000"), self.background("#0000ff")
        if red not in first:
            self.terminal_output(fd, red)
        repainted = self.terminal_output(fd, red, timeout=1.2)
        self.assertNotIn(blue, repainted)
        self.terminal_output(fd, blue)

    # @proves s-tc0002
    # @proves s-tc0005
    # @proves s-tc0007
    # {#it-nkdmzz}
    @unittest.skipUnless(sys.platform == "darwin", "Ghostty monitor requires macOS")
    def test_monitor_requests_repaint_only_for_foreground_changes_without_app_output(self):
        with (self.root / "sitecustomize.py").open("a") as fixture:
            fixture.write(
                "import os\n"
                "def trace_repaint(fd, lock):\n"
                "    os.write(fd, b'REPAINT')\n"
                "macos_ghostty.start_repaint = trace_repaint\n"
            )

        def colors(bg, font):
            self.write_config(self.config, {"state(working)": {"colors": {"bg": bg, "font": font}}})

        self.write_config(self.config, {
            "state(completed)": {"colors": {"bg": "red", "font": "white"}},
            "state(working)": {"colors": {"bg": "teal", "font": "white"}},
        })
        command = 'stty -echo; "$1" -B "$2" >/dev/null; read -r line; printf APP_OUTPUT; exec /bin/sleep 30'
        _, fd = self.start_terminal("/bin/sh", "-c", command, "sh", sys.executable, str(CLI))
        initial = self.terminal_output(fd, b"REPAINT")
        self.assertIn(self.background("#ff0000"), initial)
        self.assertIn(b"\x1b]10;#ffffff\x1b\\", initial)
        repeated = self.terminal_output(fd, self.background("#ff0000"), timeout=1.5)
        self.assertNotIn(b"REPAINT", repeated)

        self.cli("state", "--app", "codex", "--session", "palette",
                 "working", "Updating palette")
        teal = self.background("#008080")
        background_only = self.terminal_output(fd, teal)
        repeated = self.terminal_output(fd, teal, timeout=1.5)
        self.assertNotIn(b"REPAINT", background_only + repeated)

        colors("blue", "yellow")
        updated = self.terminal_output(fd, b"REPAINT")
        self.assertIn(self.background("#0000ff"), updated)
        self.assertIn(b"\x1b]10;#ffff00\x1b\\", updated)

        colors("blue", "cyan")
        self.assertIn(b"\x1b]10;#00ffff\x1b\\", self.terminal_output(fd, b"REPAINT"))

        colors("green", "white")
        green = self.background("#008000")
        self.terminal_output(fd, green)
        os.write(fd, b"go\n")
        app_output = self.terminal_output(fd, b"APP_OUTPUT")
        repeated = self.terminal_output(fd, green, timeout=1.5)
        self.assertNotIn(b"REPAINT", app_output + repeated)

    # @proves s-tc0009
    # @proves s-tc0053
    # {#it-2pdmfh}
    @unittest.skipUnless(sys.platform == "darwin", "Ghostty monitor requires macOS")
    def test_monitor_animates_both_colors_independently_and_restores_font(self):
        self.cli("set", "app(*).state(completed).colors.bg", "red, 2300, blue")
        self.cli("set", "app(*).state(completed).colors.font", "yellow, 200, cyan")
        command = '"$1" -B "$2"; exec /bin/sleep 30'
        _, fd = self.start_terminal("/bin/sh", "-c", command, "sh", sys.executable, str(CLI))
        output = self.terminal_output(fd, b"\x1b]10;#00ffff\x1b\\")
        self.assertIn(self.background("#ff0000"), output)
        self.assertIn(b"\x1b]10;#ffff00\x1b\\", output)
        self.assertNotIn(self.background("#0000ff"), output)

        self.cli("set", "app(*).state(completed).colors.font", "white")
        self.terminal_output(fd, b"\x1b]10;#ffffff\x1b\\")
        self.write_config(self.config, {"directory-*": [{"app-*": [
            {"state(completed)": {"colors": {"bg": "red, 2300, blue"}}},
        ]}]})
        output = self.terminal_output(fd, b"\x1b]110\x1b\\")
        self.assertNotIn(b"\x1b]111\x1b\\", output)
        self.terminal_output(fd, self.background("#0000ff"))

    # @proves s-t7w3vx
    # @proves s-t4a5jz
    # @proves s-tm2m8j
    # {#it-x7r3hf}
    @unittest.skipUnless(sys.platform == "darwin", "Ghostty monitor requires macOS")
    def test_status_cursor_animates_and_restores_via_the_terminal_adapter(self):
        self.write_config(self.home / ".tuicolors", {"state(completed)": {
            "cursor": {"colors": {"bg": "#008000"}},
        }})
        self.write_config(self.config, {"state(completed)": {
            "cursor": {"shape": "blinking underline", "colors": {
                "bg": ["red", 150, "blue"], "font": "white",
            }},
            "selection": {"colors": {"bg": "red", "font": "white"}},
        }})
        command = '"$1" -B "$2"; exec /bin/sleep 30'
        _, fd = self.start_terminal("/bin/sh", "-c", command, "sh", sys.executable, str(CLI))
        frames = self.terminal_output(fd, b"\x1b]12;#0000ff\x1b\\")
        self.assertIn(b"\x1b[3 q", frames)
        self.assertIn(b"\x1b]12;#ff0000\x1b\\", frames)

        self.write_config(self.config, {})
        inherited = self.terminal_output(fd, b"\x1b]12;#008000\x1b\\")
        self.assertIn(b"\x1b[0 q", inherited)

        self.write_config(self.config, {"state(completed)": {"cursor": {"colors": None}}})
        self.terminal_output(fd, b"\x1b]112\x1b\\")

    # @proves s-tc0101
    # @proves s-tc0102
    # {#it-s0tlcq}
    @unittest.skipUnless(sys.platform == "darwin", "Ghostty monitor requires macOS")
    def test_monitor_reloads_nested_themes_and_keeps_colors_on_invalid_updates(self):
        self.install_theme("outer", "- theme: inner\n")
        inner = self.install_theme("inner", "- state(completed): {colors: {bg: teal}}\n- state(completed): {colors: {font: white}}\n")
        self.cli("set", "theme", "outer")
        command = '"$1" -B "$2"; exec /bin/sleep 30'
        _, fd = self.start_terminal("/bin/sh", "-c", command, "sh", sys.executable, str(CLI))
        initial = self.terminal_output(fd, b"\x1b]10;#ffffff\x1b\\")
        self.assertIn(self.background("#008080"), initial)
        self.install_theme("inner", "- state(completed): {colors: {bg: blue}}\n- state(completed): {colors: {font: yellow}}\n", replace=True)
        yellow = b"\x1b]10;#ffff00\x1b\\"
        blue = self.background("#0000ff")
        self.assertIn(blue, self.terminal_output(fd, yellow))

        log = Path(self.env["XDG_RUNTIME_DIR"]) / "tuicolors" / "errors.log"
        inner.write_text("- state(completed): {colors: {bg: orange}}\n- theme: missing\n")
        self.assertIn(blue, self.terminal_output(fd, yellow))
        self.assertIn("theme(outer) -> inner -> missing", log.read_text())
        inner.write_text("- theme: outer\n")
        self.assertIn(blue, self.terminal_output(fd, yellow))
        self.assertIn("theme(outer) -> inner -> outer", log.read_text())
        self.assertIn("circular theme include", log.read_text())

        inner.write_text("- state(completed): {colors: {bg: red}}\n- state(completed): {colors: {font: cyan}}\n")
        self.assertIn(self.background("#ff0000"), self.terminal_output(fd, b"\x1b]10;#00ffff\x1b\\"))

    # @proves s-tc0002
    # {#it-ufmiuh}
    @unittest.skipUnless(sys.platform == "darwin", "Ghostty monitor requires macOS")
    def test_monitor_refreshes_referenced_colors_while_codex_stays_blocked(self):
        self.env["CODEX_HOME"] = str(self.home / ".codex")
        self.cli("install", "codex")
        self.install_theme("palette", "theme:\n  lighter: {colors: {bg: blue}}\n  darker: {colors: {bg: green}}\n")
        self.cli("set", "app(codex).theme", "palette")
        self.cli("state", "--app", "codex", "--session", "paused",
                 "blocked", "Waiting before switching colors")
        command = '"$1" -B "$2"; exec /bin/sleep 30'
        _, fd = self.start_terminal("/bin/sh", "-c", command, "sh", sys.executable, str(CLI))
        self.assertNotIn(
            self.background("#008000"), self.terminal_output(fd, self.background("#0000ff")),
        )
        self.terminal_output(fd, self.background("#008000"))

        self.install_theme("palette", "theme:\n  lighter: {colors: {bg: red, font: white}}\n"
                           "  darker: {colors: {bg: teal, font: yellow}}\n", replace=True)
        self.assertIn(self.background("#ff0000"), self.terminal_output(fd, b"\x1b]10;#ffffff\x1b\\"))
        self.assertIn(self.background("#008080"), self.terminal_output(fd, b"\x1b]10;#ffff00\x1b\\"))
        self.assertEqual(self.state()["codex"]["paused"], "blocked")

    # @proves s-m8d7pk
    # @proves s-k7n3vw
    # @proves s-p6x9hj
    # {#it-p8v4kn}
    @unittest.skipUnless(sys.platform == "darwin", "Ghostty monitor requires macOS")
    def test_zsh_launch_uses_app_settings_before_its_first_state_report(self):
        self.write_config(self.config, {
            "app(zsh)": {"colors": {"bg": "white"}},
            "app(sleep)": {
                "state(launched)": {"colors": {"bg": "magenta"}},
                "state(working)": {"colors": {"bg": "blue"}},
            },
        })
        _, fd = self.start_terminal("/bin/zsh", "-f", "-i")
        source = shlex.join(("source", str(CLI.parent / "tuicolors_apps/zsh.zsh"), str(CLI)))
        os.write(fd, (source + "\n").encode())
        self.terminal_output(fd, self.background("#ffffff"))

        os.write(fd, b"/bin/sleep 15 & printf 'OWNER=%d END\\n' $!; wait $!\n")
        output = self.terminal_output(fd, self.background("#ff00ff"))
        if not re.search(rb"OWNER=\d+ END", output):
            output += self.terminal_output(fd, b" END\r\n")
        owner = re.search(rb"OWNER=(\d+) END", output)
        self.assertIsNotNone(owner, output)
        pid = int(owner[1])
        try:
            self.assertNotIn("sleep", self.state())
            self.cli("state", "--app", "sleep", "--session", "reported", "working",
                     "Running after startup", "--pid", str(pid))
            self.terminal_output(fd, self.background("#0000ff"))
        finally:
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        self.terminal_output(fd, self.background("#ffffff"))

    # @proves s-tc0165
    # @proves s-tc0166
    # @proves s-tc0167
    # @proves s-tc0168
    # @proves s-tc0169
    # @proves s-e5v7kw
    # @proves s-tc0003
    # @proves s-w3r9xs
    # @proves s-z4x8nb
    # @proves s-q6m8ya
    # @proves s-g8q6dx
    # {#it-s8vct8}
    @unittest.skipUnless(sys.platform == "darwin", "Ghostty monitor requires macOS")
    def test_zsh_events_and_monitor_follow_directory_changes(self):
        self.use_exact_home_palette()
        self.write_config(self.config, {"directory-*": [{"app-*": [
            {"state(completed)": {"colors": {"bg": "white"}}}, {"state(error)": {"colors": {"bg": "red"}}},
        ]}, {"app-zsh": [
            {"state(working*)": {"colors": {"bg": "green"}}}, {"state(working-telnet)": {"colors": {"bg": "magenta"}}},
            {"state(completed-ls)": {"colors": {"bg": "cyan"}}}, {"state(completed-df)": {"colors": {"bg": "yellow"}}},
        ]}]})
        child = self.directory / "child"
        child.mkdir()
        self.cli("color", "--state", "completed", "blue", cwd=child)
        pid, fd = self.start_terminal("/bin/zsh", "-f", "-i")
        source = shlex.join(("source", str(CLI.parent / "tuicolors_apps/zsh.zsh"), str(CLI)))
        commands = "telnet() { sleep 1; }; ls() { return 0; }; df() { return 0; }; "
        os.write(fd, (commands + source + "\n").encode())
        self.terminal_output(fd, self.background("#ffffff"))
        os.write(fd, b"telnet localhost\n")
        self.terminal_output(fd, self.background("#ff00ff"))
        self.assertEqual(self.state()["zsh"][str(pid)], "working-telnet")
        self.terminal_output(fd, self.background("#ffffff"))
        self.assertEqual(self.state()["zsh"][str(pid)], "completed-telnet")
        record = read_states(yaml.safe_load(self.states.read_bytes()))["zsh"][str(pid)]
        self.assertEqual(record["pid"], pid)
        self.assertEqual(record["reason"], "telnet localhost")
        os.write(fd, b"sleep 1\n")
        self.terminal_output(fd, self.background("#008000"))
        self.assertEqual(self.state()["zsh"][str(pid)], "working-sleep")
        self.terminal_output(fd, self.background("#ffffff"))
        self.assertEqual(self.state()["zsh"][str(pid)], "completed-sleep")
        os.write(fd, b"ls -l\n")
        self.terminal_output(fd, self.background("#00ffff"))
        self.assertEqual(self.state()["zsh"][str(pid)], "completed-ls")
        os.write(fd, b"df -h\n")
        self.terminal_output(fd, self.background("#ffff00"))
        self.assertEqual(self.state()["zsh"][str(pid)], "completed-df")
        os.write(fd, b"false\n")
        self.terminal_output(fd, self.background("#ff0000"))
        self.assertEqual(self.state()["zsh"][str(pid)], "error-false")
        record = read_states(yaml.safe_load(self.states.read_bytes()))["zsh"][str(pid)]
        self.assertRegex(record["reason"], r"\b1\b")
        self.assertIn("false", record["reason"])
        os.write(fd, b"cd child\n")
        self.terminal_output(fd, self.background("#0000ff"))
        self.assertNotIn("zsh", self.state())
        self.assertEqual(self.state(child / ".tuicolors-state")["zsh"][str(pid)], "completed-cd")

    # @proves s-tc0123
    # {#it-i2dja0}
    @unittest.skipUnless(sys.platform == "darwin", "Ghostty monitor requires macOS")
    def test_codex_completion_survives_an_active_shell_wrapper(self):
        self.cli("set", "app(zsh).state(completed).colors.bg", "white")
        self.cli("set", "app(zsh).state(working*).colors.bg", "black")
        self.cli("set", "app(codex).state(working).colors.bg", "green")
        self.cli("set", "app(codex).state(completed).colors.bg", "blue")
        pid, fd = self.start_terminal("/bin/zsh", "-f", "-i")
        source = shlex.join(("source", str(CLI.parent / "tuicolors_apps/zsh.zsh"), str(CLI)))
        os.write(fd, (source + "\n").encode())
        self.terminal_output(fd, self.background("#ffffff"))
        os.write(fd, b'; /bin/sh -c \'printf "%s%s\\n" WRAPPER READY; sleep 30\'\n')
        self.terminal_output(fd, b"WRAPPERREADY")
        runtime = Path(self.env["XDG_RUNTIME_DIR"]) / "tuicolors"
        context = next(runtime.glob("*.context"))
        self.assertEqual(context.read_text().split("\0")[2], "sh")

        event = {"cwd": str(self.directory), "session_id": "inside-wrapper"}
        self.cli("hook", "codex", event={**event, "hook_event_name": "UserPromptSubmit"})
        self.terminal_output(fd, self.background("#008000"))
        self.cli("hook", "codex", event={**event, "hook_event_name": "Stop"})
        self.terminal_output(fd, self.background("#0000ff"))
        self.assertEqual(self.state(), {
            "zsh": {str(pid): "working-sh"}, "codex": {"inside-wrapper": "completed"},
        })

    # @proves s-p3fx9a
    # @proves s-z4th8n
    # @proves s-c7m4rg
    # @proves s-ht8p5r
    # {#it-d8i2rx}
    def test_help_lists_only_public_commands(self):
        output = self.cli("--help").stdout
        for command in (
            "run", "restart", "color", "statefile", "state",
            "set", "add", "clear", "pick", "theme", "describe", "find", "reset",
            "allow-in-git", "install", "uninstall", "setup",
        ):
            with self.subTest(command=command):
                self.assertRegex(output, rf"(?m)^  +{command}\s+\S")
        self.assertNotRegex(output, r"\bhook\b|_monitor|_supports_terminal|_shell[-_]|==SUPPRESS==")
        self.assertNotRegex(output, r"\bsetcolors?\b")
        self.assertIn("tuicolor", output.split())
        self.assertIn("man 1 tuicolors", output)
        self.assertIn("man 5 tuicolors", output)

    # @proves s-vx7d4m
    # @proves s-k8q3zn
    # @proves s-j6w2pb
    # {#it-lp7a4u}
    def test_help_documents_command_forms_without_running_them(self):
        cases = {
            ("run",): ("monitor",),
            ("restart",): ("monitor",),
            ("color",): ("--state", "COLOR", "in DIRECTORY"),
            ("statefile",): ("PATH", "in DIRECTORY"),
            ("state",): ("--app", "--session", "--pid", "--clear", "STATE REASON"),
            ("set",): (
                "color COLOR", "color bg|font [STATE] COLOR", "STATE COLOR",
                "theme NAME", "in DIRECTORY", "FIELD VALUE", "set colors",
                "dir(GLOB).app(PATTERN).state(PATTERN).FIELD",
                "state.app(APP).session(ID) STATE REASON", "--pid",
            ),
            ("clear",): ("FIELD", "state.app(APP).session(ID)", "in DIRECTORY"),
            ("add",): ("THEME-FIELD", "NAME", "in DIRECTORY"),
            ("pick",): ("THEME-FIELD", "in DIRECTORY"),
            ("theme",): ("install", "list", "uninstall"),
            ("theme", "install"): ("--replace", "FILE"),
            ("theme", "list"): ("bundled and personal themes",),
            ("theme", "uninstall"): ("NAME", "personal theme"),
            ("describe",): ("FIELD", "theme [NAME]", "themes"),
            ("find",): ("themes",),
            ("find", "themes"): ("PATTERN", "case-insensitive"),
            ("reset",): ("in DIRECTORY",),
            ("allow-in-git",): ("true", "false", "in DIRECTORY"),
            ("install",): ("codex", "zsh", "include: app(APP)"),
            ("uninstall",): ("codex", "zsh"),
            ("setup",): ("home configuration", "choose app integrations"),
        }
        before = set(self.root.rglob("*"))
        for command, phrases in cases.items():
            with self.subTest(command=command):
                result = self.cli(*command, "--help")
                self.assertEqual(result.stderr, "")
                output = " ".join(result.stdout.split())
                self.assertIn(f"usage: tuicolors {' '.join(command)}", output)
                for phrase in phrases:
                    self.assertIn(phrase, output)
        self.assertEqual(set(self.root.rglob("*")), before)


if __name__ == "__main__":
    unittest.main()
