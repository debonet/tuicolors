import concurrent.futures
import hashlib
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import pty
import re
import select
import signal
import subprocess
import sys
import tempfile
import termios
import time
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "bin" / "tuicolors"
sys.path.insert(0, str(CLI.parent))
loader = importlib.machinery.SourceFileLoader("tuicolors_cli", str(CLI))
spec = importlib.util.spec_from_loader(loader.name, loader)
tuicolors = importlib.util.module_from_spec(spec)
loader.exec_module(tuicolors)
import tuicolors_colors as colors
from tuicolors_platforms import macos_ghostty


SESSION = "01a25b56-3e73-7871-8174-a30bf37895d0"
OTHER = "01a25b56-3e73-7871-8174-a30bf37895d1"


def background(color):
    return f"\x1b]11;{color}\x1b\\".encode()


class TuicolorsV2Tests(unittest.TestCase):
    def setUp(self):
        (ROOT / "tmp").mkdir(exist_ok=True)
        temporary = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.directory = self.root / "project with spaces"
        self.directory.mkdir()
        (self.directory / ".git").mkdir()
        self.path = self.directory / ".tuicolors"
        self.env = os.environ.copy()
        self.env.pop("CODEX_SESSION_ID", None)
        self.env.update(XDG_CONFIG_HOME=str(self.root / "config"), TERM_PROGRAM="ghostty")

    def configure(self, **values):
        path = Path(self.env["XDG_CONFIG_HOME"]) / "tuicolors" / "config"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(values), encoding="utf-8")

    def cli(self, *args, event=None, cwd=None, ok=True, session=None):
        env = self.env | ({"CODEX_SESSION_ID": session} if session else {})
        result = subprocess.run(
            [sys.executable, "-B", CLI, *args], cwd=cwd or self.directory, env=env,
            text=True, input=json.dumps(event) if event is not None else "",
            capture_output=True, timeout=10,
        )
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
        return result

    def hook(self, name, session, **kwargs):
        return self.cli("hook", event={
            "hook_event_name": name, "session_id": session, "cwd": str(self.directory),
        }, cwd=self.root, **kwargs)

    def read(self):
        return yaml.safe_load(self.path.read_text(encoding="utf-8"))

    def test_adjacent_settings_and_gitignore(self):
        target = self.directory / ".gitignore"
        target.write_text("# Existing rule\ncache/")
        self.cli("base", "red")
        self.cli("working", "blue")
        self.assertEqual(self.read(), {"color": "#301015", "color-working": "#0b3264"})
        self.assertEqual(target.read_text().splitlines(), [
            "# Existing rule", "cache/", ".tuicolors", ".tuicolors.lock", ".tuicolors.daemon-*.lock",
        ])

    def test_custom_adjacent_filename_and_gitignore_preference(self):
        self.configure(filename=".project-colors", addToGitignore=False)
        self.path = self.directory / ".project-colors"
        self.path.write_text("#203070\n")
        self.cli("state", "working", SESSION)
        self.assertEqual(self.read()["color"], "#203070")
        self.assertEqual(self.read()["working"], [SESSION])
        self.assertFalse((self.directory / ".gitignore").exists())

    def test_central_storage_uses_canonical_paths_and_distinguishes_collisions(self):
        central = self.root / "central"
        self.configure(perDirectory=False, centralizedDirectory=str(central))
        alias = self.root / "symlink"
        alias.symlink_to(self.directory)
        collision = self.root / "project-with-spaces"
        collision.mkdir()
        self.cli("state", "working", SESSION, cwd=alias)
        self.cli("blocked", OTHER, cwd=collision)
        for directory, state, session in (
            (self.directory, "working", SESSION), (collision, "blocked", OTHER),
        ):
            safe_path = re.sub(r"[^A-Za-z0-9._-]", "-", str(directory))
            suffix = hashlib.sha256(str(directory).encode()).hexdigest()[:8]
            path = central / f"settings-{safe_path}-{suffix}.yml"
            self.assertEqual(yaml.safe_load(path.read_text())[state], [session])
        self.assertEqual(len(list(central.glob("*.yml"))), 2)
        self.assertFalse(self.path.exists())

    def test_hook_events_use_event_cwd_and_keep_other_sessions(self):
        start = self.hook("SessionStart", SESSION)
        self.assertIn(SESSION, json.loads(start.stdout)["hookSpecificOutput"]["additionalContext"])
        self.assertFalse(self.path.exists())
        for session in (SESSION, OTHER, SESSION):
            self.assertEqual(self.hook("UserPromptSubmit", session).stdout, "")
        self.assertEqual(self.read()["working"], [SESSION, OTHER])
        self.cli("blocked", SESSION)
        self.hook("PermissionRequest", OTHER)
        self.hook("PostToolUse", SESSION)
        self.hook("Stop", SESSION)
        self.assertEqual(self.read(), {"working": [OTHER], "blocked": [SESSION]})
        self.assertEqual(tuicolors.selected_state(self.read()), "blocked")
        self.hook("UserPromptSubmit", SESSION)
        self.assertEqual(self.read(), {"working": [OTHER, SESSION], "blocked": []})
        self.assertEqual(tuicolors.selected_state(self.read()), "working")
        self.hook("Interrupt", OTHER)
        self.cli("state", "blocked", session=SESSION)
        self.hook("SessionEnd", SESSION)
        self.assertEqual(self.read(), {"working": [], "blocked": []})
        self.assertEqual(tuicolors.selected_state(self.read()), "completed")
        self.assertFalse((self.root / ".tuicolors").exists())

    def test_explicit_state_falls_back_to_codex_session_id(self):
        self.cli("state", "working", session=SESSION)
        self.cli("state", "blocked", session=SESSION)
        self.cli("state", "completed", session=SESSION)
        self.cli("blocked", "blue")
        self.assertEqual(self.read(), {"working": [], "blocked": [SESSION], "color-blocked": "#0b3264"})

    def test_concurrent_color_and_session_commands_preserve_all_updates(self):
        self.path.write_text(
            "defaults: &defaults {enabled: false}\n"
            "extension: {<<: *defaults, enabled: true}\n"
        )
        sessions = [f"native-session-{index}" for index in range(12)]
        commands = [("state", "working", session) for session in sessions]
        commands += [("working", "red"), ("blocked", "blue"), ("base", "green")]
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as workers:
            list(workers.map(lambda args: self.cli(*args), commands))
        document = self.read()
        self.assertCountEqual(document["working"], sessions)
        self.assertEqual(document["color-working"], "#301015")
        self.assertEqual(document["color-blocked"], "#0b3264")
        self.assertEqual(document["color"], "#102914")
        self.assertEqual(document["extension"], {"enabled": True})

    def test_color_forms_and_default_shades(self):
        self.assertEqual(colors.rgb(" Dark Red "), "#301015")
        self.assertEqual(colors.rgb("DARK gray"), "#404040")
        self.assertEqual(colors.rgb("#ABCDEF"), "#abcdef")
        self.assertEqual(colors.rgb("(32, 48, 80)"), "#203050")
        base = "#503020"
        dark = colors.resolve("dark directory", base)
        very_dark = colors.resolve("dark directory", dark)
        self.assertEqual(colors.resolve("very dark directory", base), very_dark)
        self.assertEqual(colors.resolve("very bright directory", base),
                         colors.resolve("bright directory", colors.resolve("bright directory", base)))
        self.assertEqual(colors.resolve("title", base, "Radical Things"), "#301015")
        self.assertEqual(colors.resolve("dark title", base), dark)

    def test_sequence_durations_and_rgb_tuples(self):
        frames = list(colors.sequence_frames(["red", "blue", 1000, "green", 3000, "white"]))
        self.assertEqual(frames, [("red", 0.5), ("blue", 1), ("green", 3), ("white", 0.5)])
        self.cli("working", "bright directory, 1000ms, dark directory, 500ms, #00FF00, (12,34,56)")
        self.assertEqual(self.read()["color-working"], [
            "bright directory", 1000, "dark directory", 500, "#00ff00", "#0c2238",
        ])

    def test_set_derives_or_shares_colors_and_clear_preserves_base_and_sessions(self):
        self.cli("base", "(32,48,80)")
        self.cli("state", "working", SESSION)
        for value, completed, working in [
            ("blue", "#0b3264", "#061932"),
            ("red", "#301015", "#18080a"),
            ("directory", "dark directory", "dark directory * 0.5"),
            ("title", "dark title", "dark title * 0.5"),
            ("#203050", "#203050", "#101828"),
        ]:
            with self.subTest(value=value):
                self.cli("set", value)
                document = self.read()
                self.assertEqual(document["color-completed"], completed)
                self.assertEqual(document["color-working"], working)
                self.assertEqual(document["color-blocked"], [working, completed])
        self.cli("set", "red, blue, 1000ms")
        for state in tuicolors.STATES:
            self.assertEqual(self.read()[f"color-{state}"], ["#301015", "#0b3264", 1000])
        self.cli("clear")
        self.assertEqual(self.read(), {"color": "#203050", "working": [SESSION], "blocked": []})
        self.cli("base", "clear")
        self.assertNotIn("color", self.read())

    def test_invalid_values_leave_existing_yaml_intact_and_log_context(self):
        raw = "color: red\nerrorfile: logs/diagnostics.jsonl\n"
        self.path.write_text(raw)
        for command in [
            ("working", "(256,3,4)"),
            ("working", "very dark made-up"),
            ("working", "made-up | 1000"),
            ("working", "500"),
            ("working", "blue, 0"),
            ("state", "not-a-state", SESSION),
        ]:
            self.cli(*command, ok=False)
            self.assertEqual(self.path.read_text(), raw)
        self.hook("Stop", None, ok=False)
        lines = (self.directory / "logs" / "diagnostics.jsonl").read_text().splitlines()
        self.assertEqual(len(lines), 7)
        records = [json.loads(line) for line in lines]
        self.assertEqual(records[-2]["session_id"], SESSION)
        self.assertEqual(records[-1]["event"], "Stop")
        self.assertIn("session ID required", records[-1]["message"])
        self.assertTrue(records[-1]["time"])

    def test_invalid_existing_yaml_reaches_the_fallback_log(self):
        fallback = self.root / "fallback.jsonl"
        self.configure(errorLogFile=str(fallback))
        for invalid in (
            "working: [\n", "working: pending\n", "color-blocked: [red, .nan]\n",
            "working: []\nworking: [duplicate]\n",
        ):
            with self.subTest(invalid=invalid):
                self.path.write_text(invalid)
                self.hook("Stop", SESSION, ok=False)
                self.assertEqual(self.path.read_text(), invalid)
        records = [json.loads(record) for record in fallback.read_text().splitlines()]
        self.assertEqual(len(records), 4)
        self.assertEqual(records[0]["session_id"], SESSION)
        self.assertEqual(records[0]["event"], "Stop")

    @unittest.skipUnless(sys.platform == "darwin", "Ghostty monitor requires macOS")
    def test_old_default_filename_remains_a_read_only_color_override(self):
        self.configure(filename=".tuicolor")
        legacy = self.directory / ".tuicolor"
        legacy.write_text("#123450\n")
        fd = self.start_terminal()
        self.terminal_output(fd, background(colors.resolve("dark directory", "#123450")))
        self.cli("base", "#503020")
        self.terminal_output(fd, background(colors.resolve("dark directory", "#503020")))
        self.assertEqual(self.read()["color"], "#503020")
        self.assertEqual(legacy.read_text(), "#123450\n")

    def test_ghostty_background_sequences_and_title_response(self):
        read_fd, write_fd = os.pipe()
        try:
            macos_ghostty.set_background(write_fd, "#203050")
            macos_ghostty.set_background(write_fd, None)
            self.assertEqual(os.read(read_fd, 128), background("#203050") + b"\x1b]111\x1b\\")
        finally:
            os.close(read_fd)
            os.close(write_fd)
        self.assertEqual(macos_ghostty.title_from_response(b"\x1b]lRadical\x1b\\"), "Radical")
        self.assertEqual(macos_ghostty.title_from_response(b"\x1b]lRad\x01ical\x07"), "Radical")
        self.assertIsNone(macos_ghostty.title_from_response(b"\x1b]lpartial"))

    def start_terminal(self, *, twice=False):
        pid, fd = pty.fork()
        if pid == 0:
            os.chdir(self.directory)
            command = '"$1" -B "$2" run || exit; '
            if twice:
                command += '"$1" -B "$2" run || exit; '
            command += "exec /bin/sleep 30"
            os.execve("/bin/sh", ["sh", "-c", command, "sh", sys.executable, str(CLI)], self.env)

        def close():
            os.close(fd)
            if os.waitpid(pid, os.WNOHANG)[0] == 0:
                os.kill(pid, signal.SIGTERM)
                os.waitpid(pid, 0)

        self.addCleanup(close)
        return fd

    def terminal_output(self, fd, marker, timeout=4):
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
    def test_monitors_share_state_but_paint_only_their_tty_and_query_their_own_title(self):
        self.cli("completed", "blue")
        self.cli("working", "title")
        self.cli("blocked", "green")
        first = self.start_terminal(twice=True)
        second = self.start_terminal()
        first_output = self.terminal_output(first, b"already running")
        if background("#0b3264") not in first_output:
            self.terminal_output(first, background("#0b3264"))
        self.terminal_output(second, background("#0b3264"))
        self.assertEqual(len(list(self.directory.glob(".tuicolors.daemon-*.lock"))), 2)
        terminal_modes = {fd: termios.tcgetattr(fd) for fd in (first, second)}

        self.hook("UserPromptSubmit", SESSION)
        for fd, title, color in [(first, b"Radical", "#301015"), (second, b"Amber", "#332400")]:
            self.terminal_output(fd, b"\x1b[21t")
            os.write(fd, b"\x1b]l" + title + b"\x1b\\")
            self.terminal_output(fd, background(color))
            restored = termios.tcgetattr(fd)
            # Darwin can set PENDIN when the line discipline returns to canonical mode.
            restored[3] &= ~termios.PENDIN
            terminal_modes[fd][3] &= ~termios.PENDIN
            self.assertEqual(restored, terminal_modes[fd])

        self.cli("blocked", OTHER)
        for fd in (first, second):
            self.terminal_output(fd, background("#102914"))

    @unittest.skipUnless(sys.platform == "darwin", "Ghostty monitor requires macOS")
    def test_monitor_repaints_long_frames_and_recovers_from_invalid_settings(self):
        self.cli("completed", "red, 1700, blue, 1000")
        fd = self.start_terminal()
        red = background("#301015")
        blue = background("#0b3264")
        self.terminal_output(fd, red)
        repainted = self.terminal_output(fd, red, timeout=1.1)
        self.assertNotIn(blue, repainted)
        self.terminal_output(fd, blue)

        self.path.write_text("broken: [\n")
        self.terminal_output(fd, blue, timeout=1.1)
        self.assertIn("while parsing", (self.directory / ".tuicolors-errors").read_text())
        self.path.write_text("color-completed: green\n")
        self.terminal_output(fd, background("#102914"))

    @unittest.skipUnless(sys.platform == "darwin", "Ghostty monitor requires macOS")
    def test_missing_title_reply_logs_the_error_and_restores_terminal_mode(self):
        self.cli("completed", "dark title")
        fd = self.start_terminal()
        expected = colors.resolve("dark directory", colors.letter_color(self.directory.name))
        self.terminal_output(fd, background(expected))
        record = json.loads((self.directory / ".tuicolors-errors").read_text())
        self.assertIn("title-report = true", record["message"])
        self.assertTrue(termios.tcgetattr(fd)[3] & termios.ICANON)

    def test_run_rejects_a_harness_argument(self):
        result = self.cli("run", "codex", ok=False)
        self.assertIn("unrecognized arguments", result.stderr)


if __name__ == "__main__":
    unittest.main()
