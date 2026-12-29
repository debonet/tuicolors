import contextlib
import importlib.machinery
import importlib.util
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "bin" / "tuicolors"
sys.path.insert(0, str(CLI.parent))

import tuicolors_monitor
from tuicolors_platforms import macos_ghostty


def load_cli():
    loader = importlib.machinery.SourceFileLoader("terminal_adapter_cli", str(CLI))
    cli = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(cli)
    return cli


class TerminalAdapterTests(unittest.TestCase):
    def setUp(self):
        (ROOT / "tmp").mkdir(exist_ok=True)
        fixture = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(fixture.cleanup)
        self.directory = Path(fixture.name).resolve()
        self.adapter = SimpleNamespace(
            supports_platform=lambda platform: True,
            supports_current_terminal=lambda platform, env: env.get("TERM_PROGRAM") == "other",
            set_background=Mock(), set_foreground=Mock(),
            get_title=Mock(), start_repaint=Mock(),
        )

    # @proves s-g4pb2t
    # {#it-nzxqxx}
    def test_cli_registers_and_selects_a_second_adapter(self):
        cli = load_cli()
        with patch.dict(cli.TERMINAL_ADAPTERS, {"other": self.adapter}), \
             patch.dict(os.environ, {"TERM_PROGRAM": "other"}), \
             patch.object(cli, "start_monitor") as start, \
             patch.object(cli, "run_monitor", return_value=0) as run:
            self.assertEqual(cli.main(["run"]), 0)
            start.assert_called_once_with(CLI, Path.cwd(), "other", self.adapter)
            self.assertEqual(cli.main(["_supports_terminal"]), 0)
            os.environ["TERM_PROGRAM"] = "unsupported"
            self.assertEqual(cli.main(["_supports_terminal"]), 1)
            self.assertEqual(cli.main([
                "_monitor", "--adapter=other", "3", "4",
                str(self.directory), str(self.directory / "ttys001.context"),
            ]), 0)
            run.assert_called_once_with(
                3, 4, self.directory, self.directory / "ttys001.context", self.adapter
            )

    # @proves s-v5hc8q
    # {#it-eydj26}
    def test_monitor_writes_colors_with_the_supplied_adapter(self):
        config = self.directory / ".tuicolors"
        config.write_text("status(completed): {colors: {bg: '#123456', font: '#abcdef'}}\n")
        context = self.directory / "ttys001.context"
        process = Mock()
        process.poll.side_effect = [[], [(9, 16)]]
        with patch("tuicolors_config.config_sources", return_value=[config]), \
             patch.object(tuicolors_monitor, "config_sources", return_value=[config]), \
             patch.object(tuicolors_monitor.os, "isatty", return_value=True), \
             patch.object(tuicolors_monitor.os, "fstat", return_value=SimpleNamespace(st_mtime_ns=0)), \
             patch.object(tuicolors_monitor.select, "poll", return_value=process), \
             patch.object(tuicolors_monitor.time, "sleep"):
            tuicolors_monitor.monitor(9, 10, self.directory, context, self.adapter)
        self.adapter.set_background.assert_called_once_with(9, "#123456")
        self.adapter.set_foreground.assert_called_once_with(9, "#abcdef")

    # @proves s-q3kd7n
    # {#ut-dbsib8}
    def test_ghostty_recognizes_only_ghostty_on_macos(self):
        self.assertTrue(macos_ghostty.supports_current_terminal(
            "darwin", {"TERM_PROGRAM": "Ghostty"}
        ))
        self.assertFalse(macos_ghostty.supports_current_terminal(
            "linux", {"TERM_PROGRAM": "ghostty"}
        ))
        self.assertFalse(macos_ghostty.supports_current_terminal(
            "darwin", {"TERM_PROGRAM": "other"}
        ))
        self.assertFalse(macos_ghostty.supports_current_terminal("darwin", {}))

    # @proves s-x5sb4p
    # {#ut-ppomru}
    def test_ghostty_starts_its_repaint_for_the_retained_terminal(self):
        with patch.object(macos_ghostty.os, "ttyname", return_value="/dev/ttys002") as name, \
             patch.object(macos_ghostty.subprocess, "Popen") as start:
            self.assertIs(macos_ghostty.start_repaint(9, 10), start.return_value)
        name.assert_called_once_with(9)
        command = start.call_args.args[0]
        self.assertEqual(command[:2], ["/usr/bin/osascript", "-e"])
        self.assertIn('tell application "Ghostty"', command[2])
        self.assertEqual(command[-1], "/dev/ttys002")
        self.assertEqual(start.call_args.kwargs["pass_fds"], (10,))

    # @proves s-r9zc5f
    # @proves s-w6vg8m
    # {#it-elnrv9}
    def test_restart_dispatches_legacy_and_named_adapters_safely(self):
        cli = load_cli()
        cwd = self.directory / "directory with spaces"
        legacy = self.directory / "ttys001.context"
        named = self.directory / "ttys002.context"
        unknown = self.directory / "ttys003.context"
        processes = [
            f"  101 python3 /usr/local/bin/tuicolors _monitor 3 4 {cwd} {legacy}",
            f"  102 python3 /usr/local/bin/tuicolors _monitor --adapter=other 5 6 {cwd} {named}",
            f"  103 python3 /usr/local/bin/tuicolors _monitor --adapter=unknown 7 8 {cwd} {unknown}",
        ]
        errors = io.StringIO()
        with patch.dict(cli.TERMINAL_ADAPTERS, {"other": self.adapter}), \
             patch.dict(os.environ, {"TERM_PROGRAM": "unsupported"}), \
             patch.object(macos_ghostty, "supports_platform", return_value=True), \
             patch.object(tuicolors_monitor, "runtime_dir", return_value=self.directory), \
             patch.object(tuicolors_monitor.subprocess, "check_output", return_value="\n".join(processes)), \
             patch.object(tuicolors_monitor, "restart_monitor", return_value=None) as restart, \
             contextlib.redirect_stderr(errors):
            self.assertEqual(cli.main(["restart"]), 1)
        self.assertEqual(
            [call.args for call in restart.call_args_list],
            [
                (CLI, 101, "3", "4", cwd, legacy, "ghostty", macos_ghostty),
                (CLI, 102, "5", "6", cwd, named, "other", self.adapter),
            ],
        )
        self.assertIn("ttys003: terminal adapter 'unknown'", errors.getvalue())

    # @proves s-a6gn8x
    # {#it-ovm16n}
    @unittest.skipUnless(Path("/bin/zsh").is_file(), "requires zsh")
    def test_zsh_asks_the_cli_about_support_before_publishing_context(self):
        script = ROOT / "bin" / "tuicolors_apps" / "zsh.zsh"
        fake = self.directory / "tuicolors"
        calls = self.directory / "calls"
        runtime = self.directory / "runtime"
        fake.write_text(
            '#!/bin/sh\nprintf "%s\\n" "$1" >> "$TUICOLORS_TEST_CALLS"\n'
            'if [ "$1" = _supports_terminal ]; then exit "$TUICOLORS_TEST_PROBE"; fi\n'
        )
        fake.chmod(0o700)
        env = {
            **os.environ, "TERM_PROGRAM": "other", "XDG_RUNTIME_DIR": str(runtime),
            "TUICOLORS_TEST_CALLS": str(calls), "TUICOLORS_TEST_PROBE": "1",
        }
        command = [
            "/bin/zsh", "-fic", 'TTY=/dev/ttys001; source "$1" "$2"',
            "zsh", str(script), str(fake),
        ]
        env.pop("_tuicolors_bin", None)
        unsupported = subprocess.run(command, text=True, capture_output=True, env=env, check=True)
        self.assertEqual(unsupported.stdout + unsupported.stderr, "")
        self.assertEqual(calls.read_text().splitlines(), ["_supports_terminal"])
        self.assertFalse(runtime.exists())

        env["TUICOLORS_TEST_PROBE"] = "0"
        supported = subprocess.run(command, text=True, capture_output=True, env=env, check=True)
        self.assertEqual(supported.stdout + supported.stderr, "")
        self.assertEqual(calls.read_text().splitlines()[1:3], ["_supports_terminal", "run"])
        self.assertTrue((runtime / "tuicolors" / "ttys001.context").exists())
