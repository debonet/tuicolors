import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "bin"))

from tuicolors_bootstrap import add_module_paths

add_module_paths()

from tuicolors_apps import codex, zsh
from tuicolors_shell import configure_startup


class AppIntegrationEvidenceTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(scratch.cleanup)
        self.home = Path(scratch.name)

    # @proves s-tc0171
    # @proves s-tc0172
    # @proves s-tc0173
    # @proves s-tc0174
    # @proves s-tc0175
    # @proves s-tc0176
    # @proves s-tc0177
    # {#ut-z8c2xv}
    def test_zsh_preset_encodes_both_channel_rules(self):
        self.assertEqual(zsh.color_preset("blue"), {
            "working": ".25*blue", "completed": ".5*blue",
            "blocked": [".5*blue", ".5*red"],
        })
        self.assertEqual(zsh.color_preset("blue", channel="font"), {
            "working": "blue", "completed": "0.8 * blue", "error": "#ff6b6b",
            "blocked": ["blue", "#ff6b6b"],
        })

    # @proves s-tc0186
    # @proves s-tc0187
    # @proves s-g6m4xz
    # @proves s-tc0189
    # @proves s-tc0190
    # @proves s-s8v5kp
    # {#ut-c8p2fg}
    def test_codex_preset_uses_matching_channel_state_references(self):
        self.assertEqual(codex.color_preset("blue"), {
            "working": ".1*blue", "completed": ".2*blue",
            "blocked": ["$status(completed).colors.bg", "$status(working).colors.bg"],
        })
        self.assertEqual(codex.color_preset("green", channel="font"), {
            "working": "green", "completed": "0.8 * green",
            "blocked": ["$status(completed).colors.font",
                        "$status(working).colors.font"],
        })

    # @proves s-tc0184
    # @proves s-zp8fx3
    # {#ut-c7q3eu}
    def test_codex_migration_replaces_generated_pairs_in_place(self):
        old = {
            channel: [f"$status({state}).colors.{channel}"
                      for state in ("working", "completed")]
            for channel in ("bg", "font")
        }
        separate = [{"status(blocked)": {"colors": {channel: frames}}}
                    for channel, frames in old.items()]
        earlier = {"status(working)": {"colors": {"bg": "teal"}}}
        later = {"status(blocked)": {"colors": {"font": "pink"}}}
        default = {"status(blocked)": ["$status(completed)", "$status(working)"]}
        for generated in (separate, separate[::-1],
                          [{"status(blocked)": {"colors": old}}],
                          [{"status(blocked)": ["$status(working)",
                                               "$status(completed)"]}]):
            with self.subTest(generated=generated):
                rows = [earlier, *generated, later]
                self.assertEqual(codex.migrate_blocked_defaults(rows, default),
                                 [earlier, default, later])

    # @proves s-n7wq4m
    # @proves s-tc0185
    # {#ut-c3q8ah}
    def test_codex_default_preserves_custom_channel_rules(self):
        custom = {"status(blocked)": {"colors": {"bg": "teal"}}}
        default = {"status(blocked)": ["$status(completed)", "$status(working)"]}
        document = [{"app(codex)": [custom]}, {"app(zsh)": []}]
        after = [{"app(codex)": [default, custom]}, {"app(zsh)": []}]
        self.assertEqual(codex.add_defaults(document), after)
        self.assertEqual(codex.add_defaults(after), after)
        fresh = {"dir(*)": {"app(codex)": [default]}}
        self.assertEqual(codex.add_defaults({}), fresh)
        self.assertEqual(codex.add_defaults(fresh), fresh)
        canonical = {"dir(*)": {"app(codex)": [custom]}}
        self.assertEqual(codex.add_defaults(canonical), {
            "dir(*)": {"app(codex)": [default, custom]},
        })

    # @proves s-h3f6wb
    # {#ut-c6r5fa}
    def test_codex_configure_only_edits_owned_groups(self):
        path = self.home / "hooks.json"
        user_hook = {"matcher": "startup", "hooks": [{"command": "date"}]}
        original = {"hooks": {"SessionStart": [user_hook]}, "user_setting": True}
        path.write_text(json.dumps(original), encoding="utf-8")
        executable = self.home / "stable path" / "tuicolors"
        with patch.dict("os.environ", {}, clear=True), patch.object(
            codex, "install_defaults",
        ), patch("sys.stdout", new_callable=io.StringIO):
            codex.configure(executable, install=True, home=self.home)
            first = json.loads(path.read_text(encoding="utf-8"))
            hooks = first["hooks"]
            self.assertEqual(hooks["SessionStart"][0], user_hook)
            self.assertEqual(set(hooks), set(codex.EVENTS))
            self.assertIn("stable path", hooks["Stop"][0]["hooks"][0]["command"])
            codex.configure(executable, install=True, home=self.home)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), first)
            codex.configure(executable, install=False, home=self.home)
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), original)

    # @proves s-tc0178
    # @proves s-tc0179
    # @proves s-tc0180
    # @proves s-tc0181
    # @proves s-tc0182
    # {#ut-c9w7bs}
    def test_codex_hook_routes_each_event_with_the_payload_context(self):
        states = {
            "SessionStart": None, "UserPromptSubmit": "working",
            "Stop": "completed", "Interrupt": "completed", "SessionEnd": None,
        }
        for event, state in states.items():
            payload = {"hook_event_name": event, "session_id": "specific-session",
                       "cwd": str(self.home)}
            with self.subTest(event=event), patch(
                "sys.stdin", io.StringIO(json.dumps(payload)),
            ), patch("sys.stdout", new_callable=io.StringIO) as output, patch.object(
                codex, "set_state",
            ) as report:
                codex.hook()
                if event == "SessionStart":
                    context = json.loads(output.getvalue())["hookSpecificOutput"]
                    self.assertEqual(context["hookEventName"], event)
                    self.assertIn("--app codex --session specific-session blocked",
                                  context["additionalContext"])
                    report.assert_not_called()
                else:
                    report.assert_called_once_with(
                        self.home.resolve(), "codex", "specific-session", state,
                        keep_blocked=event in {"Stop", "Interrupt"},
                    )

    # @proves s-h3f6wb
    # {#ut-s5n6pc}
    def test_shell_configure_keeps_other_owned_and_user_startup_lines(self):
        startup = self.home / ".bashrc"
        custom = "echo welcome\n# other marker # tuicolors zsh integration\n"
        startup.write_text(custom, encoding="utf-8")
        executable = self.home / "stable path" / "tuicolors"
        with patch.dict("os.environ", {}, clear=True), patch(
            "sys.stdout", new_callable=io.StringIO,
        ):
            configure_startup("bash", executable, install=True, active=(startup,))
            first = startup.read_text(encoding="utf-8")
            self.assertTrue(first.startswith(custom))
            self.assertIn("_shell-path bash", first)
            configure_startup("bash", executable, install=True, active=(startup,))
            self.assertEqual(startup.read_text(encoding="utf-8"), first)
            configure_startup("bash", executable, install=False, active=(startup,))
        self.assertEqual(startup.read_text(encoding="utf-8"), custom)
