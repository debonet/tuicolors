from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import pty
import select
import shlex
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "bin" / "tuicolors"
sys.path.insert(0, str(CLI.parent))

from tuicolors_apps import codex, zsh
from tuicolors_colors import checked_frames, resolve
from tuicolors_config import Config, config_sources
from tuicolors_platforms import macos_ghostty
from tuicolors_state import read_states, selected_state


class TuicolorsTests(unittest.TestCase):
    def setUp(self):
        (ROOT / "tmp").mkdir(exist_ok=True)
        temporary = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.home = self.root / "home"
        self.home.mkdir()
        self.write_config(self.root / ".tuicolors", {"directory-*": [{"app-*": [{"state-file": ".tuicolors-state"}]}]})
        self.directory = self.root / "project"
        self.directory.mkdir()
        self.config = self.directory / ".tuicolors"
        self.states = self.directory / ".tuicolors-state"
        self.env = os.environ | {
            "TERM_PROGRAM": "ghostty", "XDG_RUNTIME_DIR": str(self.root / "runtime"),
            "XDG_CONFIG_HOME": str(self.root / "config"), "HOME": str(self.home),
        }
        home = patch.dict(os.environ, {"HOME": self.env["HOME"]})
        home.start()
        self.addCleanup(home.stop)
        self.env["PATH"] = f"{Path(sys.executable).parent}:{self.env['PATH']}"
        # The scratch directory is inside the checkout. Keep its tests from
        # inheriting the checkout's live configuration or installed themes.
        (self.root / "sitecustomize.py").write_text(
            "from pathlib import Path\n"
            "import tuicolors_config\n"
            "root = Path(__file__).resolve().parent\n"
            "config_sources = tuicolors_config.config_sources\n"
            "def fixture_sources(directory, user_config=None):\n"
            "    return [p for p in config_sources(directory, user_config) if p.is_relative_to(root)]\n"
            "tuicolors_config.config_sources = fixture_sources\n"
        )
        self.env["PYTHONPATH"] = os.pathsep.join((str(self.root), str(CLI.parent)))
        sources = patch("tuicolors_config.config_sources", side_effect=self.fixture_sources)
        sources.start()
        self.addCleanup(sources.stop)

    def fixture_sources(self, directory, user_config=None):
        return [path for path in config_sources(directory, user_config) if path.is_relative_to(self.root)]

    def cli(self, *args, event=None, cwd=None, ok=True):
        result = subprocess.run(
            [sys.executable, "-B", CLI, *args], cwd=cwd or self.directory, env=self.env,
            input=json.dumps(event) if event is not None else "", text=True, capture_output=True, timeout=10,
        )
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return result

    def state(self, path=None):
        return read_states(yaml.safe_load((path or self.states).read_text()) or {})

    def write_config(self, path, document):
        path.write_text(yaml.safe_dump(document, sort_keys=False))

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

    def test_default_layer(self):
        with patch("tuicolors_config.config_sources", return_value=[self.home / ".tuicolors", self.config]):
            defaults = Config(self.directory, home=self.home)
            config = defaults.for_app("custom")
        self.assertEqual(config.path, self.states)
        self.assertEqual(resolve(config.color("working")[0][0]), "#000000")
        self.assertEqual(resolve(config.color("completed")[0][0]), "#525252")
        self.assertEqual(resolve(config.color("error")[0][0]), "#cc0000")
        self.assertEqual(config.color("active"), config.color("working"))

    def test_layers_match_relative_directories_and_override_fields(self):
        nested = self.directory / "subtree" / "child"
        nested.mkdir(parents=True)
        home_config = self.home / ".tuicolors"
        self.write_config(home_config, {"directory-*": [
            {"app-*": [{"bg-color-error": "yellow"}]},
            {"app-codex": [{"bg-color-blocked": "red"}]},
        ]})
        self.write_config(self.config, {
            "directory-subtree/*": [
                {"app-cod*": [{"bg-color-review*": "orange"}, {"state-file": "logs/codex.yml"}]},
                {"app-codex": [{"bg-color-review-wait": "blue"}]},
            ],
            "directory-*": [{"app-*": [{"bg-color-review-wait": "white"}, {"state-file": "state.yml"}]}],
        })
        self.write_config(nested / ".tuicolors", {"directory-.": [
            {"app-codex": [{"bg-color-review*": "green"}]},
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

    def test_cli_writes_nested_configuration_and_separate_app_states(self):
        self.cli("color", "--app", "editor", "--state", "lint*", "blue, 1000, red")
        self.cli("color", "--dir", "child/*", "--state", "completed", "cyan")
        self.cli("statefile", "--app", "editor", "logs/editor.yml")
        before = self.config.read_bytes()
        document = yaml.safe_load(before)
        self.assertIn("app(editor)", document["directory(*)"][0])
        self.assertIn("directory(child/*)", document)
        self.cli("state", "--app", "editor", "--session", "window1", "linting")
        self.cli("state", "--app", "shell", "--session", "42", "working")
        self.assertEqual(self.config.read_bytes(), before)
        self.assertEqual(self.state(self.directory / "logs/editor.yml"), {"editor": {"window1": "linting"}})
        self.assertEqual(self.state(), {"shell": {"42": "working"}})
        config = Config(self.directory, home=self.home)
        self.assertEqual(selected_state(config), ("editor", "linting"))
        self.cli("state", "--app", "editor", "--session", "window1", "--clear")
        self.assertEqual(selected_state(config), ("shell", "working"))

    def test_state_default_session_is_parent_pid(self):
        self.env["CODEX_SESSION_ID"] = "something-else"
        self.cli("state", "--app", "editor", "indexing")
        self.assertEqual(self.state(), {"editor": {str(os.getpid()): "indexing"}})

    def test_saving_config_adds_ignore_rules_once_at_the_repository_root(self):
        (self.directory / ".git").mkdir()
        ignore = self.directory / ".gitignore"
        ignore.write_text("# Existing rule\ncache/")
        child = self.directory / "child"
        child.mkdir()
        self.cli("color", "invalid color", cwd=child, ok=False)
        self.assertEqual(ignore.read_text(), "# Existing rule\ncache/")
        self.cli("setcolor", "codex", "blue", cwd=child)
        self.cli("statefile", "--app", "codex", "codex-state.yml", cwd=child)
        self.assertEqual(ignore.read_text(), "# Existing rule\ncache/\n.tuicolors\n.tuicolors.lock\n")
        self.assertFalse((child / ".gitignore").exists())

    def test_allow_in_git_exempts_only_the_selected_config(self):
        subprocess.run(["git", "init", "-q"], cwd=self.directory, check=True)
        child = self.directory / "child [shared]"
        child.mkdir()
        self.cli("color", "blue")
        self.cli("color", "green", cwd=child)
        self.cli("allow-in-git", cwd=child)
        self.cli("allow-in-git", cwd=child)

        def ignored(path):
            result = subprocess.run(
                ["git", "check-ignore", "-q", "--no-index", str(path.relative_to(self.directory))], cwd=self.directory,
            )
            self.assertIn(result.returncode, (0, 1))
            return result.returncode == 0

        self.assertFalse(ignored(child / ".tuicolors"))
        self.assertTrue(ignored(child / ".tuicolors.lock"))
        self.assertTrue(ignored(self.config))
        self.assertTrue(yaml.safe_load((child / ".tuicolors").read_text())["allow-in-git"])
        self.assertEqual((self.directory / ".gitignore").read_text().count("# tuicolors allow-in-git"), 1)

        self.cli("allow-in-git", "false", cwd=child)
        self.assertTrue(ignored(child / ".tuicolors"))
        self.assertEqual((self.directory / ".gitignore").read_text(), ".tuicolors\n.tuicolors.lock\n")
        self.cli("allow-in-git")
        self.cli("color", "red", cwd=child)
        self.assertFalse(ignored(self.config))
        self.assertTrue(ignored(child / ".tuicolors"))

    def test_setcolors_inherits_each_app_preset_unless_a_directory_overrides_it(self):
        self.cli("color", "--app", "codex", "--state", "working", "red")
        self.cli("statefile", "--dir", ".", "--app", "codex", "codex.yml")
        self.cli("setcolor", "codex", "blue")
        self.cli("setcolors", "zsh", "blue")
        config = Config(self.directory, home=self.home)
        presets = {
            "codex": (".1*blue", ".2*blue", ["#00001a", "#000033"]),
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
        self.cli("setcolors", "--dir", ".", "codex", "green", cwd=child)
        self.assertEqual(Config(child, home=self.home).for_app("codex").color("working"), [(".1*green", None)])
        grandchild = child / "grandchild"
        grandchild.mkdir()
        self.assertEqual(Config(grandchild, home=self.home).for_app("codex").color("working"), [(".1*blue", None)])
        before = self.config.read_bytes()
        self.cli("setcolors", "codex", "blue, red", ok=False)
        self.assertEqual(self.config.read_bytes(), before)

    def test_set_accepts_each_color_form_and_chooses_the_app_preset(self):
        self.env.pop("CODEX_SESSION_ID", None)
        self.cli("set", "color", "blue")
        self.env["CODEX_SESSION_ID"] = "active-codex"
        self.cli("set", "color", "bg", "red")
        self.cli("set", "color", "font", "white")
        config = Config(self.directory, home=self.home)
        self.assertEqual(config.for_app("zsh").color("working"), [(".25*blue", None)])
        codex_colors = config.for_app("codex")
        self.assertEqual(codex_colors.color("working"), [(".1*red", None)])
        self.assertEqual(codex_colors.color("completed", channel="font"), [("dark white", None)])
        self.assertEqual(codex_colors.color("blocked", channel="font"), [("white", 0.5), ("dark white", 0.5)])

        self.cli("set", "error", "maroon")
        self.cli("set", "color", "bg", "working", "black")
        self.cli("set", "color", "font", "working", "green, 200, white")
        self.cli("set", "--app", "zsh", "color", "font", "light gray")
        self.cli("set", "--app", "zsh", "color", "font", "working-telnet", "yellow")
        config = Config(self.directory, home=self.home)
        codex_colors = config.for_app("codex")
        self.assertEqual(codex_colors.color("error"), [("maroon", None)])
        self.assertEqual(codex_colors.color("working"), [("black", None)])
        self.assertEqual(codex_colors.color("working", channel="font"), [("green", 0.2), ("white", 0.5)])
        zsh_colors = config.for_app("zsh")
        self.assertEqual(zsh_colors.color("working-telnet", channel="font"), [("yellow", None)])
        self.assertEqual(zsh_colors.color("working-sleep", channel="font"), [("light gray", None)])
        self.assertEqual(zsh_colors.color("error-ls", channel="font"), [("#ff6b6b", None)])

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
        self.cli("state", "--app", "editor", "--session", "42", "working", ok=False)
        self.assertEqual(self.states.read_text(), "states: [\n")

    def test_color_repairs_a_hex_value_parsed_as_a_yaml_comment(self):
        self.config.write_text("directory-*:\n- app-codex:\n  - bg-color-working: #050505\n")
        with self.assertRaisesRegex(ValueError, r"\.tuicolors:3: bg-color-working.*Quote hexadecimal"):
            Config(self.directory, home=self.home)
        self.cli("color", "--app", "codex", "--state", "working", "#050505")
        value, duration = Config(self.directory, home=self.home).for_app("codex").color("working")[0]
        self.assertEqual((resolve(value), duration), ("#050505", None))

    def test_cli_migrates_old_color_prefixes_to_bg_color(self):
        self.write_config(self.config, {"directory-*": [{"app-zsh": [
            {"color-working*": "blue"}, {"colordef-working-telnet": "green"},
            {"bgcolor-completed": "orange"}, {"fontcolor-completed": "$color-bg-completed"},
        ]}]})
        self.assertEqual(Config(self.directory).for_app("zsh").color("working-telnet"), [("green", None)])
        self.cli("color", "--app", "zsh", "--state", "working-telnet", "red")
        settings = Config(self.directory).for_app("zsh")
        self.assertEqual(settings.color("working-telnet"), [("red", None)])
        self.assertEqual(settings.color("working-ssh"), [("blue", None)])
        self.assertNotRegex(self.config.read_text(), r"- (?:color|colordef|bgcolor|fontcolor)-")
        self.assertIn("bg-color-working-telnet: red", self.config.read_text())
        self.assertIn("font-color-completed: $bg-color-completed", self.config.read_text())
        self.assertEqual(settings.color("completed", channel="font"), [("orange", None)])

    def test_concurrent_session_writes_do_not_erase_each_other(self):
        def update(index):
            self.cli("state", "--app", f"app-{index % 2}", "--session", str(index), "working")
        with ThreadPoolExecutor(max_workers=5) as pool:
            list(pool.map(update, range(12)))
        self.assertEqual(self.state(), {
            "app-0": {str(index): "working" for index in range(0, 12, 2)},
            "app-1": {str(index): "working" for index in range(1, 12, 2)},
        })

    def test_codex_hooks_keep_explicit_block_and_only_own_session(self):
        def hook(event, session):
            return self.cli("hook", "codex", cwd=self.root, event={
                "hook_event_name": event, "session_id": session, "cwd": str(self.directory),
            })
        output = json.loads(hook("SessionStart", "session1").stdout)
        self.assertIn("--app codex --session session1 blocked", output["hookSpecificOutput"]["additionalContext"])
        self.assertFalse(self.states.exists())
        hook("UserPromptSubmit", "session1")
        hook("UserPromptSubmit", "session2")
        self.cli("state", "--app", "codex", "--session", "session1", "blocked")
        hook("Stop", "session1")
        hook("Interrupt", "session2")
        self.assertEqual(self.state(), {"codex": {"session1": "blocked", "session2": "completed"}})
        hook("UserPromptSubmit", "session1")
        self.assertEqual(self.state()["codex"]["session1"], "working")
        hook("SessionEnd", "session1")
        self.assertEqual(self.state(), {"codex": {"session2": "completed"}})

    def test_v2_codex_color_overrides_are_read_and_converted_on_edit(self):
        self.config.write_text("color-working: '#18080a'\ncolor-blocked: [dark title, very dark directory]\nworking: []\n")
        before = Config(self.directory, home=self.home).for_app("codex")
        self.assertEqual(before.color("working"), [("#18080a", None)])
        self.assertEqual(before.color("blocked"), [("dark title", 0.5), ("dark dark directory", 0.5)])
        self.cli("color", "--app", "codex", "--state", "error", "magenta")
        document = yaml.safe_load(self.config.read_text())
        self.assertEqual(list(document), ["directory(*)"])
        self.assertEqual(Config(self.directory, home=self.home).for_app("codex").color("working"), before.color("working"))

    def test_integrations_install_and_uninstall_independently(self):
        self.directory.joinpath(".zshrc").write_text("# existing\n")
        other = {"type": "command", "command": "other-hook"}
        hooks = self.directory / "hooks.json"
        hooks.write_text(json.dumps({"hooks": {"Stop": [{"hooks": [other]}]}}))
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
        return Path(self.env["XDG_CONFIG_HOME"]) / "tuicolors" / "themes" / source.name

    def theme_config(self, directory=None):
        with patch.dict(os.environ, {"XDG_CONFIG_HOME": self.env["XDG_CONFIG_HOME"]}):
            return Config(directory or self.directory, home=self.home)

    def test_parenthesized_scopes_match_in_both_orders(self):
        self.config.write_text(
            "app(*):\n"
            "  red: '#881111'\n"
            "  bg-color-blocked: $red\n"
            "dir(foobar):\n"
            "  red: '#551133'\n"
            "  font-color-blocked: white\n"
            "directory(baz):\n"
            "  - app(bing):\n"
            "      - something: orange\n"
            "      - bg-color-blocked: $something\n"
            "app(bop):\n"
            "  - dir(funny*):\n"
            "      - another: teal\n"
            "      - bg-color-blocked: $another\n"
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

    def test_cli_edits_mapping_scopes_and_expands_nested_theme_scopes(self):
        self.install_theme("nested", "- dir(.):\n    font-color-working: yellow\n")
        self.config.write_text(
            "dir(.):\n"
            "  app(codex):\n"
            "    bg-color-working: teal\n"
            "  font-color-completed: white\n"
        )
        self.cli("set", "theme", "--dir", ".", "--app", "codex", "nested")
        self.cli("color", "--dir", ".", "--app", "codex", "--state", "working", "blue")
        self.assertEqual(yaml.safe_load(self.config.read_text()), {"directory(.)": [
            {"font-color-completed": "white"},
            {"app(codex)": [{"theme": "nested"}, {"bg-color-working": "blue"}]},
        ]})
        config = self.theme_config()
        self.assertEqual(config.for_app("codex").color("working", channel="font"), [("yellow", None)])
        self.assertIsNone(config.for_app("zsh").color("working", channel="font"))

    def test_recursive_scope_aliases_report_the_source(self):
        self.config.write_text("app(*): &scope\n  dir(*): *scope\n")
        with self.assertRaisesRegex(ValueError, r"\.tuicolors:2: circular YAML scope"):
            self.theme_config()

    def test_themes_expand_in_order_and_follow_the_insertion_scope(self):
        self.install_theme("sea_foam", "- bg-color-working: teal\n- font-color-blocked: white\n")
        self.install_theme("warm", "- bg-color-working: orange\n- font-color-blocked: yellow\n")
        for first, second, expected in (("sea_foam", "warm", "yellow"), ("warm", "sea_foam", "white")):
            self.write_config(self.config, {})
            self.cli("set", "theme", first)
            self.cli("set", "theme", second)
            config = self.theme_config()
            self.assertEqual(config.for_app("zsh").color("blocked", channel="font"), [(expected, None)])
            self.assertEqual(yaml.safe_load(self.config.read_text()), {
                "directory(*)": [{"theme": first}, {"theme": second}],
            })

        self.install_theme("codex_rules", "- app-codex:\n  - theme: sea_foam\n")
        self.write_config(self.config, {"directory-*": [
            {"theme": "sea_foam"},
            {"theme": "warm"},
            {"theme": "codex_rules"},
            {"font-color-*": "red"},
            {"app-codex": [{"font-color-blocked": "yellow"}]},
        ]})
        self.cli("set", "theme", "--app", "editor", "sea_foam")
        config = self.theme_config()
        self.assertEqual(config.for_app("codex").color("blocked", channel="font"), [("yellow", None)])
        self.assertEqual(config.for_app("codex").color("working", channel="font"), [("red", None)])
        self.assertEqual(config.for_app("zsh").color("blocked", channel="font"), [("red", None)])
        self.assertEqual(config.for_app("editor").color("blocked", channel="font"), [("white", None)])
        for app, expected in (("codex", "teal"), ("editor", "teal"), ("zsh", "orange")):
            self.assertEqual(config.for_app(app).color("working"), [(expected, None)])

    def test_set_theme_directory_scope_and_git_ignore_policy(self):
        self.install_theme("sea_foam", "- bg-color-working: teal\n")
        (self.directory / ".git").mkdir()
        child = self.directory / "child"
        child.mkdir()
        self.cli("color", "--state", "working", "blue")
        self.cli("set", "theme", "--dir", ".", "--app", "codex", "sea_foam")
        self.assertEqual(self.theme_config().for_app("codex").color("working"), [("teal", None)])
        self.assertEqual(self.theme_config().for_app("zsh").color("working"), [("blue", None)])
        self.assertEqual(self.theme_config(child).for_app("codex").color("working"), [("blue", None)])
        self.cli("set", "theme", "sea_foam")
        self.assertEqual(self.theme_config(child).for_app("codex").color("working"), [("teal", None)])
        self.assertEqual(self.theme_config(child).for_app("zsh").color("working"), [("teal", None)])
        self.assertEqual((self.directory / ".gitignore").read_text(), ".tuicolors\n.tuicolors.lock\n")

    def test_set_theme_random_saves_the_selected_installed_name(self):
        result = self.cli("set", "theme", "random", ok=False)
        self.assertIn("no themes are installed", result.stderr)
        self.assertFalse(self.config.exists())

        installed = {"sea_foam": "teal", "warm": "orange"}
        for name, color in installed.items():
            self.install_theme(name, f"- bg-color-working: {color}\n")
        name = self.cli("set", "theme", "--dir", ".", "--app", "codex", "random").stdout.strip()
        self.assertIn(name, installed)
        self.assertEqual(yaml.safe_load(self.config.read_text()), {
            "directory(.)": [{"app(codex)": [{"theme": name}]}],
        })
        self.assertEqual(self.theme_config().for_app("codex").color("working"), [(installed[name], None)])

    def test_codex_theme_replaces_local_rules_and_inherits_installed_blocked_default(self):
        home_config = self.home / ".tuicolors"
        self.write_config(home_config, {"app(zsh)": {"font-color": "white"}})
        self.env["CODEX_HOME"] = str(self.home / ".codex")
        for _ in range(2):
            self.cli("install", "codex")
        self.assertEqual(yaml.safe_load(home_config.read_text()), {
            "app(codex)": [
                {"bg-color-blocked": ["$bg-color-working", "$bg-color-completed"]},
                {"font-color-blocked": ["$font-color-working", "$font-color-completed"]},
            ],
            "app(zsh)": {"font-color": "white"},
        })

        self.write_config(self.config, {"directory(*)": [
            {"app(codex)": [{"bg-color-working": "green"}, {"bg-color-blocked": "orange"}]},
            {"app(codex)": [{"theme": "old_theme"}]},
        ]})
        self.cli("theme", "install", str(ROOT / "themes" / "one_half_dark.yml"))
        self.cli("set", "theme", "--app", "codex", "one_half_dark")
        self.assertEqual(yaml.safe_load(self.config.read_text()), {
            "directory(*)": [{"app(codex)": [{"theme": "one_half_dark"}]}],
        })
        codex_config = self.theme_config().for_app("codex")
        self.assertEqual(codex_config.color("blocked"), [("#364b61", 0.5), ("#282c34", 0.5)])
        self.assertEqual(codex_config.color("blocked", channel="font"), [("#dcdfe4", 0.5), ("#dcdfe4", 0.5)])

    def test_codex_installer_adds_missing_foreground_default_and_keeps_custom_background(self):
        home_config = self.home / ".tuicolors"
        self.write_config(home_config, {"app(codex)": {"bg-color-blocked": "teal"}})
        codex.configure(CLI, install=True, home=self.directory)
        config = self.theme_config().for_app("codex")
        self.assertEqual(config.color("blocked"), [("teal", None)])
        self.assertIsNone(config.color("blocked", channel="font"))
        self.cli("set", "--app", "codex", "color", "font", "working", "cyan")
        config = self.theme_config().for_app("codex")
        self.assertEqual(config.color("blocked", channel="font"), [("cyan", 0.5), (None, 0.5)])
        self.cli("set", "--app", "codex", "color", "font", "completed", "yellow")
        config = self.theme_config().for_app("codex")
        self.assertEqual(config.color("blocked", channel="font"), [("cyan", 0.5), ("yellow", 0.5)])

        self.write_config(home_config, {"app(codex)": {"font-color-blocked": "white"}})
        codex.configure(CLI, install=True, home=self.directory)
        self.assertEqual(self.theme_config().for_app("codex").color("blocked", channel="font"), [("white", None)])

    def test_set_app_theme_replaces_app_first_rules_and_keeps_other_scopes(self):
        self.install_theme("palette", "- bg-color-working: blue\n")
        self.write_config(self.config, {
            "app(codex)": {
                "bg-color-working": "red",
                "directory(*)": {"font-color": "yellow"},
                "directory(special)": {"bg-color-working": "teal"},
            },
            "directory(*)": [
                {"app(codex)": {"bg-color-working": "green"}},
                {"app(zsh)": {"font-color": "white"}},
            ],
        })
        self.cli("set", "theme", "--app", "codex", "palette")
        self.assertEqual(yaml.safe_load(self.config.read_text()), {
            "app(codex)": [{"directory(special)": {"bg-color-working": "teal"}}],
            "directory(*)": [
                {"app(zsh)": {"font-color": "white"}},
                {"app(codex)": [{"theme": "palette"}]},
            ],
        })

    def test_color_references_use_app_overrides_from_later_config_layers(self):
        self.write_config(self.home / ".tuicolors", {"directory-*": [
            {"app-codex": [{"color-bg-blocked": ["$color-bg-working", "$color-bg-completed"]}]},
        ]})
        self.cli("set", "--app", "codex", "working", "blue", cwd=self.root)
        self.install_theme("sea_foam", "- bg-color-working*: teal\n- bg-color-completed: green\n")
        self.cli("set", "theme", "--app", "codex", "sea_foam")
        child = self.directory / "child"
        child.mkdir()
        self.cli("set", "--app", "codex", "completed", "white", cwd=child)

        self.assertEqual(self.theme_config(self.root).for_app("codex").color("blocked"),
                         [("blue", 0.5), ("dark dark gray", 0.5)])
        self.assertEqual(self.theme_config().for_app("codex").color("blocked"), [("teal", 0.5), ("green", 0.5)])
        self.assertEqual(self.theme_config(child).for_app("codex").color("blocked"),
                         [("teal", 0.5), ("white", 0.5)])
        self.assertIsNone(self.theme_config(child).for_app("editor").color("blocked"))

    def test_color_references_expand_sequences_and_keep_explicit_timing(self):
        self.cli("set", "--app", "codex", "color", "font", "working", "yellow, 1000, white, 250")
        self.cli("set", "--app", "codex", "completed", "$color-font-working")
        self.cli("set", "--app", "codex", "color", "bg", "blocked",
                 "dark $bg-color-completed, 700, blue")
        app = self.theme_config().for_app("codex")
        self.assertEqual(app.color("completed"), [("yellow", 1.0), ("white", 0.25)])
        self.assertEqual(app.color("blocked"), [("dark yellow", 0.7), ("dark white", 0.7), ("blue", 0.5)])

    def test_color_references_report_cycles_and_undefined_colors(self):
        self.config.write_text(
            "directory-*:\n- app-codex:\n"
            "  - bg-color-working: $font-color-working\n"
            "  - font-color-working: $bg-color-working\n"
            "  - bg-color-completed: $bg-color-undetermined\n"
        )
        app = self.theme_config().for_app("codex")
        with self.assertRaisesRegex(ValueError, r"\.tuicolors:3: circular.*\$bg-color-working -> \$font-color-working -> \$bg-color-working"):
            app.color("working")
        with self.assertRaisesRegex(ValueError, r"\.tuicolors:5: .*undefined color reference \$bg-color-undetermined"):
            app.color("completed")

    def test_named_values_inherit_and_override_by_directory_and_app(self):
        bar = self.directory / "bar"
        bar.mkdir()
        self.write_config(self.config, {
            "directory-*": [{"app-*": [
                {"red": "#ff0000"},
                {"metadata": {"count": 12, "enabled": True, "label": None}},
                {"font-color": "$red"},
            ]}],
            "directory-bar": [
                {"app-*": [{"red": "#884444"}]},
                {"app-codex": [{"bg-color": "dark $red"}]},
            ],
        })
        codex = self.theme_config(bar).for_app("codex")
        for state in ("working", "completed", "blocked", "custom"):
            self.assertEqual(resolve(codex.color(state)[0][0]), "#6d3636")
            self.assertEqual(codex.color(state, channel="font"), [("#884444", None)])
        self.assertEqual(self.theme_config().for_app("codex").color("working", channel="font"),
                         [("#ff0000", None)])
        zsh = self.theme_config(bar).for_app("zsh")
        self.assertEqual(zsh.color("working-ls"), [("black", None)])
        self.assertEqual(zsh.color("working-ls", channel="font"), [("#884444", None)])

    def test_named_values_resolve_through_themes_and_report_invalid_values(self):
        self.install_theme("palette", "- accent: blue\n- bg-color: $accent\n")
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

    def test_theme_validation_preserves_configuration_and_reports_sources(self):
        self.cli("color", "blue")
        before = self.config.read_bytes()
        self.install_theme("apps", "- app-codex:\n  - bg-color-working: teal\n")
        self.install_theme("wrapper", "- theme: apps\n")
        result = self.cli("set", "theme", "--app", "zsh", "wrapper", ok=False)
        self.assertIn("apps.yml:1: app scopes cannot directly contain other app scopes", result.stderr)
        self.assertIn("wrapper -> apps", result.stderr)
        self.assertEqual(self.config.read_bytes(), before)

        path = self.install_theme("bad_color", "- font-color-working: no-such-color\n")
        result = self.cli("set", "theme", "--dir", "child", "bad_color", ok=False)
        self.assertIn(f"{path}:1: font-color-working:", result.stderr)
        self.assertEqual(self.config.read_bytes(), before)

        path.write_text("- theme:apps\n")
        result = self.cli("set", "theme", "bad_color", ok=False)
        self.assertIn(f"{path}:1: Write theme: apps", result.stderr)
        self.assertEqual(self.config.read_bytes(), before)
        self.config.write_text("directory-*:\n- theme:apps\n")
        with self.assertRaisesRegex(ValueError, r"\.tuicolors:2: Write theme: apps"):
            self.theme_config()

    def test_theme_includes_report_missing_files_and_cycles_across_scopes(self):
        self.install_theme("outer", "- app-codex:\n  - theme: inner\n")
        self.install_theme("inner", "- theme: missing\n")
        result = self.cli("set", "theme", "outer", ok=False)
        self.assertIn("theme 'missing' is not installed", result.stderr)
        self.assertIn("outer -> inner -> missing", result.stderr)
        self.assertFalse(self.config.exists())

        self.install_theme("inner", "- theme: outer\n", replace=True)
        result = self.cli("set", "theme", "outer", ok=False)
        self.assertIn("circular theme include", result.stderr)
        self.assertIn("outer -> inner -> outer", result.stderr)
        self.assertFalse(self.config.exists())

    def test_theme_uninstall_keeps_references_other_themes_and_app_integrations(self):
        codex.configure(CLI, install=True, home=self.directory)
        zsh.configure(CLI, install=True, home=self.directory)
        hooks = [self.directory / "hooks.json", self.directory / ".zshrc"]
        original_hooks = [path.read_bytes() for path in hooks]
        first = self.install_theme("first", "- bg-color-working: teal\n")
        second = self.install_theme("second", "- bg-color-working: orange\n")
        source = self.root / "first.yml"
        source.write_text("- bg-color-working: blue\n")
        result = self.cli("theme", "install", str(source), ok=False)
        self.assertIn("--replace", result.stderr)
        source.write_text("- theme:second\n")
        result = self.cli("theme", "install", "--replace", str(source), ok=False)
        self.assertIn(f"{source}:1: Write theme: second", result.stderr)
        self.assertIn("teal", first.read_text())
        self.assertEqual(self.cli("theme", "list").stdout.splitlines(), ["first", "second"])
        self.cli("set", "theme", "first")
        before = self.config.read_bytes()

        self.cli("theme", "uninstall", "first")
        self.assertFalse(first.exists())
        self.assertTrue(second.exists())
        self.assertEqual(self.cli("theme", "list").stdout.splitlines(), ["second"])
        self.assertEqual(self.config.read_bytes(), before)
        self.assertEqual([path.read_bytes() for path in hooks], original_hooks)

    def test_osc_colors_and_restore(self):
        read_fd, write_fd = os.pipe()
        try:
            macos_ghostty.set_background(write_fd, "#203050")
            macos_ghostty.set_background(write_fd, None)
            macos_ghostty.set_foreground(write_fd, "#abcdef")
            macos_ghostty.set_foreground(write_fd, None)
            expected = (self.background("#203050") + b"\x1b]111\x1b\\"
                        + b"\x1b]10;#abcdef\x1b\\\x1b]110\x1b\\")
            self.assertEqual(os.read(read_fd, 128), expected)
        finally:
            os.close(read_fd)
            os.close(write_fd)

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

    @unittest.skipUnless(sys.platform == "darwin", "Ghostty monitor requires macOS")
    def test_monitor_animates_both_colors_independently_and_restores_font(self):
        self.cli("set", "--app", "*", "color", "bg", "completed", "red, 2300, blue")
        self.cli("set", "--app", "*", "color", "font", "completed", "yellow, 200, cyan")
        command = '"$1" -B "$2"; exec /bin/sleep 30'
        _, fd = self.start_terminal("/bin/sh", "-c", command, "sh", sys.executable, str(CLI))
        output = self.terminal_output(fd, b"\x1b]10;#00ffff\x1b\\")
        self.assertIn(self.background("#ff0000"), output)
        self.assertIn(b"\x1b]10;#ffff00\x1b\\", output)
        self.assertNotIn(self.background("#0000ff"), output)

        self.cli("set", "--app", "*", "color", "font", "completed", "white")
        self.terminal_output(fd, b"\x1b]10;#ffffff\x1b\\")
        self.write_config(self.config, {"directory-*": [{"app-*": [
            {"bg-color-completed": "red, 2300, blue"},
        ]}]})
        output = self.terminal_output(fd, b"\x1b]110\x1b\\")
        self.assertNotIn(b"\x1b]111\x1b\\", output)
        self.terminal_output(fd, self.background("#0000ff"))

    @unittest.skipUnless(sys.platform == "darwin", "Ghostty monitor requires macOS")
    def test_monitor_reloads_nested_themes_and_keeps_colors_on_invalid_updates(self):
        self.install_theme("outer", "- theme: inner\n")
        inner = self.install_theme("inner", "- bg-color-completed: teal\n- font-color-completed: white\n")
        self.cli("set", "theme", "outer")
        command = '"$1" -B "$2"; exec /bin/sleep 30'
        _, fd = self.start_terminal("/bin/sh", "-c", command, "sh", sys.executable, str(CLI))
        initial = self.terminal_output(fd, b"\x1b]10;#ffffff\x1b\\")
        self.assertIn(self.background("#008080"), initial)
        self.install_theme("inner", "- bg-color-completed: blue\n- font-color-completed: yellow\n", replace=True)
        yellow = b"\x1b]10;#ffff00\x1b\\"
        blue = self.background("#0000ff")
        self.assertIn(blue, self.terminal_output(fd, yellow))

        log = Path(self.env["XDG_RUNTIME_DIR"]) / "tuicolors" / "errors.log"
        inner.write_text("- bg-color-completed: orange\n- theme: missing\n")
        self.assertIn(blue, self.terminal_output(fd, yellow))
        self.assertIn("outer -> inner -> missing", log.read_text())
        inner.write_text("- theme: outer\n")
        self.assertIn(blue, self.terminal_output(fd, yellow))
        self.assertIn("outer -> inner -> outer", log.read_text())
        self.assertIn("circular theme include", log.read_text())

        inner.write_text("- bg-color-completed: red\n- font-color-completed: cyan\n")
        self.assertIn(self.background("#ff0000"), self.terminal_output(fd, b"\x1b]10;#00ffff\x1b\\"))

    @unittest.skipUnless(sys.platform == "darwin", "Ghostty monitor requires macOS")
    def test_monitor_refreshes_referenced_colors_while_codex_stays_blocked(self):
        codex.configure(CLI, install=True, home=self.directory)
        self.install_theme("palette", "- bg-color-working: blue\n- bg-color-completed: green\n")
        self.cli("set", "theme", "--app", "codex", "palette")
        self.cli("state", "--app", "codex", "--session", "paused", "blocked")
        command = '"$1" -B "$2"; exec /bin/sleep 30'
        _, fd = self.start_terminal("/bin/sh", "-c", command, "sh", sys.executable, str(CLI))
        self.terminal_output(fd, self.background("#0000ff"))
        self.terminal_output(fd, self.background("#008000"))

        self.install_theme("palette", "- bg-color-working: red\n- bg-color-completed: teal\n"
                           "- font-color-working: white\n- font-color-completed: yellow\n", replace=True)
        self.assertIn(self.background("#ff0000"), self.terminal_output(fd, b"\x1b]10;#ffffff\x1b\\"))
        self.assertIn(self.background("#008080"), self.terminal_output(fd, b"\x1b]10;#ffff00\x1b\\"))
        self.assertEqual(self.state()["codex"]["paused"], "blocked")

    @unittest.skipUnless(sys.platform == "darwin", "Ghostty monitor requires macOS")
    def test_zsh_events_and_monitor_follow_directory_changes(self):
        self.write_config(self.config, {"directory-*": [{"app-*": [
            {"bg-color-completed": "white"}, {"bg-color-error": "red"},
        ]}, {"app-zsh": [
            {"bg-color-working*": "green"}, {"bg-color-working-telnet": "magenta"},
            {"bg-color-completed-ls": "cyan"}, {"bg-color-completed-df": "yellow"},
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
        os.write(fd, b"cd child\n")
        self.terminal_output(fd, self.background("#0000ff"))
        self.assertNotIn("zsh", self.state())
        self.assertEqual(self.state(child / ".tuicolors-state")["zsh"][str(pid)], "completed-cd")

    @unittest.skipUnless(sys.platform == "darwin", "Ghostty monitor requires macOS")
    def test_codex_completion_survives_an_active_shell_wrapper(self):
        self.cli("color", "--app", "zsh", "--state", "completed", "white")
        self.cli("color", "--app", "zsh", "--state", "working*", "black")
        self.cli("color", "--app", "codex", "--state", "working", "green")
        self.cli("color", "--app", "codex", "--state", "completed", "blue")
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


if __name__ == "__main__":
    unittest.main()
