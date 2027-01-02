import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import yaml

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "bin"))

from tuicolors_bootstrap import add_module_paths

add_module_paths()

from tuicolors_apps import codex, zsh
from tuicolors_apps.codex import install as codex_install
from tuicolors_config import Config
import tuicolors_setup as app_setup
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
            "blocked": ["$state(completed).colors.bg", "$state(working).colors.bg"],
        })
        self.assertEqual(codex.color_preset("green", channel="font"), {
            "working": "green", "completed": "0.8 * green",
            "blocked": ["$state(completed).colors.font",
                        "$state(working).colors.font"],
        })

    # @proves s-q5p4zk
    # {#ut-c7q3eu}
    def test_codex_migration_removes_generated_inline_defaults(self):
        old = {
            channel: [f"$state({state}).colors.{channel}"
                      for state in ("working", "completed")]
            for channel in ("bg", "font")
        }
        separate = [{"state(blocked)": {"colors": {channel: frames}}}
                    for channel, frames in old.items()]
        earlier = {"state(working)": {"colors": {"bg": "teal"}}}
        later = {"state(blocked)": {"colors": {"font": "pink"}}}
        default = {"state(blocked)": ["$state(completed)", "$state(working)"]}
        for generated in (separate, separate[::-1],
                          [{"state(blocked)": {"colors": old}}],
                          [{"state(blocked)": ["$state(working)",
                                              "$state(completed)"]}], [default]):
            with self.subTest(generated=generated):
                rows = [earlier, *generated, later]
                document = [
                    {"app(codex)": rows},
                    {"dir(*)": {"app(codex)": rows}},
                    {"dir(project)": {"app(codex)": generated}},
                ]
                self.assertEqual(codex.migrate_defaults(document), [
                    {"app(codex)": [earlier, later]},
                    {"dir(*)": {"app(codex)": [earlier, later]}},
                    document[-1],
                ])

    # @proves s-t6r4kc
    # @proves s-h3m7vp
    # @proves s-j2r7vk
    # @proves s-tc0185
    # @proves s-r9c7ms
    # {#ut-c3q8ah}
    def test_codex_default_preserves_custom_channel_rules(self):
        custom = {"state(blocked)": {"colors": {"bg": "teal"}}}
        include = {"include": "app(codex)"}
        legacy = {"include": "app_codex"}
        document = [{"include": "theme(default)"}, {"app(codex)": [custom]}, {"app(zsh)": []}]
        aliases = [
            {"state(launched)": "$state(completed)"},
            {"state(launched*)": "$state(completed*)"},
        ]
        manually_positioned = [*document[:1], include, *document[1:]]
        legacy_positioned = [*document[:1], legacy, *document[1:]]
        for current, expected in (
            ({}, include), (document, [include, *document]),
            ([*aliases, *document], [*aliases, include, *document]),
            (manually_positioned, manually_positioned),
            ([include, *manually_positioned], manually_positioned),
            (legacy_positioned, manually_positioned),
            ([include, *legacy_positioned], manually_positioned),
            ([legacy, *manually_positioned], manually_positioned),
        ):
            self.assertEqual(app_setup.app_theme_defaults(current, codex, "codex"), expected)

    # @proves s-v5d7kn
    # @proves s-m3k8yd
    # @proves s-j6t8ra
    # {#ut-a3c6yk}
    def test_codex_includes_its_packaged_theme_and_leaves_personal_files(self):
        registry = self.home / "tuicolors" / "themes" / "app_codex"
        config = self.home / ".tuicolors"
        executable = self.home / "tuicolors"
        plain = SimpleNamespace(configure=Mock())

        def check_reference(directory, edit):
            self.assertFalse(registry.exists())
            self.assertEqual(directory, self.home.resolve())
            self.assertEqual(edit({}), {"include": "app(codex)"})

        with patch.dict("os.environ", {
            "HOME": str(self.home), "XDG_CONFIG_HOME": str(self.home), "CODEX_HOME": str(self.home),
        }), patch(
            "tuicolors_config.config_sources", return_value=[config],
        ):
            app_setup.configure_app(plain, executable, install=True)
            plain.configure.assert_called_once_with(executable, install=True)
            self.assertFalse(config.exists())
            with patch.object(app_setup, "update_config", side_effect=check_reference):
                app_setup.configure_app(codex, executable, install=True)
            registry.parent.mkdir(parents=True)
            custom = "theme:\n  description: Personal Codex rules\n"
            registry.write_text(custom, encoding="utf-8")
            app_setup.configure_app(codex, executable, install=True)
        self.assertEqual(registry.read_text(encoding="utf-8"), custom)
        document = yaml.safe_load(config.read_text(encoding="utf-8"))
        self.assertEqual(document["rules"][2:4],
                         [{"include": "app(codex)"}, {"include": "theme(default)"}])

    # @proves s-c4k8ve
    # @proves s-p3n8kr
    # {#ut-b9f3sz}
    def test_codex_reset_restores_its_packaged_include_with_owned_hooks(self):
        registry = self.home / "tuicolors" / "themes" / "app_codex"
        package = self.home / "builder"
        package.mkdir()
        (package / "theme").write_text("theme: {description: Builder}\n")
        builder = SimpleNamespace(__file__=str(package / "__init__.py"))
        hooks = self.home / "hooks.json"
        hooks.write_text(json.dumps({"hooks": {"Stop": [
            {"hooks": [{"command": "tuicolors hook"}]},
        ]}}), encoding="utf-8")
        environ = {"HOME": str(self.home), "XDG_CONFIG_HOME": str(self.home),
                   "CODEX_HOME": str(self.home)}
        with patch.dict("os.environ", environ):
            self.assertFalse(registry.exists())
            self.assertEqual(app_setup.restore_app_defaults({}, {}, codex), {"include": "app(codex)"})
            self.assertFalse(registry.exists())
            self.assertEqual(app_setup.restore_app_defaults({}, {}, builder), {})
            for previous in ("app_builder", "app(builder)"):
                self.assertEqual(
                    app_setup.restore_app_defaults({}, {"include": previous}, builder),
                    {"include": "app(builder)"},
                )
            self.assertFalse(registry.with_name("app_builder").exists())

    # @proves s-q6w4mt
    # @proves s-n8p3sw
    # @proves s-k5d2tx
    # @proves s-x7z1wr
    # @proves s-g6f9jp
    # @proves s-y8z5qm
    # @proves s-m9a7hj
    # @proves s-f7m2kq
    # {#ut-c7h5mv}
    def test_bundled_codex_theme_applies_active_variants_and_activity_cues(self):
        config = self.home / ".tuicolors"
        config.write_text(yaml.safe_dump([
            {"include": "app(codex)"},
            {"theme": {"lighter": {"colors": {"bg": "#778899", "font": "#000011"},
                                   "cursor": {"shape": "bar"}},
                       "darker": {"colors": {"bg": "#112233", "font": "#ffffff"}}}},
        ]), encoding="utf-8")
        with patch.dict("os.environ", {"HOME": str(self.home), "XDG_CONFIG_HOME": str(self.home)}), patch(
            "tuicolors_config.config_sources", return_value=[config],
        ):
            app = Config(self.home, home=self.home).for_app("codex")
            config.write_text("include: app_codex\n", encoding="utf-8")
            default_app = Config(self.home, home=self.home).for_app("codex")
        self.assertEqual(default_app.color("completed", fallback=False), [("black", None)])
        self.assertEqual(app.color("completed-test", fallback=False), [("#112233", None)])
        self.assertEqual(app.color("working-test", fallback=False), [("#778899", None)])
        alternating = [("#778899", 0.5), ("#112233", 0.5)]
        self.assertEqual(app.color("blocked-test", fallback=False), alternating)
        self.assertEqual(app.color("blocked-interacted", fallback=False), [("#778899", None)])
        self.assertEqual(app.color("blocked-interacted", channel="font", fallback=False), [("#000011", None)])
        visuals = app.visuals("blocked-interacted", fallback=False)
        self.assertEqual(visuals["cursor.shape"], "bar")
        self.assertEqual(visuals["cursor.colors.bg"], [("red", 0.5), ("white", 0.5)])
        self.assertEqual(app.idle_timeouts_for("blocked-interacted", fallback=False), (60.0,))
        self.assertEqual(app.color("blocked-interacted-idle", fallback=False), alternating)

    # @proves s-h3f6wb
    # {#ut-c6r5fa}
    def test_codex_configure_only_edits_owned_groups(self):
        path = self.home / "hooks.json"
        user_hook = {"matcher": "startup", "hooks": [{"command": "date"}]}
        original = {"hooks": {"SessionStart": [user_hook]}, "user_setting": True}
        path.write_text(json.dumps(original), encoding="utf-8")
        executable = self.home / "stable path" / "tuicolors"
        with patch.dict("os.environ", {}, clear=True), patch("sys.stdout", new_callable=io.StringIO):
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
    # @proves s-k2m7fv
    # @proves s-tc0180
    # @proves s-tc0181
    # @proves s-tc0182
    # @proves s-c2j9pn
    # @proves s-x9h4nr
    # {#ut-c9w7bs}
    def test_codex_hook_routes_each_event_with_the_payload_context(self):
        prompt = "Check the integration " * 12
        excerpt = prompt[:120]
        states = {
            "SessionStart": (None, None, {}),
            "UserPromptSubmit": ("working", excerpt, {}),
            "Stop": ("completed", excerpt, {"reason": excerpt}),
            "Interrupt": ("completed", "Turn interrupted", {}),
            "SessionEnd": (None, None, {}),
        }
        for event, (state, reason, previous) in states.items():
            payload = {"hook_event_name": event, "session_id": "specific-session",
                       "cwd": str(self.home)}
            if event == "UserPromptSubmit":
                payload["prompt"] = prompt
            with self.subTest(event=event), patch(
                "sys.stdin", io.StringIO(json.dumps(payload)),
            ), patch("sys.stdout", new_callable=io.StringIO) as output, patch.object(
                codex_install, "set_state",
            ) as report, patch.object(
                codex_install, "session_record",
                return_value=previous,
            ):
                codex.hook()
                if event == "SessionStart":
                    context = json.loads(output.getvalue())["hookSpecificOutput"]
                    self.assertEqual(context["hookEventName"], event)
                    self.assertIn(
                        "--app codex --session specific-session blocked REASON",
                        context["additionalContext"],
                    )
                    self.assertIn("Replace REASON", context["additionalContext"])
                    report.assert_not_called()
                elif event == "SessionEnd":
                    report.assert_called_once_with(
                        self.home.resolve(), "codex", "specific-session", None,
                    )
                else:
                    report.assert_called_once_with(
                        self.home.resolve(), "codex", "specific-session", state,
                        reason,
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
