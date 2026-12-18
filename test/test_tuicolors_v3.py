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
from tuicolors_config import Config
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
        self.env = os.environ | {"TERM_PROGRAM": "ghostty", "XDG_RUNTIME_DIR": str(self.root / "runtime")}
        self.env["PATH"] = f"{Path(sys.executable).parent}:{self.env['PATH']}"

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
            config = Config(self.directory, home=self.home).for_app("custom")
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
            {"app-*": [{"color-error": "yellow"}]},
            {"app-codex": [{"color-blocked": "red"}]},
        ]})
        self.write_config(self.config, {
            "directory-subtree/*": [
                {"app-cod*": [{"color-review*": "orange"}, {"state-file": "logs/codex.yml"}]},
                {"app-codex": [{"color-review-wait": "blue"}]},
            ],
            "directory-*": [{"app-*": [{"color-review-wait": "white"}, {"state-file": "state.yml"}]}],
        })
        self.write_config(nested / ".tuicolors", {"directory-.": [
            {"app-codex": [{"color-review*": "green"}]},
        ]})
        with patch("tuicolors_config.config_sources", return_value=[home_config, self.config, nested / ".tuicolors"]):
            right = Config(nested, home=self.home).for_app("codex")
            editor = Config(nested, home=self.home).for_app("editor")
        with patch("tuicolors_config.config_sources", return_value=[home_config, self.config]):
            other = Config(self.directory, home=self.home).for_app("codex")
        self.assertEqual(right.path, nested / "logs/codex.yml")
        self.assertEqual(other.path, self.directory / "state.yml")
        self.assertEqual(right.color("review-wait"), [("blue", None)])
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
        self.config.write_text("directory-*:\n- app-codex:\n  - color-working: #050505\n")
        with self.assertRaisesRegex(ValueError, r"\.tuicolors: color-working.*Quote hexadecimal"):
            Config(self.directory, home=self.home)
        self.cli("color", "--app", "codex", "--state", "working", "#050505")
        value, duration = Config(self.directory, home=self.home).for_app("codex").color("working")[0]
        self.assertEqual((resolve(value), duration), ("#050505", None))

    def test_cli_migrates_old_color_prefixes_to_color(self):
        self.write_config(self.config, {"directory-*": [{"app-zsh": [
            {"colordef-working-telnet": "green"}, {"colordef-working*": "blue"},
        ]}]})
        self.assertEqual(Config(self.directory).for_app("zsh").color("working-telnet"), [("green", None)])
        self.cli("color", "--app", "zsh", "--state", "working-telnet", "red")
        settings = Config(self.directory).for_app("zsh")
        self.assertEqual(settings.color("working-telnet"), [("red", None)])
        self.assertEqual(settings.color("working-ssh"), [("blue", None)])
        self.assertNotIn("colordef-", self.config.read_text())
        self.assertIn("color-working-telnet: red", self.config.read_text())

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
        self.assertEqual(list(document), ["directory-*"])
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

    def test_osc_background_and_restore(self):
        read_fd, write_fd = os.pipe()
        try:
            macos_ghostty.set_background(write_fd, "#203050")
            macos_ghostty.set_background(write_fd, None)
            self.assertEqual(os.read(read_fd, 128), self.background("#203050") + b"\x1b]111\x1b\\")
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
    def test_zsh_events_and_monitor_follow_directory_changes(self):
        self.write_config(self.config, {"directory-*": [{"app-*": [
            {"color-completed": "white"}, {"color-error": "red"},
        ]}, {"app-zsh": [
            {"color-working-telnet": "magenta"}, {"color-working*": "green"},
            {"color-completed-ls": "cyan"}, {"color-completed-df": "yellow"},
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
