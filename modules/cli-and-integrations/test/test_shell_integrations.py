# @spec modules/cli-and-integrations/specs/cli-and-integrations.md
import os
from pathlib import Path
import pty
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

ROOT = next(
    parent for parent in Path(__file__).resolve().parents
    if (parent / "bin" / "tuicolors_bootstrap.py").is_file()
)
sys.path.insert(0, str(ROOT / "bin"))

from tuicolors_bootstrap import add_module_paths

add_module_paths()

from tuicolors_apps import bash, fish, tcsh, zsh
from tuicolors_shell import script_path, shell_event
from tuicolors_state import read_state_file


class ShellIntegrationTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(scratch.cleanup)
        self.home = Path(scratch.name)
        self.binary = self.home / "stable bin" / "tuicolors"
        self.binary.parent.mkdir()
        self.binary.write_text(
            "#!/bin/sh\n"
            "case \"$1\" in\n"
            f"  _shell-path) printf '%s\\n' "
            f"{shlex.quote(str(script_path('bash').parents[1]))}/\"$2/setup.$2\" ;;\n"
            "  _supports_terminal) printf 'supports-terminal\\n' >> \"$HOME/events\"; "
            "exit \"${TUICOLORS_TEST_SUPPORT_EXIT-0}\" ;;\n"
            "  *) printf '%s\\n' \"$*\" >> \"$HOME/events\" ;;\n"
            "esac\n"
            "if [ \"$1\" = _shell-event ] && [ \"${4-}\" = after ]; then exit \"$5\"; fi\n"
        )
        self.binary.chmod(0o755)

    # @proves s-k8w4qn
    # @proves s-t7j3vm
    # {#it-v9k4sz}
    @unittest.skipUnless(shutil.which("zsh"), "zsh is required")
    def test_already_running_zsh_hook_reports_without_printing_errors(self):
        cli = shlex.join((sys.executable, str(ROOT / "bin/tuicolors")))
        script = (
            f'{cli} state --app zsh --session "$$" working-echo || exit 1\n'
            'echo foo\n'
            f'{cli} state --app zsh --session "$$" completed-echo || exit 1\n'
            ':\n'
        )
        result = subprocess.run(
            [shutil.which("zsh"), "-f", "-c", script],
            cwd=self.home, env=os.environ | {"HOME": str(self.home)},
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "foo\n", ""))
        records = read_state_file(self.home / ".tuicolors-state")["zsh"]
        [(session, record)] = records.items()
        self.assertEqual((record["pid"], record["state"], record["reason"]),
                         (int(session), "completed-echo", "echo"))

    # @proves s-z8m6yk
    # {#ut-q8c3mf}
    def test_cli_returns_setup_script_in_each_shell_package(self):
        packages = ROOT / "modules/cli-and-integrations/src/tuicolors_apps"
        for shell in ("bash", "fish", "tcsh", "zsh"):
            with self.subTest(shell=shell):
                result = subprocess.run(
                    [sys.executable, str(ROOT / "bin/tuicolors"), "_shell-path", shell],
                    cwd=self.home, check=True, capture_output=True, text=True,
                )
                script = Path(result.stdout.strip())
                self.assertEqual(script, packages / shell / f"setup.{shell}")
                self.assertTrue(script.is_file())

    # @proves s-tc0165
    # @proves s-a6gn8x
    # @proves s-tc0166
    # @proves s-tc0167
    # @proves s-tc0168
    # @proves s-tc0169
    # @proves s-z4x8nb
    # @proves s-q6m8ya
    # @proves s-g8q6dx
    # {#ut-z6t9ob}
    @unittest.skipUnless(shutil.which("zsh"), "zsh is required")
    def test_zsh_startup_binds_terminal_and_reports_command_names(self):
        executable = shutil.which("zsh")
        log = self.home / "events"
        source = shlex.join(("source", str(script_path("zsh")), str(self.binary)))
        marker = shlex.join((str(self.binary), "startup-finished"))
        runtime = self.home / "runtime"
        child = self.home / "child"
        child.mkdir()
        for support_exit in ("1", "0"):
            with self.subTest(support_exit=support_exit):
                log.unlink(missing_ok=True)
                pid, terminal = pty.fork()
                if pid == 0:
                    os.chdir(self.home)
                    os.execve(executable, [executable, "-f", "-i"], os.environ | {
                        "HOME": str(self.home), "TERM": "dumb",
                        "TUICOLORS_TEST_SUPPORT_EXIT": support_exit,
                        "XDG_RUNTIME_DIR": str(runtime),
                    })
                try:
                    os.write(terminal, (source + "\n" + marker + "\n").encode())
                    self.wait_for(log, "startup-finished", terminal)
                    events = log.read_text(encoding="utf-8").splitlines()
                    self.assertIn("supports-terminal", events)
                    if support_exit != "0":
                        self.assertNotIn("run", events)
                        self.assertFalse((runtime / "tuicolors").exists())
                        continue
                    self.assertIn("run", events)
                    state = f"state --app zsh --session {pid} --pid {pid} --"
                    command = "/usr/bin/true " + "x" * 120
                    reason = command[:120]
                    os.write(terminal, f"{command}\n".encode())
                    self.wait_for(
                        log, f"{state} working-true {reason}\n", terminal,
                    )
                    self.wait_for(
                        log, f"{state} completed-true {reason}\n", terminal,
                    )
                    os.write(terminal, b"/usr/bin/false\n")
                    self.wait_for(
                        log, f"{state} error-false Exit code 1: /usr/bin/false",
                        terminal,
                    )
                    os.write(terminal, b"cd child\n")
                    self.wait_for(log, f"{state} completed-cd cd child", terminal)
                    [context] = (runtime / "tuicolors").glob("*.context")
                    self.wait_for(context, str(child), terminal)
                    self.assertEqual(context.read_text().split("\0")[:2],
                                     [str(child), str(pid)])
                finally:
                    try:
                        os.kill(pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    os.close(terminal)
                    os.waitpid(pid, 0)

    # @proves s-d9v4ny
    # @proves s-w7r2vn
    # {#it-z6p2wr}
    def test_installed_shells_report_command_status_interactively(self):
        for name, module in (("bash", bash), ("fish", fish), ("tcsh", tcsh)):
            executable = shutil.which(name)
            if executable is None:
                continue
            with self.subTest(shell=name), patch.dict(os.environ, {
                "XDG_CONFIG_HOME": str(self.home / ".config"),
                "TUICOLORS_EXECUTABLE": str(self.binary),
            }):
                if name == "bash":
                    (self.home / ".bashrc").write_text(
                        "PS1='tuicolors-status> '\n"
                        "PROMPT_COMMAND='printf \"PROMPT:%s\\n\" \"$?\" "
                        ">> \"$HOME/original\"'\n"
                        "trap 'printf DEBUG >> \"$HOME/original\"' DEBUG\n"
                    )
                elif name == "tcsh":
                    (self.home / ".tcshrc").write_text(
                        "set prompt = 'tuicolors-status> '\n"
                        "alias precmd 'echo PROMPT:$status >> \"$HOME/original\"'\n"
                        "alias postcmd 'echo DEBUG >> \"$HOME/original\"'\n"
                    )
                else:
                    config = self.home / ".config/fish/config.fish"
                    config.parent.mkdir(parents=True)
                    config.write_text(
                        "function original --on-event fish_postexec\n"
                        "    echo PROMPT:$status >> \"$HOME/original\"\n"
                        "end\n"
                    )
                module.configure(self.binary, install=True, home=self.home)
                log = self.home / "events"
                original_log = self.home / "original"
                log.unlink(missing_ok=True)
                original_log.unlink(missing_ok=True)
                arguments = [executable, "-i"]
                if name == "fish":
                    # Load the installed startup entry without generating the
                    # default man-page completion cache in the background.
                    arguments.extend(("--no-config", "--init-command",
                                      'source "$XDG_CONFIG_HOME/fish/config.fish"'))
                pid, terminal = pty.fork()
                if pid == 0:
                    os.chdir(self.home)
                    os.execve(executable, arguments, os.environ | {
                        "HOME": str(self.home), "TERM": "dumb",
                    })
                try:
                    start = f"_shell-event {name} {pid}"
                    self.wait_for(log, f"{start} start", terminal)
                    os.write(terminal, b"/usr/bin/true\n")
                    self.wait_for(
                        log, f"{start} before /usr/bin/true", terminal,
                    )
                    self.wait_for(log, f"{start} after 0", terminal)
                    os.write(terminal, b"/usr/bin/false\n")
                    self.wait_for(
                        log, f"{start} before /usr/bin/false", terminal,
                    )
                    self.wait_for(log, f"{start} after 1", terminal)
                    self.wait_for(original_log, "PROMPT:1", terminal)
                    if name in {"bash", "tcsh"}:
                        self.assertIn("DEBUG", original_log.read_text())
                finally:
                    try:
                        os.kill(pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    os.close(terminal)
                    os.waitpid(pid, 0)

    def wait_for(self, path, text, terminal):
        deadline = time.monotonic() + 4
        output = bytearray()
        while time.monotonic() < deadline:
            if path.exists() and text in path.read_text():
                return
            if select.select([terminal], [], [], 0.02)[0]:
                output.extend(os.read(terminal, 4096))
        events = path.read_text() if path.exists() else ""
        self.fail(f"Missing {text!r} in {events!r}; terminal output: {output!r}")

    # @proves s-w7r2vn
    # @proves s-d9v4ny
    # @proves s-z4x8nb
    # @proves s-q6m8ya
    # @proves s-g8q6dx
    # {#ut-f7mz3r}
    def test_shell_event_states_follow_directory_and_command(self):
        old_directory = self.home / "old"
        new_directory = self.home / "new"
        old_directory.mkdir()
        new_directory.mkdir()
        context = self.home / "ttys123.context"
        session = str(os.getpid())
        command = "/usr/bin/false " + "x" * 120
        reason = command[:120]
        with patch("tuicolors_shell.context_path", return_value=context), patch(
            "tuicolors_shell.set_state",
        ) as report, patch(
            "tuicolors_shell.Path.cwd", side_effect=[old_directory, old_directory, new_directory],
        ), patch(
            "tuicolors_shell.session_record",
            return_value={"state": "working-false", "reason": reason},
        ):
            shell_event("bash", int(session), "start")
            shell_event("bash", int(session), "before", command)
            shell_event("bash", int(session), "after", "1")
        start, clear, finish = report.call_args_list
        self.assertEqual(start.args, (old_directory, "bash", session, "working-false", reason))
        self.assertEqual(start.kwargs, {"pid": int(session)})
        self.assertEqual(clear.args, (old_directory, "bash", session, None))
        self.assertEqual(finish.args, (
            new_directory, "bash", session, "error-false", f"Exit code 1: {reason}",
        ))
        self.assertEqual(finish.kwargs, {"pid": int(session)})
        self.assertEqual(context.read_text().split("\0"), [
            str(new_directory), session, "", "bash", "",
        ])

    # @proves s-w7r2vn
    # @proves s-d9v4ny
    # @proves s-q6m8ya
    # {#ut-h3kp6n}
    def test_shell_recovers_running_command_after_nested_shell(self):
        context = self.home / "ttys123.context"
        session = str(os.getpid())
        with patch("tuicolors_shell.context_path", return_value=context), patch(
            "tuicolors_shell.Path.cwd", return_value=self.home,
        ), patch(
            "tuicolors_shell.session_record",
            return_value={"state": "working-fish", "reason": "fish -i"},
        ), patch(
            "tuicolors_shell.set_state",
        ) as report:
            shell_event("bash", int(session), "after", "0")
        report.assert_called_once_with(
            self.home, "bash", session, "completed-fish", "fish -i",
            pid=int(session),
        )

    # @proves s-h3f6wb
    # {#ut-b9a7fc}
    def test_bash_preserves_login_and_interactive_startup(self):
        self.assert_startup_round_trip(bash, self.home / ".bashrc",
                                       self.home / ".bash_profile")

    # @proves s-h3f6wb
    # {#ut-f9k2xa}
    def test_fish_preserves_startup_in_the_custom_config_directory(self):
        custom_config = self.home / "custom-config"
        with patch.dict(os.environ, {"XDG_CONFIG_HOME": str(custom_config)}):
            self.assert_startup_round_trip(fish, custom_config / "fish/config.fish")
        self.assertFalse((self.home / ".config/fish/config.fish").exists())

    # @proves s-h3f6wb
    # {#ut-t3w8ks}
    def test_tcsh_preserves_existing_csh_startup(self):
        self.assert_startup_round_trip(tcsh, self.home / ".cshrc")
        self.assertFalse((self.home / ".tcshrc").exists())

    def assert_startup_round_trip(self, module, *paths):
        user_content = "# user startup entry\n"
        for path in paths:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(user_content, encoding="utf-8")
        with patch.dict(os.environ, {"TUICOLORS_EXECUTABLE": str(self.binary)}):
            module.configure(self.binary, install=True, home=self.home)
            installed = [path.read_text(encoding="utf-8") for path in paths]
            for content in installed:
                self.assertTrue(content.startswith(user_content))
                self.assertEqual(content.count("_shell-path"), 1)
            module.configure(self.binary, install=True, home=self.home)
            self.assertEqual([path.read_text(encoding="utf-8") for path in paths],
                             installed)
            module.configure(self.binary, install=False, home=self.home)
        for path in paths:
            self.assertEqual(path.read_text(encoding="utf-8"), user_content)

    # @proves s-h3f6wb
    # {#it-j2w6nf}
    def test_explicit_reinstall_and_removal_preserve_startup_file(self):
        for module, relative in (
            (bash, ".bashrc"), (zsh, ".zshrc"), (tcsh, ".cshrc"),
            (fish, ".config/fish/config.fish"),
        ):
            with self.subTest(shell=module.__name__), patch.dict(os.environ, {
                "XDG_CONFIG_HOME": str(self.home / ".config"),
                "TUICOLORS_EXECUTABLE": str(self.binary),
            }):
                startup = self.home / relative
                startup.parent.mkdir(parents=True, exist_ok=True)
                startup.write_text("# user entry\n")
                module.configure(self.binary, install=True, home=self.home)
                first = startup.read_text()
                self.assertIn("_shell-path", first)
                module.configure(self.binary, install=True, home=self.home)
                self.assertEqual(startup.read_text(), first)
                module.configure(self.binary, install=False, home=self.home)
                self.assertEqual(startup.read_text(), "# user entry\n")
