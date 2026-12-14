import importlib.machinery
import importlib.util
import contextlib
import hashlib
import io
import json
import os
import pathlib
import sys
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bin"))
loader = importlib.machinery.SourceFileLoader("tuicolors_cli", str(ROOT / "bin" / "tuicolors"))
spec = importlib.util.spec_from_loader(loader.name, loader)
tuicolors = importlib.util.module_from_spec(spec)
loader.exec_module(tuicolors)
from tuicolors_colors import directory_color, parse_color, resolve_color, state_color, state_frame
from tuicolors_platforms import macos_ghostty


class TuicolorsV2Tests(unittest.TestCase):
    def setUp(self):
        (ROOT / "tmp").mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.root = pathlib.Path(self.temp.name)
        (self.root / ".git").mkdir()
        self.old_config = os.environ.get("XDG_CONFIG_HOME")
        os.environ["XDG_CONFIG_HOME"] = str(self.root / "config")
        self.directory = self.root / "project with spaces"
        self.directory.mkdir()

    def tearDown(self):
        if self.old_config is None:
            os.environ.pop("XDG_CONFIG_HOME", None)
        else:
            os.environ["XDG_CONFIG_HOME"] = self.old_config
        os.environ.pop("TUICOLORS_STATE_FILE", None)
        os.environ.pop("TUICOLORS_RUN_ID", None)
        self.temp.cleanup()

    def write_global_config(self, **values):
        path = pathlib.Path(os.environ["XDG_CONFIG_HOME"]) / "tuicolors" / "config"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(values))

    def test_file_is_adjacent_by_default_and_gitignored(self):
        (self.directory / ".git").mkdir()
        previous = pathlib.Path.cwd()
        os.chdir(self.directory)
        try:
            self.assertEqual(tuicolors.document_path(), self.directory / ".tuicolors")
            tuicolors.locked_update(tuicolors.document_path(), lambda doc: doc.__setitem__("color", "red"))
        finally:
            os.chdir(previous)
        self.assertIn(".tuicolors", (self.directory / ".gitignore").read_text())
        self.assertIn(".tuicolors.lock", (self.directory / ".gitignore").read_text())

    def test_central_storage_uses_safe_absolute_path(self):
        central = self.root / "central"
        self.write_global_config(perDirectory=False, centralizedDirectory=str(central))
        previous = pathlib.Path.cwd()
        os.chdir(self.directory)
        try:
            path = tuicolors.document_path()
        finally:
            os.chdir(previous)
        self.assertEqual(path.parent, central)
        safe_path = "".join(char if char.isascii() and (char.isalnum() or char in "._-") else "-" for char in str(self.directory))
        suffix = hashlib.sha256(str(self.directory).encode()).hexdigest()[:8]
        self.assertEqual(path.name, "settings-" + safe_path + "-" + suffix + ".yml")

    def test_hook_writes_shared_state_without_wrapper_environment(self):
        path = self.directory / ".tuicolors"
        previous = pathlib.Path.cwd()
        os.chdir(self.directory)
        try:
            tuicolors.hook({"hook_event_name": "UserPromptSubmit", "cwd": str(self.directory), "session_id": "native-session-a"})
        finally:
            os.chdir(previous)
        doc = tuicolors.read_document(path)
        self.assertEqual(doc["state"], "working")
        self.assertNotIn("state-native-session-a", doc)

    def test_hook_uses_event_cwd_when_hook_runs_from_another_directory(self):
        path = self.directory / ".tuicolors"
        tuicolors.set_directory_state(path, "working")
        tuicolors.hook({"hook_event_name": "Stop", "cwd": str(self.directory)})
        self.assertEqual(tuicolors.read_document(path)["state"], "completed")

    def test_stop_keeps_explicit_blocked_state(self):
        path = self.directory / ".tuicolors"
        os.environ["TUICOLORS_STATE_FILE"] = str(path)
        os.environ["TUICOLORS_RUN_ID"] = "wrapper-run"
        tuicolors.set_state(path, "wrapper-run", "blocked")
        tuicolors.hook({"hook_event_name": "PostToolUse"})
        tuicolors.hook({"hook_event_name": "Stop"})
        doc = tuicolors.read_document(path)
        self.assertEqual(doc["state"], "blocked")
        self.assertTrue(doc["blocked-until-prompt"])

    def test_next_prompt_clears_explicit_block(self):
        path = self.directory / ".tuicolors"
        os.environ["TUICOLORS_STATE_FILE"] = str(path)
        os.environ["TUICOLORS_RUN_ID"] = "wrapper-run"
        tuicolors.set_state(path, "wrapper-run", "blocked")
        tuicolors.hook({"hook_event_name": "UserPromptSubmit", "turn_id": "next-turn"})
        doc = tuicolors.read_document(path)
        self.assertEqual(doc["state"], "working")
        self.assertNotIn("blocked-until-prompt", doc)

    def test_completed_hook_only_changes_working_state(self):
        path = self.directory / ".tuicolors"
        for initial in ("blocked", "completed"):
            tuicolors.set_directory_state(path, initial)
            tuicolors.set_hook_state(path, "run", "completed", 100)
            self.assertEqual(tuicolors.read_document(path)["state"], initial)
        tuicolors.set_directory_state(path, "working")
        self.assertTrue(tuicolors.set_hook_state(path, "run", "completed", 200))
        self.assertEqual(tuicolors.read_document(path)["state"], "completed")

    def test_ghostty_adapter_writes_sequences_to_given_fd(self):
        read_fd, write_fd = os.pipe()
        try:
            macos_ghostty.set_background(write_fd, "#203050")
            macos_ghostty.set_background(write_fd, None)
            value = os.read(read_fd, 128)
        finally:
            os.close(read_fd)
            os.close(write_fd)
        self.assertEqual(value, bytes.fromhex("1b5d31313b233230333035301b5c1b5d3131311b5c"))

    def test_color_forms_and_state_defaults(self):
        self.assertEqual(parse_color("dark red"), "#301015")
        self.assertEqual(parse_color("dark gray"), "#404040")
        self.assertEqual(parse_color("(32, 48, 80)"), "#203050")
        self.assertEqual(
            resolve_color("very dark directory", "#503020"),
            resolve_color("dark directory", resolve_color("dark directory", "#503020")),
        )
        doc = {"color": "#503020", "color-blocked": ["#010203", "#040506"]}
        self.assertEqual(state_color(doc, "blocked", self.directory, 0), "#010203")
        self.assertEqual(state_color(doc, "blocked", self.directory, 1), "#040506")
        default_blocked = {"color": "#503020"}
        self.assertEqual(state_frame(default_blocked, "blocked", self.directory, 0), (resolve_color("dark directory", "#503020"), 0.5))
        self.assertEqual(state_frame(default_blocked, "blocked", self.directory, 1), (resolve_color("very dark directory", "#503020"), 0.5))
        self.assertEqual(state_frame(default_blocked, "working", self.directory), (resolve_color("very dark directory", "#503020"), None))
        self.assertEqual(state_frame(default_blocked, "completed", self.directory), (resolve_color("dark directory", "#503020"), None))
        self.assertEqual(tuicolors.normalize_expression("very dark directory"), "very dark directory")
        self.assertRegex(parse_color("random", allow_random=True), r"^#[0-9a-f]{6}$")

    def test_title_color_expressions_use_the_terminal_title(self):
        title_base = directory_color("Radical Things")
        doc = {"color-working": "dark title", "terminal-title": "Radical Things"}
        self.assertEqual(state_color(doc, "working", self.directory), resolve_color("dark title", directory_color(self.directory), "Radical Things"))
        self.assertEqual(state_frame(doc, "working", self.directory), (resolve_color("dark title", directory_color(self.directory), "Radical Things"), None))
        self.assertEqual(resolve_color("title", "#010203", "Radical Things"), title_base)
        self.assertEqual(resolve_color("dark title", "#010203", None), resolve_color("dark directory", "#010203"))
        self.assertEqual(tuicolors.normalize_expression("dark title"), "dark title")

    def test_out_of_order_hook_does_not_overwrite_newer_working_state(self):
        path = self.directory / ".tuicolors"
        tuicolors.set_hook_state(path, "run", "working", 200, turn_id="turn-2", new_turn=True)
        self.assertFalse(tuicolors.set_hook_state(path, "run", "completed", 100))
        self.assertEqual(tuicolors.read_document(path)["state"], "working")
        tuicolors.renew_heartbeat(path, "run")
        self.assertEqual(tuicolors.read_document(path)["state"], "working")

    def test_stop_from_previous_codex_turn_does_not_complete_queued_prompt(self):
        path = self.directory / ".tuicolors"
        os.environ["TUICOLORS_STATE_FILE"] = str(path)
        os.environ["TUICOLORS_RUN_ID"] = "run"
        tuicolors.hook({"hook_event_name": "UserPromptSubmit", "turn_id": "turn-1"})
        tuicolors.hook({"hook_event_name": "UserPromptSubmit", "turn_id": "turn-2"})
        tuicolors.hook({"hook_event_name": "Stop", "turn_id": "turn-1"})
        self.assertEqual(tuicolors.read_document(path)["state"], "working")
        tuicolors.hook({"hook_event_name": "Stop", "turn_id": "turn-2"})
        self.assertEqual(tuicolors.read_document(path)["state"], "completed")

    def test_title_response_parser_handles_st_and_sanitizes_controls(self):
        self.assertEqual(macos_ghostty._title_from_response(b"\033]lRadical\033\\"), "Radical")
        self.assertEqual(macos_ghostty._title_from_response(b"\033]lRad\x01ical\007"), "Radical")
        self.assertIsNone(macos_ghostty._title_from_response(b"\033]lpartial"))

    def test_sequence_durations_default_to_500ms_and_accept_overrides(self):
        doc = {"color-working": ["red", "blue", 1000, "green", 3000, "white"]}
        self.assertEqual(state_frame(doc, "working", self.directory, 0), ("#301015", 0.5))
        self.assertEqual(state_frame(doc, "working", self.directory, 1), ("#0b3264", 1.0))
        self.assertEqual(state_frame(doc, "working", self.directory, 2), ("#102914", 3.0))
        self.assertEqual(state_frame(doc, "working", self.directory, 3), ("#ffffff", 0.5))

    def test_cli_parses_comma_sequences_without_splitting_rgb_tuples(self):
        sequence = tuicolors.parse_color_sequence(
            ["bright directory, 1000ms, dark directory, 500ms, #00ff00, (12,34,56)"]
        )
        self.assertEqual(
            sequence,
            ["bright directory", 1000.0, "dark directory", 500.0, "#00ff00", "#0c2238"],
        )

    def test_set_alias_targets_every_state_and_clear_restores_defaults(self):
        path = self.directory / ".tuicolors"
        os.environ["TUICOLORS_STATE_FILE"] = str(path)
        tuicolors.locked_update(path, lambda doc: doc.__setitem__("color", "#203050"))
        self.assertEqual(tuicolors.main(["set", "blue"]), 0)
        doc = tuicolors.read_document(path)
        self.assertEqual(doc["color-working"], "#0b3264")
        self.assertEqual(doc["color-blocked"], "#0b3264")
        self.assertEqual(doc["color-completed"], "#0b3264")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(tuicolors.main(["clear"]), 0)
        self.assertIn("Cleared state colors", output.getvalue())
        doc = tuicolors.read_document(path)
        self.assertEqual(doc["color"], "#203050")
        self.assertNotIn("color-working", doc)
        self.assertNotIn("color-blocked", doc)
        self.assertNotIn("color-completed", doc)

    def test_state_specific_and_base_commands_are_independent(self):
        path = self.directory / ".tuicolors"
        os.environ["TUICOLORS_STATE_FILE"] = str(path)
        self.assertEqual(tuicolors.main(["working", "dark", "red"]), 0)
        self.assertEqual(tuicolors.main(["base", "blue"]), 0)
        doc = tuicolors.read_document(path)
        self.assertEqual(doc["color-working"], "#301015")
        self.assertEqual(doc["color"], "#0b3264")
        self.assertEqual(tuicolors.main(["base", "clear"]), 0)
        doc = tuicolors.read_document(path)
        self.assertNotIn("color", doc)
        self.assertEqual(doc["color-working"], "#301015")

    def test_reset_removes_own_run_keys_only(self):
        path = self.directory / ".tuicolors"
        tuicolors.set_state(path, "one", "working")
        tuicolors.set_state(path, "two", "blocked")
        tuicolors.remove_run(path, "one")
        doc = tuicolors.read_document(path)
        self.assertNotIn("state-one", doc)
        self.assertEqual(doc["state-two"], "blocked")


if __name__ == "__main__":
    unittest.main()
