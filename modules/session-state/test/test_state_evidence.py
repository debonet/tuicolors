import fcntl
from datetime import datetime, timezone
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml


ROOT = next(
    parent for parent in Path(__file__).resolve().parents
    if (parent / "bin" / "tuicolors_bootstrap.py").is_file()
)
sys.path.insert(0, str(ROOT / "bin"))

from tuicolors_bootstrap import add_module_paths

add_module_paths()

from tuicolors_config import Config
from tuicolors_state import SHELL_APPS, VERSION, selected_state, set_state
import tuicolors_state


TIMESTAMP = "2027-01-01T12:30:00Z"


def record(state, *, pid=8121, timestamp=TIMESTAMP, reason="test command"):
    return {
        "state": state, "pid": pid, "timestamp": timestamp, "reason": reason,
    }


def state_document(states):
    return {"version": VERSION, "states": {
        f"app({app})": {f"state({session})": record for session, record in sessions.items()}
        for app, sessions in states.items()
    }}


class StateEvidenceTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(workspace.cleanup)
        self.directory = Path(workspace.name).resolve()
        (self.directory / ".git").mkdir()
        self.config = self.directory / ".tuicolors"
        self.state = self.directory / ".tuicolors-state"
        self.write_config({"state(completed)": {"colors": {"bg": "black"}}})
        isolation = patch("tuicolors_config.config_sources", return_value=[self.config])
        isolation.start()
        self.addCleanup(isolation.stop)

    def write_config(self, rules):
        self.config.write_text(yaml.safe_dump({"version": VERSION, "rules": rules}))

    def write_states(self, states):
        self.state.write_text(yaml.safe_dump(state_document(states), sort_keys=False))

    # @proves s-tc0116
    # @proves s-v5q8kn
    # @proves s-r3h7w8
    # @proves s-w2v9f3
    # @proves s-tc0120
    # @proves s-tc0159
    # @proves s-n7h2kv
    # @proves s-v2f9gt
    # {#ut-q6m8dk}
    def test_app_sessions_are_updated_and_cleared_in_the_separate_state_file(self):
        original = self.config.read_bytes()
        set_state(self.directory, "editor", "shared", "linting", "lint src", pid=10)
        set_state(self.directory, "shell", "shared", "working", "find .", pid=20)
        set_state(self.directory, "editor", "shared", "review", "git diff", pid=10)
        document = yaml.safe_load(self.state.read_text())
        self.assertEqual(document["version"], VERSION)
        self.assertEqual(set(document["states"]), {"app(shell)", "app(editor)"})
        snapshot = document["states"]
        self.assertEqual(snapshot["app(shell)"]["state(shared)"]["state"], "working")
        editor = snapshot["app(editor)"]["state(shared)"]
        changed = datetime.fromisoformat(editor["timestamp"].replace("Z", "+00:00"))
        self.assertEqual(changed.tzinfo, timezone.utc)
        self.assertEqual(editor, record(
            "review", pid=10, timestamp=editor["timestamp"], reason="git diff",
        ))
        set_state(self.directory, "editor", "shared", None)
        self.assertEqual(yaml.safe_load(self.state.read_text()), {
            "version": VERSION, "states": {"app(shell)": snapshot["app(shell)"]},
        })
        self.assertEqual(self.config.read_bytes(), original)
        self.assertFalse(self.config.with_suffix(".bak").exists())

    # @proves s-v5q8kn
    # @proves s-r3h7w8
    # @proves s-q4fx6v
    # {#ut-d6f3w8}
    def test_state_document_decodes_app_keys_and_normalizes_timestamps(self):
        stored = record("working", timestamp="2027-01-01T13:30:00+01:00")
        document = state_document({"editor": {"shared": stored}})
        self.assertEqual(tuicolors_state.read_states(document), {
            "editor": {"shared": record("working")},
        })

    # @proves s-tc0117
    # @proves s-tc0118
    # {#ut-j7z3pa}
    def test_state_replacement_holds_the_lock_and_keeps_open_readers_consistent(self):
        set_state(self.directory, "editor", "one", "linting", "lint src", pid=10)
        replace = Path.replace

        def verify_replace(source, target):
            self.assertEqual(target, self.state)
            self.assertEqual(source.parent, target.parent)
            with target.with_name(target.name + ".lock").open("a") as contender:
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(contender, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return replace(source, target)

        with self.state.open() as previous, patch.object(Path, "replace", verify_replace):
            set_state(self.directory, "editor", "one", "completed", "lint src", pid=10)
            old_record = yaml.safe_load(previous)["states"]["app(editor)"]["state(one)"]
            self.assertEqual(old_record["state"], "linting")
        self.assertEqual(tuicolors_state.read_state_file(self.state)["editor"]["one"]["state"], "completed")

    # @proves s-a5v8ph
    # {#ut-r6c3mv}
    def test_invalid_yaml_is_reported_without_replacing_the_state_file(self):
        damaged = b"states: [unterminated\n"
        self.state.write_bytes(damaged)
        before = self.state.stat().st_ino
        with self.assertRaisesRegex(ValueError, self.state.name):
            set_state(self.directory, "editor", "one", "completed", "lint src", pid=10)
        self.assertEqual(self.state.read_bytes(), damaged)
        self.assertEqual(self.state.stat().st_ino, before)

    # @proves s-h9r5dw
    # @proves s-g6f2ra
    # @proves s-h7w8jk
    # @proves s-q4fx6v
    # @proves s-w8m4kj
    # {#ut-f3g4v8}
    def test_read_migrates_existing_legacy_state_under_the_writer_lock(self):
        self.assertEqual(tuicolors_state.read_state_file(self.state), {})
        self.assertFalse(self.state.exists())
        replace = Path.replace

        def verify_replace(source, target):
            self.assertEqual(target, self.state)
            with target.with_name(target.name + ".lock").open("a") as contender:
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(contender, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return replace(source, target)

        for version in ({}, {"version": "4.0.2"}):
            with self.subTest(version=version):
                legacy = {**version, "states": [{"editor": [{"one": "linting"}]}]}
                self.state.write_text(yaml.safe_dump(legacy))
                with patch.object(Path, "replace", verify_replace):
                    self.assertEqual(tuicolors_state.read_state_file(self.state), {})
                self.assertEqual(yaml.safe_load(self.state.read_text()), state_document({}))
        records = {"editor": {"one": record("working")}}
        self.write_states(records)
        self.assertEqual(tuicolors_state.read_state_file(self.state), records)

        stored = record("working", timestamp="2027-01-01T13:30:00+01:00",
                        reason="Scan the workspace\nReview results")
        other = record("blocked", pid=44)
        legacy = {"version": "5.0.0", "states": {"app(editor)": {
            "old": stored, "state(other)": other,
        }}}
        for prune in (False, True):
            with self.subTest(prune=prune):
                self.state.write_text(yaml.safe_dump(legacy, sort_keys=False))
                with patch.object(Path, "replace", verify_replace), patch.object(
                    tuicolors_state, "_process_info", return_value=None,
                ):
                    result = tuicolors_state.read_state_file(self.state, prune=prune)
                self.assertEqual(result, {"editor": {
                    "old": {**stored, "timestamp": TIMESTAMP}, "other": other,
                }})
                self.assertEqual(yaml.safe_load(self.state.read_text()), state_document({
                    "editor": {"old": stored, "other": other},
                }))
                inode = self.state.stat().st_ino
                self.assertEqual(tuicolors_state.read_state_file(self.state), result)
                self.assertEqual(self.state.stat().st_ino, inode)

    # @proves s-b6j8qp
    # {#ut-b4w9xm}
    def test_duplicate_bare_and_wrapped_session_keys_leave_the_file_intact(self):
        self.state.write_text(yaml.safe_dump({"version": VERSION, "states": {
            "app(editor)": {"duplicate": record("working"),
                            "state(duplicate)": record("completed")},
        }}))
        original = self.state.read_bytes()
        with self.assertRaisesRegex(ValueError, "duplicate.*duplicate"):
            tuicolors_state.read_state_file(self.state)
        with self.assertRaisesRegex(ValueError, "duplicate.*duplicate"):
            set_state(self.directory, "editor", "duplicate", None)
        self.assertEqual(self.state.read_bytes(), original)

    # @proves s-c9v4fk
    # {#ut-r9m5x4}
    def test_version_five_migration_discards_unversioned_and_version_four_records(self):
        stack = {"states": [{"editor": [{"one": "linting"}]}]}
        for major, version in ((0, {}), (4, {"version": "4.0.2"})):
            with self.subTest(major=major):
                migrated = tuicolors_state.STATE_MIGRATIONS[major]({**version, **stack})
                self.assertEqual(migrated, {"version": "5.0.0", "states": {}})

    # @proves s-x4v6jp
    # @proves s-d7qw4r
    # {#ut-w3h8b5}
    def test_migration_advances_by_major_and_preserves_unrecognized_versions(self):
        def advance(document):
            self.assertEqual(document["version"], "2.1.0")
            return {**document, "version": "4.1.0"}

        self.state.write_text("version: 2.1.0\nstates: {}\n")
        with patch.dict(tuicolors_state.STATE_MIGRATIONS, {2: advance}):
            self.assertEqual(tuicolors_state.read_state_file(self.state), {})
        self.assertEqual(yaml.safe_load(self.state.read_text()), state_document({}))

        for version in ("2.1.0", "future", "9.0.0"):
            with self.subTest(version=version):
                original = f"version: {version}\nstates: {{}}\n"
                self.state.write_text(original)
                with self.assertRaises(ValueError):
                    tuicolors_state.read_state_file(self.state)
                self.assertEqual(self.state.read_text(), original)

    # @proves s-cz72k8
    # @proves s-k6r9d3
    # @proves s-jd38hw
    # {#ut-h7b9d2}
    def test_pruning_keeps_verified_and_unverifiable_owners(self):
        starting_time = datetime(2027, 1, 1, 12, 29, tzinfo=timezone.utc)
        too_recent = datetime(2027, 1, 1, 12, 31, tzinfo=timezone.utc)
        process = tuicolors_state.ProcessInfo
        processes = {
            10: process("editor", 1, starting_time),
            20: tuicolors_state.PROCESS_GONE,
            30: process("unrelated", 1, starting_time),
            40: process("editor", 1, too_recent),
            50: None,
        }
        records = {
            "live": record("working", pid=10),
            "missing": record("blocked", pid=20),
            "wrong-app": record("blocked", pid=30),
            "reused": record("blocked", pid=40),
            "unverifiable": record("working", pid=50),
        }
        self.write_states({"editor": records})
        with patch.object(tuicolors_state, "_process_info", side_effect=processes.get):
            self.assertEqual(tuicolors_state.read_state_file(self.state), {"editor": records})
            kept = tuicolors_state.read_state_file(self.state, prune=True)
        expected = {"editor": {name: records[name] for name in ("live", "unverifiable")}}
        self.assertEqual(kept, expected)
        self.assertEqual(yaml.safe_load(self.state.read_text()), state_document(expected))

    # @proves s-c9f5zd
    # @proves s-b8w3px
    # @proves s-x8c3kb
    # {#ut-p7x4k9}
    def test_write_requires_reason_and_positive_pid_and_preserves_blocked_record(self):
        with self.assertRaisesRegex(ValueError, "reason"):
            set_state(self.directory, "editor", "one", "blocked", "  ", pid=10)
        with self.assertRaisesRegex(ValueError, "PID"):
            set_state(self.directory, "editor", "one", "blocked", "Need input", pid=0)
        self.assertFalse(self.state.exists())
        set_state(self.directory, "editor", "one", "blocked", "Need input", pid=10)
        earlier = self.state.read_bytes()
        set_state(self.directory, "editor", "one", "completed", "Edit done", keep_blocked=True)
        self.assertEqual(self.state.read_bytes(), earlier)

    # @proves s-j5h9ar
    # {#ut-v2k7q6}
    def test_write_without_a_pid_reuses_verified_owner_or_walks_caller_ancestry(self):
        started = datetime(2020, 1, 1, tzinfo=timezone.utc)
        process = tuicolors_state.ProcessInfo
        processes = {901: process("helper", 902, started), 902: process("editor", 1, started)}
        with (
            patch.object(tuicolors_state.os, "getppid", return_value=901),
            patch.object(tuicolors_state, "_process_info", side_effect=processes.get),
        ):
            set_state(self.directory, "editor", "one", "blocked", "Need input")
        self.assertEqual(tuicolors_state.session_record(self.directory, "editor", "one")["pid"], 902)
        with (
            patch.object(tuicolors_state.os, "getppid", return_value=903),
            patch.object(tuicolors_state, "_process_info", side_effect=processes.get),
        ):
            set_state(self.directory, "editor", "one", "completed", "Edit done")
            with self.assertRaisesRegex(ValueError, "PID"):
                set_state(self.directory, "editor", "two", "completed", "Edit done")
        saved = tuicolors_state.session_record(self.directory, "editor", "one")
        self.assertEqual((saved["state"], saved["pid"], saved["reason"]), (
            "completed", 902, "Edit done",
        ))

    # @proves s-k6r9d3
    # @proves s-jd38hw
    # {#ut-6h9v2w}
    def test_current_process_keeps_its_state_when_the_monitor_checks_it(self):
        pid = os.getpid()
        app = tuicolors_state.process_app(pid)
        self.assertEqual(tuicolors_state._process_info(pid).parent_pid, os.getppid())
        set_state(self.directory, app, "live", "working", "work", pid=pid)
        self.assertEqual(selected_state(Config(self.directory)), (app, "working"))
        self.assertEqual(tuicolors_state.session_record(self.directory, app, "live")["pid"], pid)

    # @proves s-cz72k8
    # {#ut-x8m2v6}
    def test_monitor_prunes_an_exited_process(self):
        with subprocess.Popen(["sleep", "10"]) as child:
            try:
                set_state(self.directory, "sleep", "test", "blocked", "Sleep", pid=child.pid)
                self.assertEqual(selected_state(Config(self.directory)), ("sleep", "blocked"))
            finally:
                child.terminate()
                child.wait(timeout=2)
        self.assertEqual(selected_state(Config(self.directory)), ("", "completed"))
        self.assertEqual(tuicolors_state.read_state_file(self.state), {})

    # @proves s-j4f9qx
    # @proves s-w3r9xs
    # @proves s-tc0124
    # @proves s-tc0126
    # {#ut-v8g3sr}
    def test_selection_orders_priorities_and_uses_the_active_shell_and_app(self):
        self.write_config({"app(editor)": {"state(linting)": {"colors": {"bg": "cyan"}}}})
        config = Config(self.directory)
        self.assertEqual(selected_state(config, prune=False), ("", "completed"))
        for shell in sorted(SHELL_APPS):
            with self.subTest(shell=shell):
                others = {app: {"other": record("blocked")} for app in SHELL_APPS}
                rows = [
                    ("review", "blocked"), ("tool", "error"), ("editor", "linting"),
                    ("codex", "working"), (shell, "working-ls"), ("idle", "completed"),
                ]
                for index, expected in enumerate(rows):
                    for app, state in rows[index:]:
                        others.setdefault(app, {})["current"] = record(state)
                    self.write_states(others)
                    self.assertEqual(
                        selected_state(config, shell="current", shell_app=shell, prune=False),
                        expected,
                    )
                    del others[expected[0]]["current"]
                self.write_states({
                    "editor": {"current": record("linting")},
                    "review": {"current": record("blocked")},
                })
                app, state = selected_state(
                    config, shell="current", shell_app=shell, foreground="editor", prune=False,
                )
                self.assertEqual((app, state), ("editor", "linting"))
                self.assertEqual(config.for_app(app).color(state), [("cyan", None)])

    # @proves s-m8d7pk
    # @proves s-v4r8tm
    # {#ut-k6c9wr}
    def test_configured_foreground_app_uses_launched_until_it_reports_state(self):
        config = Config(self.directory)
        launch_ns = int(datetime(2027, 1, 1, 12, 30,
                                 tzinfo=timezone.utc).timestamp()) * 10**9
        with patch.object(config, "has_app_rules", lambda app: app == "editor",
                          create=True):
            def select(foreground="editor", *, shell="current", since=launch_ns):
                return selected_state(
                    config, shell=shell, foreground=foreground,
                    foreground_since_ns=since, prune=False,
                )

            self.assertEqual(select(), ("editor", "launched"))
            self.assertFalse(self.state.exists())
            self.assertEqual(select(shell=None), ("editor", "completed"))

            states = {"zsh": {"current": record("working-editor")}}
            self.write_states(states)
            self.assertEqual(select("grep"), ("zsh", "working-editor"))
            self.assertEqual(select(";"), ("zsh", "working-editor"))

            states.update({
                "editor": {"previous": record("blocked",
                                              timestamp="2027-01-01T12:29:59Z")},
                "review": {"other": record("blocked")},
            })
            self.write_states(states)
            before = self.state.read_bytes()
            self.assertEqual(select(), ("editor", "launched"))
            self.assertEqual(self.state.read_bytes(), before)

            states["editor"]["new"] = record("working")
            self.write_states(states)
            self.assertEqual(select(), ("editor", "working"))
            self.assertEqual(select(since=launch_ns + 1), ("editor", "launched"))
            self.assertEqual(select(since=None), ("editor", "blocked"))

    # @proves s-tc0125
    # @proves s-m4v7hw
    # {#ut-m4x2tg}
    def test_newest_record_wins_ties_even_in_an_older_file(self):
        self.write_config({
            "app(editor)": {"state-file": "editor-state"},
            "app(codex)": {"state-file": "codex-state"},
        })
        config = Config(self.directory)
        for latest in ("editor", "codex"):
            with self.subTest(latest=latest):
                for app in ("editor", "codex"):
                    path = self.directory / f"{app}-state"
                    timestamp = "2027-01-01T12:31:00Z" if app == latest else TIMESTAMP
                    path.write_text(yaml.safe_dump(state_document({
                        app: {"one": record("working", timestamp=timestamp)},
                    })))
                    modified = 1 if app == latest else 2
                    os.utime(path, (modified, modified))
                self.assertEqual(selected_state(config, prune=False), (latest, "working"))
