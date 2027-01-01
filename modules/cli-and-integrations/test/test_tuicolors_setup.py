import errno
import json
import os
from pathlib import Path
import select
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import yaml


ROOT = Path(__file__).resolve().parents[3]
CLI = (sys.executable, "-B", str(ROOT / "bin" / "tuicolors"))
sys.path.insert(0, str(ROOT / "bin"))

from tuicolors_bootstrap import add_module_paths

add_module_paths()

import tuicolors_cli
import tuicolors_setup
from tuicolors_apps import claude
from tuicolors_apps.claude import install as claude_install


class SetupUnitTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(scratch.cleanup)
        self.home = Path(scratch.name)

    # @proves s-y6k3jb
    # {#ut-m8r4cj}
    def test_app_inference_prefers_an_integration_then_the_parent_and_shell(self):
        with patch.dict(os.environ, {"CLAUDECODE": "1", "SHELL": "/bin/fish"},
                        clear=True), patch.object(tuicolors_cli, "process_app") as parent:
            with patch.dict(os.environ, {"CODEX_SESSION_ID": "codex-session"}):
                self.assertEqual(tuicolors_cli.current_app(), "codex")
            self.assertEqual(tuicolors_cli.current_app(), "claude")
            self.assertEqual(tuicolors_cli.configuration_app("claude"), "claude")
            os.environ.pop("CLAUDECODE")
            for shell in ("tcsh", "sh", "dash", "nu", "pwsh", "xonsh"):
                parent.return_value = shell
                self.assertEqual(tuicolors_cli.current_app(), shell)
                self.assertEqual(tuicolors_cli.configuration_app(shell), "*")
            parent.side_effect = OSError
            self.assertEqual(tuicolors_cli.current_app(), "fish")
            os.environ.pop("SHELL")
            self.assertEqual(tuicolors_cli.current_app(), "zsh")

    # @proves s-a9f3dp
    # {#ut-k8k6ty}
    def test_detection_uses_config_and_executables_in_the_selected_home(self):
        paths = (".codex", ".claude", ".zshrc", ".tcshrc", ".bashrc",
                 "config/fish")
        for relative in paths:
            path = self.home / relative
            if relative.endswith("rc"):
                path.touch()
            else:
                path.mkdir(parents=True)
        apps = ("bash", "claude", "codex", "fish", "tcsh", "zsh")
        env = {"XDG_CONFIG_HOME": str(self.home / "config"), "PATH": ""}
        found = list(tuicolors_setup.detected_apps(apps, self.home, env))
        self.assertEqual([module.__name__.split(".")[-1] for _, module in found],
                         list(apps))

    # @proves s-k9r4dw
    # @proves s-z9x7c2
    # @proves s-y8z5g4
    # @proves s-z7n5x4
    # {#ut-p6s9xd}
    def test_initialization_creates_defaults_and_preserves_custom_settings(self):
        registry = self.home / "config"
        state = self.home / "state"
        history = state / "tuicolors/theme-history.yml"
        history.parent.mkdir(parents=True)
        history.write_text("one_half_dark: 100\n")
        with patch.dict(os.environ, {"XDG_CONFIG_HOME": str(registry),
                                     "XDG_STATE_HOME": str(state)}):
            tuicolors_setup.initialize_profile(self.home)
            self.assertFalse(history.exists())
            self.assertEqual(history.with_suffix("").read_text(), "one_half_dark: 100\n")
            config = self.home / ".tuicolors"
            self.assertIn("include: default", config.read_text())
            themes = registry / "tuicolors" / "themes"
            installed = themes / "one_half_dark"
            self.assertTrue(installed.is_file())
            self.assertTrue((themes / "style_focus").is_file())
            visual = themes / "user_visual"
            wallpaper = themes / "wallpapers/user_visual/attention.png"
            self.assertFalse((themes / "wallpaper_blocked").exists())
            installed.write_text("# customized\n")
            config.write_text("# customized\n")
            visual.write_text("# custom visual theme\n")
            wallpaper.parent.mkdir(parents=True)
            wallpaper.write_bytes(b"custom wallpaper")
            tuicolors_setup.initialize_profile(self.home)
            self.assertEqual(installed.read_text(), "# customized\n")
            self.assertEqual(config.read_text(), "# customized\n")
            self.assertEqual(visual.read_text(), "# custom visual theme\n")
            self.assertEqual(wallpaper.read_bytes(), b"custom wallpaper")

    # @proves s-q8m3v6
    # @proves s-z7n5x4
    # {#ut-n5f4ck}
    def test_setup_refreshes_only_unchanged_pre_palette_themes(self):
        bundle = self.home / "bundle"
        registry = self.home / "config/tuicolors/themes"
        bundle.mkdir()
        registry.mkdir(parents=True)
        before = "theme:\n  lighter:\n    colors: {bg: white, font: black}\n"
        after = before + "    palette: {red: {bg: white, font: red}}\n"
        adjusted = before.replace("bg: white", "bg: beige")
        custom_palette = after.replace("font: red", "font: brown")
        (registry / "unbundled").write_text(before)
        (self.home / "external.yml").write_text(before)
        (registry / "linked").symlink_to(self.home / "external.yml")
        for name, installed in (("unchanged", "# previous release\n" + before),
                                ("adjusted", adjusted),
                                ("custom_palette", custom_palette),
                                ("invalid", "theme: [\n")):
            (registry / f"{name}").write_text(installed)
        for name in ("unchanged", "adjusted", "custom_palette", "invalid", "linked"):
            (bundle / f"{name}").write_text(after)
        with patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.home / "config"),
                                     "XDG_STATE_HOME": str(self.home / "state")}), patch.object(
                tuicolors_setup, "THEME_PACKS", (bundle,)):
            tuicolors_setup.initialize_profile(self.home)
        self.assertEqual(yaml.safe_load((registry / "unchanged").read_text()),
                         yaml.safe_load(after))
        self.assertEqual((registry / "adjusted").read_text(), adjusted)
        self.assertEqual((registry / "custom_palette").read_text(), custom_palette)
        self.assertEqual((registry / "invalid").read_text(), "theme: [\n")
        self.assertTrue((registry / "linked").is_symlink())
        self.assertEqual((registry / "unbundled").read_text(), before)
        self.assertEqual((self.home / "external.yml").read_text(), before)

    # @proves s-e8r4nk
    # @proves s-o6j8wr
    # @proves s-b9p6dv
    # @proves s-f5x9rv
    # @proves s-k8v2zr
    # {#ut-n2v5mc}
    def test_menu_resolves_choices_and_never_prompts_without_an_interactive_terminal(self):
        detected = [("Claude Code", claude), ("Codex", object())]
        with patch.object(sys.stdin, "isatty", return_value=False), patch(
            "builtins.input", return_value="n"
        ) as ask:
            self.assertEqual(tuicolors_setup.select_integrations(detected), [])
            ask.assert_not_called()
        with patch.object(sys.stdin, "isatty", return_value=True), patch.object(
            sys.stdout, "isatty", return_value=True
        ):
            for answers, expected in ((["A"], detected), (["s", "", "N"], detected[:1]),
                                      (["n"], []), (["s", "y", EOFError()], [])):
                with self.subTest(answers=answers), patch("builtins.input", side_effect=answers) as ask:
                    self.assertEqual(tuicolors_setup.select_integrations(detected), expected)
                    self.assertIn("[A]ll / [s]elected / [n]one", ask.call_args_list[0].args[0])
                    if answers[0] == "s":
                        self.assertTrue(all("[Y]es / [n]o" in call.args[0]
                                            for call in ask.call_args_list[1:]))
            with patch("builtins.input", return_value="n") as ask:
                self.assertEqual(tuicolors_setup.select_integrations([]), [])
                ask.assert_not_called()

    # @proves s-h3f6wb
    # {#ut-k2m8tx}
    def test_configure_replaces_only_owned_command_entries(self):
        settings = self.home / "settings.json"
        original = {"hooks": {
            "Stop": [{"matcher": "", "hooks": [{"type": "command", "command": "date"}]}],
        }}
        settings.write_text(json.dumps(original))
        executable = self.home / "tuicolors"
        with patch.dict(os.environ, clear=True):
            claude.configure(executable, install=True, home=self.home)
            installed = json.loads(settings.read_text())
            self.assertEqual(installed["hooks"]["Stop"][0], original["hooks"]["Stop"][0])
            self.assertEqual(installed["hooks"]["Stop"][1]["hooks"][0]["command"],
                             f"{executable} hook claude")
            claude.configure(executable, install=False, home=self.home)
        self.assertEqual(json.loads(settings.read_text()), original)

    # @proves s-x8c6jm
    # @proves s-x4y9cw
    # @proves s-v7q3fp
    # {#ut-r8n5qb}
    def test_hook_state_changes_are_keyed_by_cwd_and_session_without_output(self):
        for event, state in (
            ("UserPromptSubmit", "working"), ("PermissionRequest", "blocked"),
            ("PostToolUse", "working"), ("PostToolUseFailure", "working"),
            ("Stop", "completed"), ("SessionEnd", None),
        ):
            payload = {"hook_event_name": event, "session_id": "id",
                       "cwd": str(self.home)}
            with (
                self.subTest(event=event),
                patch.object(claude_install.json, "load", return_value=payload),
                patch.object(claude_install, "session_record", return_value={}),
                patch.object(claude_install, "hook_reason", return_value="Reason"),
                patch.object(claude_install, "set_state") as report,
                patch("builtins.print") as output,
            ):
                claude.hook()
                expected = (state, "Reason") if state is not None else (None,)
                report.assert_called_once_with(
                    self.home.resolve(), "claude", "id", *expected,
                )
                output.assert_not_called()

    # @proves s-g5f8jt
    # @proves s-w8b4ad
    # {#ut-d8q4mf}
    def test_hook_reasons_keep_the_prompt_through_permission_checks(self):
        prompt = "Explain this\n" + "x" * 200
        excerpt = prompt[:120]
        permission = f"Permission requested for Read\n{excerpt}"
        expectations = (
            ("UserPromptSubmit", {"prompt": prompt}, {}, excerpt),
            ("PermissionRequest", {"tool_name": "Read"},
             {"state": "working", "reason": excerpt}, permission),
            ("PostToolUse", {}, {"state": "blocked", "reason": permission},
             excerpt),
            ("PostToolUseFailure", {}, {"state": "working", "reason": excerpt},
             excerpt),
            ("Stop", {}, {"state": "blocked", "reason": permission}, excerpt),
            ("PostToolUseFailure", {}, {}, "Tool use failed"),
        )
        for event, payload, previous, reason in expectations:
            with self.subTest(event=event):
                self.assertEqual(
                    claude_install.hook_reason(payload, event, previous), reason,
                )


class SetupTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(scratch.cleanup)
        self.home = Path(scratch.name)
        (self.home / ".git").mkdir()
        (self.home / "sitecustomize.py").write_text(
            "from pathlib import Path\n"
            "import os\n"
            "from tuicolors_bootstrap import add_module_paths\n"
            "add_module_paths()\n"
            "import tuicolors_config\n"
            "import tuicolors_state\n"
            "sources = tuicolors_config.config_sources\n"
            "def fixture_sources(*args, **kwargs):\n"
            "    return [path for path in sources(*args, **kwargs)"
            " if path.is_relative_to(Path.home())]\n"
            "tuicolors_config.config_sources = fixture_sources\n"
            "tuicolors_state._resolve_owner_pid = lambda app, record: os.getppid()\n"
        )
        self.bin = self.home / "path"
        self.bin.mkdir()
        self.project = self.home / "project"
        self.project.mkdir()
        self.codex_home = self.home / "codex-config"
        self.claude_home = self.home / "claude-config"
        self.env = {
            "PATH": str(self.bin),
            "HOME": str(self.home),
            "PYTHONPATH": os.pathsep.join((str(self.home), str(ROOT / "bin"))),
            "XDG_CONFIG_HOME": str(self.home / "config"),
            "XDG_STATE_HOME": str(self.home / "state"),
            "CODEX_HOME": str(self.codex_home),
            "CLAUDE_CONFIG_DIR": str(self.claude_home),
        }

    def cli(self, *args, input=None):
        result = subprocess.run(
            (*CLI, *args), input=input, capture_output=True, text=True,
            cwd=self.project, env=self.env, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def wizard(self, *answers):
        peer, terminal = os.openpty()
        try:
            with subprocess.Popen(
                (*CLI, "setup"), cwd=self.project, env=self.env,
                stdin=terminal, stdout=terminal, stderr=terminal,
            ) as child:
                os.close(terminal)
                terminal = None
                try:
                    for answer in answers:
                        os.write(peer, answer)
                    output = bytearray()
                    deadline = time.monotonic() + 15
                    while select.select([peer], [], [], max(0, deadline - time.monotonic()))[0]:
                        try:
                            chunk = os.read(peer, 65536)
                        except OSError as exc:
                            if exc.errno != errno.EIO:
                                raise
                            break
                        if not chunk:
                            break
                        output.extend(chunk)
                    self.assertEqual(child.wait(timeout=2), 0, output.decode())
                    return output.decode()
                finally:
                    if child.poll() is None:
                        child.kill()
        finally:
            if terminal is not None:
                os.close(terminal)
            os.close(peer)

    def agent_configs(self):
        self.codex_home.mkdir()
        self.claude_home.mkdir()

    # @proves s-e8r4nk
    # @proves s-a9f3dp
    # @proves s-b9p6dv
    # @proves s-f5x9rv
    # {#it-gz8n4t}
    def test_selected_offers_detected_apps_and_default_yes(self):
        self.agent_configs()
        prompts = self.wizard(b"S\n\nn\n")
        self.assertIn("[A]ll / [s]elected / [n]one", prompts)
        self.assertIn("Claude Code", prompts)
        self.assertIn("Codex", prompts)
        self.assertEqual(prompts.count("[Y]es / [n]o"), 2)
        claude_first = prompts.index("Install app support for Claude Code") < prompts.index(
            "Install app support for Codex"
        )
        self.assertEqual((self.claude_home / "settings.json").is_file(), claude_first)
        self.assertEqual((self.codex_home / "hooks.json").is_file(), not claude_first)
        for name in (".zshrc", ".bashrc", ".tcshrc"):
            self.assertFalse((self.home / name).exists(), name)

    # @proves s-a9f3dp
    # @proves s-o6j8wr
    # @proves s-f7z3wk
    # {#it-z9m4xb}
    def test_all_installs_app_settings_and_detected_shell(self):
        self.agent_configs()
        runtime = self.home / "zsh-config"
        runtime.mkdir()
        self.env["ZDOTDIR"] = str(runtime)
        dotfile = runtime / ".zshrc"
        dotfile.write_text("alias sample=ls\n")
        prompts = self.wizard(b"A\n")
        self.assertNotIn("[Y]es / [n]o", prompts)
        self.assertTrue((self.claude_home / "settings.json").exists())
        self.assertTrue((self.codex_home / "hooks.json").exists())
        self.assertTrue((self.home / "config/tuicolors/themes/app_codex").is_file())
        settings = yaml.safe_load((self.home / ".tuicolors").read_text())
        self.assertIn({"include": "app_codex"}, settings["rules"])
        self.assertIn("tuicolors zsh integration", dotfile.read_text())
        self.assertIn("alias sample=ls", dotfile.read_text())

    # @proves s-a9f3dp
    # {#it-d2n9hc}
    def test_startup_files_and_executables_suggest_shells_and_apps(self):
        (self.home / ".bashrc").touch()
        (self.home / ".tcshrc").touch()
        (self.home / "config" / "fish").mkdir(parents=True)
        program = self.bin / "claude"
        program.touch(mode=0o700)
        prompts = self.wizard(b"n\n")
        for app in ("bash", "tcsh", "fish", "Claude Code"):
            self.assertIn(app, prompts)
        self.assertNotIn("Codex", prompts)

    # @proves s-k8v2zr
    # @proves s-k9r4dw
    # @proves s-z9x7c2
    # @proves s-y8z5g4
    # @proves s-z7n5x4
    # {#it-f5g2jk}
    def test_noninteractive_and_none_seed_base_without_installing_hooks(self):
        self.agent_configs()
        result = self.cli("setup", input="A\n")
        self.assertNotIn("[A]ll", result.stdout)
        config = self.home / ".tuicolors"
        self.assertIn("include: default", config.read_text())
        themes = self.home / "config" / "tuicolors" / "themes"
        self.assertTrue((themes / "one_half_dark").is_file())
        custom_config = "# local settings\n"
        custom_theme = "theme:\n  description: Custom\n"
        config.write_text(custom_config)
        (themes / "one_half_dark").write_text(custom_theme)
        self.wizard(b"n\n")
        self.assertEqual(config.read_text(), custom_config)
        self.assertEqual((themes / "one_half_dark").read_text(), custom_theme)
        self.assertFalse((self.claude_home / "settings.json").exists())
        self.assertFalse((self.codex_home / "hooks.json").exists())

    # @proves s-k8v2zr
    # {#it-r7m5px}
    def test_undetected_and_eof_honor_no_changes(self):
        self.assertNotIn("[A]ll", self.wizard())
        self.agent_configs()
        self.wizard(b"s\ny\n\x04")
        self.assertFalse((self.claude_home / "settings.json").exists())
        self.assertFalse((self.codex_home / "hooks.json").exists())

    # @proves s-p4f6kc
    # @proves s-t8z4mc
    # {#it-k6br2k}
    def test_color_targets_current_agent_or_shell(self):
        self.env["PATH"] = f"{self.env['PATH']}:/usr/bin:/bin"
        result = subprocess.run(
            ("/bin/sh", "-c", '"$@"; exit $? ', "shell", *CLI,
             "set", "color", "blue"),
            cwd=self.project, env=self.env, text=True, capture_output=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        config = self.project / ".tuicolors"
        self.assertIn("app(*)", config.read_text())
        self.env["CLAUDECODE"] = "1"
        self.cli("set", "color", "green")
        self.assertIn("app(claude)", config.read_text())
        self.cli("set", "app(tcsh).colors.bg", "red")
        self.assertIn("app(tcsh)", config.read_text())

    # @proves s-h3f6wb
    # @proves s-tc0160
    # {#it-d7sw9w}
    def test_claude_hook_install_and_remove_preserve_other_settings(self):
        self.claude_home.mkdir()
        settings = self.claude_home / "settings.json"
        mine = {"type": "command", "command": "printf unrelated"}
        original = {
            "permissions": {"allow": ["Read"]},
            "hooks": {"PostToolUse": [{"matcher": "Read", "hooks": [mine]}]},
        }
        settings.write_text(json.dumps(original))
        binary = self.home / "stable bin" / "tuicolors"
        self.env["TUICOLORS_EXECUTABLE"] = str(binary)
        self.cli("install", "claude")
        installed = json.loads(settings.read_text())
        self.cli("install", "claude")
        self.assertEqual(json.loads(settings.read_text()), installed)
        self.assertIn(original["hooks"]["PostToolUse"][0], installed["hooks"]["PostToolUse"])
        self.assertEqual(
            installed["hooks"]["Stop"][0]["hooks"][0]["command"],
            f"'{binary}' hook claude",
        )
        self.cli("uninstall", "claude")
        self.assertEqual(json.loads(settings.read_text()), original)

    # @proves s-x8c6jm
    # @proves s-x4y9cw
    # @proves s-v7q3fp
    # @proves s-g5f8jt
    # @proves s-w8b4ad
    # {#it-e9p4vj}
    def test_claude_hook_reports_lifecycle_without_agent_output(self):
        for event, state in (
            ("UserPromptSubmit", "working"),
            ("PermissionRequest", "blocked"),
            ("PostToolUse", "working"),
            ("PermissionRequest", "blocked"),
            ("PostToolUseFailure", "working"),
            ("Stop", "completed"),
            ("SessionEnd", None),
        ):
            with self.subTest(event=event):
                payload = {
                    "hook_event_name": event,
                    "session_id": "conversation",
                    "cwd": str(self.home),
                }
                if event == "UserPromptSubmit":
                    payload["prompt"] = "Inspect the integration"
                response = self.cli("hook", "claude", input=json.dumps(payload))
                self.assertEqual(response.stdout, "")
                document = yaml.safe_load(
                    (self.home / ".tuicolors-state").read_text(),
                )
                self.assertFalse((self.project / ".tuicolors-state").exists())
                sessions = document["states"].get("app(claude)", {})
                if state is None:
                    self.assertNotIn("conversation", sessions)
                else:
                    record = sessions["conversation"]
                    self.assertEqual(record["state"], state)
                    self.assertEqual(record["pid"], os.getpid())
                    if state == "blocked":
                        self.assertEqual(record["reason"],
                                         "Permission requested\nInspect the integration")
                    else:
                        self.assertEqual(record["reason"], "Inspect the integration")
