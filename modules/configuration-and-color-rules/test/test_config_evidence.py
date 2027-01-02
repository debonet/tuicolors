from contextlib import ExitStack
from colorsys import rgb_to_hls
import fcntl
from pathlib import Path
import sys
import tempfile
from textwrap import indent
import unittest
from unittest.mock import patch

import yaml

ROOT = next(parent for parent in Path(__file__).resolve().parents
            if (parent / "bin" / "tuicolors_bootstrap.py").is_file())
sys.path.insert(0, str(ROOT / "bin"))

from tuicolors_bootstrap import add_module_paths

add_module_paths()

import tuicolors_config as configuration
from tuicolors_colors import relative_luminance, resolve
from tuicolors_config import (
    Config, config_sources, normalize_rules, scope_selector, set_colors,
    set_options, set_palette, set_theme, set_variable, update_config,
)
from tuicolors_files import ignore_project_config, ignore_project_state, read_yaml
from tuicolors_themes import Rule
from tuicolors_visuals import TitleSubstitution, shader_name, visual_fields


def color_channels(color):
    return tuple(bytes.fromhex(color.removeprefix("#")))


def contrast_ratio(first, second):
    dark, light = sorted(relative_luminance(color_channels(color))
                         for color in (first, second))
    return (light + 0.05) / (dark + 0.05)


class ConfigurationEvidenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.home = self.root / "home"
        self.project = self.root / "project"
        self.child = self.project / "child"
        self.home.mkdir()
        self.child.mkdir(parents=True)
        self.local = self.project / ".tuicolors"
        self.home_config = self.home / ".tuicolors"
        self.themes = self.home / ".config" / "tuicolors" / "themes"
        self.themes.mkdir(parents=True)
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch("pathlib.Path.home", return_value=self.home))
        stack.enter_context(patch.dict("os.environ", {
            "XDG_CONFIG_HOME": str(self.home / ".config"),
            "XDG_STATE_HOME": str(self.home / ".state"),
        }))

        def sandbox_sources(directory, user_config=None):
            return [path for path in config_sources(directory, user_config)
                    if path.is_relative_to(self.root)]

        stack.enter_context(patch("tuicolors_config.config_sources", sandbox_sources))

    def write(self, path, value, *, legacy=False):
        if path.name == ".tuicolors" and not legacy:
            path.write_text(configuration.serialize_config(value), encoding="utf-8")
            return
        path.write_text(
            yaml.safe_dump(value, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )

    def write_rules_text(self, text):
        self.local.write_text("version: 5.0.0\nrules:\n" + indent(text, "  "),
                              encoding="utf-8")

    def app(self, name="editor", directory=None):
        return Config(directory or self.project).for_app(name)

    def executable(self, target, body):
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f"#!{sys.executable}\n{body}", encoding="utf-8")
        target.chmod(0o755)
        return target

    # @proves s-h7r2km
    # @proves s-j6p3hv
    # {#ut-e7q2pk}
    def test_function_includes_expand_in_place_only_for_matching_context(self):
        self.executable(self.themes.with_name("functions") / "palette-maker", (
            "import json\n"
            "print(json.dumps([{'colors': {'bg': 'teal', 'font': 'red'}},"
            " {'state(working*)': {'cursor': {'shape': 'bar'}}},"
            " {'metadata': {'include': 'literal value'}}]))\n"
        ))
        self.write(self.local, [
            {"colors": {"bg": "blue"}},
            {"dir(child)": {"app(editor)": [
                {"include": "function(palette-maker)"},
                {"colors": {"font": "white"}},
            ]}},
        ])
        config = Config(self.child)
        state = "working"
        app = config.for_app("editor", state=state)
        self.assertEqual(app.color(state), [("teal", None)])
        self.assertEqual(app.color(state, channel="font"), [("white", None)])
        self.assertEqual(app.visuals(state), {"cursor.shape": "bar"})
        self.assertEqual(app.values["theme.name"].value, "palette-maker")
        self.assertEqual(app.values["metadata"].value, {"include": "literal value"})
        other = config.for_app("viewer", state=state)
        self.assertNotIn("theme.name", other.values)

    # @proves s-uz8p4m
    # @proves s-ps4h9x
    # {#ut-f3w8bk}
    def test_function_includes_use_the_same_scope_syntax_with_lowercase_names(self):
        self.write_rules_text("- label: project\n- include: function(Malformed)\n")
        with self.assertRaisesRegex(ValueError, r"\.tuicolors:4:.*Malformed"):
            Config(self.project)
        name = "function(f2-name_ok)"
        self.write(self.local, {"dir(child)": {"app(editor)": {"include": name}}})
        config = Config(self.child)
        self.assertEqual([(rule.key, rule.value) for _, _, rule in config.rules],
                         [("include", name)])

    # @proves s-g6p8vr
    # {#ut-k7s4vx}
    def test_state_paths_and_app_scopes_remain_available_without_running_functions(self):
        self.write(self.local, [
            {"state(*)": {"state-file": "project-state"}},
            {"dir(child)": {"app(editor)": {"include": "function(missing)"}}},
        ])
        config = Config(self.child)
        self.assertIn(self.child.resolve() / "project-state", config.state_paths())
        self.assertTrue(config.has_app_rules("editor"))
        self.assertFalse(config.has_app_rules("viewer"))

    # @proves s-m4r7vc
    # {#ut-z3x8wv}
    def test_for_app_without_state_resolves_static_rules_without_calling_functions(self):
        self.write(self.local, [
            {"colors": {"bg": "blue"}},
            {"app(editor)": {"include": "function(missing)"}},
        ])
        settings = Config(self.project).for_app("editor")
        self.assertEqual(settings.color("working"), [("blue", None)])

    # @proves s-k8j2wf
    # {#ut-a6n9vp}
    def test_function_invocation_checks_both_app_and_directory_conditions(self):
        self.executable(self.themes.with_name("functions") / "working_theme",
                        "print('colors: {bg: teal}')\n")
        self.write(self.local, {"dir(child)": {"app(editor)": {
            "include": "function(working_theme)",
        }}})
        config = Config(self.child)
        self.assertEqual(config.for_app("editor", state="working").color("working"),
                         [("teal", None)])
        self.assertIsNone(config.for_app("viewer", state="working").color("working"))
        self.assertIsNone(Config(self.project).for_app("editor", state="working")
                          .color("working"))

    # @proves s-y3k5np
    # @proves s-d2y6hk
    # {#ut-h8q4zc}
    def test_function_results_are_cached_and_invocation_errors_name_the_include(self):
        self.write_rules_text("- label: project\n- include: function(generator)\n")
        target = self.themes.with_name("functions") / "generator"
        for body, error in ((None, "not installed"),
                            ("raise SystemExit(7)\n", "exit status 7")):
            with self.subTest(body=body):
                if body is not None:
                    self.executable(target, body)
                with self.assertRaisesRegex(ValueError,
                                            rf"\.tuicolors:4:.*generator.*{error}"):
                    Config(self.project).for_app("editor", state="working")
        log = self.root / "calls"
        self.executable(target, (
            f"with open({str(log)!r}, 'a') as log:\n"
            "    print('called', file=log)\n"
            "print('colors: {bg: teal}')\n"
        ))
        config = Config(self.project)
        for state in ("working", "working", "completed"):
            self.assertEqual(config.for_app("editor", state=state).color(state),
                             [("teal", None)])
        self.assertEqual(log.read_text().splitlines(), ["called", "called"])

    # @proves s-r9j5hq
    # @proves s-f8v6mw
    # @proves s-b5w7pz
    # {#ut-w2f6mn}
    def test_function_receives_literal_arguments_writes_utf8_yaml_and_times_out(self):
        self.write(self.local, {"include": "function(generator)"})
        target = self.themes.with_name("functions") / "generator"
        self.executable(target, (
            "import json\n"
            "import sys\n"
            "result = [{'arguments': sys.argv[1:]}, {'description': 'café'}]\n"
            "print(json.dumps(result, ensure_ascii=False))\n"
        ))
        directory = self.project / "child & space"
        directory.mkdir()
        state = "working $(exit 47)"
        app = Config(directory).for_app("editor", state=state)
        self.assertEqual(app.values["arguments"].value,
                         [str(directory.resolve()), "editor", state])
        self.assertEqual(app.values["description"].value, "café")
        self.executable(target, "from time import sleep\nsleep(10)\n")
        with self.assertRaisesRegex(ValueError, r"generator.*timed out.*2 second"):
            Config(directory).for_app("editor", state=state)

    # @proves s-q4m9vk
    # @proves s-t8m2hv
    # {#ut-y4k6nv}
    def test_function_registry_tracks_candidates_and_prefers_personal_execution(self):
        name = "directory"
        brew = self.root / "brew"
        personal = self.root / "xdg" / "tuicolors" / "functions" / name
        packaged = brew / "share" / "tuicolors" / "functions" / name
        linked = self.executable(brew / "Cellar/example/1/share/tuicolors/functions/directory",
                                 "print('colors: {bg: green}')\n")
        packaged.parent.mkdir(parents=True)
        packaged.symlink_to(linked)
        self.write(self.local, {"include": f"function({name})"})

        def background(config):
            return config.for_app("editor", state="working").color("working")

        with patch.dict("os.environ", {
            "TUICOLORS_HOMEBREW_PREFIX": str(brew),
            "XDG_CONFIG_HOME": str(self.root / "xdg"),
        }):
            config = Config(self.project)
            self.assertIn(personal, config.themes.stamps)
            self.assertEqual(config.themes.stamps[personal][1], None)
            self.assertIn(packaged, config.themes.stamps)
            self.assertEqual(background(config), [("green", None)])
            self.executable(personal, "print('colors: {bg: teal}')\n")
            personal_config = Config(self.project)
            self.assertEqual(background(personal_config), [("teal", None)])
            personal.chmod(0o644)
            fallback_config = Config(self.project)
            self.assertEqual(background(fallback_config), [("green", None)])
            self.assertNotEqual(personal_config.themes.stamps[personal],
                                fallback_config.themes.stamps[personal])
            packaged.unlink()
            self.assertIn("theme.lighter.colors.bg",
                          Config(self.project).for_app("editor", state="working").values)

    # @proves s-q7b3zk
    # @proves s-n7v3jd
    # @proves s-w6k2yb
    # {#ut-g5w2kv}
    def test_registry_uses_xdg_and_homebrew_locations_without_searching_path(self):
        name = "theme_generator"
        brew = self.root / "brew"
        alternative = self.root / "other-brew"
        xdg = self.root / "xdg"
        self.executable(alternative / "share/tuicolors/functions" / name,
                        "print('colors: {bg: yellow}')\n")
        self.executable(self.project / name, "print('colors: {bg: red}')\n")
        self.executable(self.project / "tuicolors/functions" / name,
                        "print('colors: {bg: red}')\n")
        self.executable(self.project / "share/tuicolors/functions" / name,
                        "print('colors: {bg: red}')\n")
        self.write(self.local, {"include": f"function({name})"})
        with patch.dict("os.environ", {
            "TUICOLORS_HOMEBREW_PREFIX": str(brew),
            "HOMEBREW_PREFIX": str(alternative),
            "XDG_CONFIG_HOME": str(xdg),
            "PATH": str(self.project),
        }):
            config = Config(self.project)
            stamps = config.themes.stamps
            self.assertIn(xdg / "tuicolors/functions" / name, stamps)
            self.assertIn(brew / "share/tuicolors/functions" / name, stamps)
            self.assertNotIn(alternative / "share/tuicolors/functions" / name, stamps)
            self.assertIn(Path("/opt/homebrew/share/tuicolors/functions") / name,
                          stamps)
            self.assertIn(Path("/usr/local/share/tuicolors/functions") / name,
                          stamps)
            with self.assertRaisesRegex(ValueError, "not installed"):
                config.for_app("editor", state="working")
            relative = str(self.project.relative_to(ROOT))
            for invalid in ("", relative):
                with patch.dict("os.environ", {"TUICOLORS_HOMEBREW_PREFIX": invalid,
                                               "XDG_CONFIG_HOME": invalid}):
                    config = Config(self.project)
                    fallback = self.home / ".config/tuicolors/functions" / name
                    self.assertIn(fallback, config.themes.stamps)
                    settings = config.for_app("editor", state="working")
                    self.assertEqual(settings.color("working"), [("yellow", None)])

    # @proves s-v2k7jr
    # @proves s-c8q4jn
    # @proves s-d2y6hk
    # {#ut-t6w3bx}
    def test_function_errors_name_the_include_and_explain_invalid_output(self):
        registry = self.themes.with_name("functions")
        self.write_rules_text("- label: project\n- include: function(generator)\n")
        cases = [
            ("print(123)\n", "mapping or sequence"),
            ("print('include: theme(default)')\n", "include"),
            ("print('app(editor): {theme: default}')\n", "include"),
            ("print('state(*): {state-file: out}')\n", "state-file"),
            ("print('colors: {bg: }')\n", "has no color"),
        ]
        for body, error in cases:
            with self.subTest(body=body):
                self.executable(registry / "generator", body)
                config = Config(self.project)
                with self.assertRaisesRegex(ValueError,
                                            rf"\.tuicolors:4:.*generator.*{error}"):
                    config.for_app("editor", state="working")

    # @proves s-j7w4nz
    # @proves s-k2q9my
    # {#ut-r9p7hj}
    def test_directory_function_generates_deterministic_contrasting_palettes(self):
        self.write(self.local, {"include": "function(directory)"})
        names = ("garden", "ocean", "sunset", "space", "unknown-project")
        for name in names:
            path = self.project / name
            path.mkdir()
            config = Config(path)
            first = config.for_app("editor", state="working")
            for variant in ("lighter", "darker"):
                prefix = f"theme.{variant}"
                background = first.values[f"{prefix}.colors.bg"].value
                foreground = first.values[f"{prefix}.colors.font"].value
                self.assertGreaterEqual(contrast_ratio(background, foreground), 4.5)
                for color in ("black", "red", "green", "yellow", "blue", "purple", "cyan", "white"):
                    entry = f"{prefix}.palette.{color}"
                    pair = [first.values[f"{entry}.{channel}"].value
                            for channel in ("bg", "font")]
                    self.assertGreaterEqual(contrast_ratio(*pair), 4.5)
                    self.assertGreaterEqual(contrast_ratio(background, pair[1]), 4.5)

    # @proves s-u5q7px
    # @proves s-a7m2zr
    # {#ut-x8f9bp}
    def test_directory_function_has_two_ordered_variants_independent_of_app_and_state(self):
        self.write(self.local, {"include": "function(directory)"})
        backgrounds = set()
        for name in ("ocean", "forest", "lavender", "unknown-project"):
            path = self.project / name
            path.mkdir()
            working = Config(path).for_app("editor", state="working")
            completed = Config(path).for_app("viewer", state="completed")
            self.assertEqual({key: rule.value for key, rule in working.values.items()},
                             {key: rule.value for key, rule in completed.values.items()})
            dark, light = (working.values[f"theme.{variant}.colors.bg"].value
                           for variant in ("darker", "lighter"))
            self.assertLess(relative_luminance(color_channels(dark)),
                            relative_luminance(color_channels(light)))
            backgrounds.add(dark)
        self.assertEqual(len(backgrounds), 4)

    # @proves s-e2h8kp
    # {#ut-m2j6rf}
    def test_directory_variants_define_both_channels_of_every_ansi_role(self):
        self.write(self.local, {"include": "function(directory)"})
        app = Config(self.project).for_app("editor", state="working")
        colors = ("black", "red", "green", "yellow", "blue", "purple", "cyan", "white")
        for variant in ("darker", "lighter"):
            prefix = f"theme.{variant}.palette."
            expected = {f"{prefix}{name}.{channel}" for name in colors
                        for channel in ("bg", "font")}
            self.assertEqual({key for key in app.values if key.startswith(prefix)},
                             expected)

    # @proves s-q9f4mz
    # @proves s-h6v3jx
    # @proves s-c4b9yp
    # @proves s-n2p7kw
    # {#ut-z6r3pf}
    def test_directory_function_uses_color_words_and_normalizes_other_names(self):
        self.write(self.local, {"include": "function(directory)"})

        def background(name):
            path = self.project / name
            path.mkdir()
            app = Config(path).for_app("editor", state="working")
            return app.values["theme.lighter.colors.bg"].value

        def hue(name):
            color = (channel / 255 for channel in color_channels(background(name)))
            return 360 * rgb_to_hls(*color)[0]

        self.assertTrue(195 < hue("OceanTools") < 240)
        self.assertTrue(95 < hue("forest_app") < 155)
        self.assertTrue(250 < hue("@lavender-kit") < 300)
        self.assertAlmostEqual(hue("aqua"), hue("Aqua-helpers"))
        self.assertEqual(background("Qrp-Unit"), background("qrp_unit"))

    # @proves s-5c0069
    # {#ut-r6p2ws}
    def test_legacy_config_read_atomically_preserves_rule_order_and_data(self):
        self.write(self.local, {
            "app(editor)": {
                "status(working)": {"colors": {"bg": "blue", "font": "red"}},
                "state(working)": {"colors": {"bg": "green"}},
                "status(completed)": "$status(working)",
                "notes": {"status(working)": "leave this metadata key"},
            },
        }, legacy=True)
        replace = Path.replace
        lock = self.local.with_name(".tuicolors.lock")

        def replace_locked(temporary, target):
            self.assertEqual(temporary.parent, self.local.parent)
            self.assertEqual(target, self.local)
            with lock.open("a") as handle, self.assertRaises(BlockingIOError):
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return replace(temporary, target)

        with patch.object(Path, "replace", replace_locked):
            app = self.app()
        self.assertEqual(app.color("working"), [("green", None)])
        self.assertEqual(app.color("completed", channel="font"), [("red", None)])
        saved = yaml.safe_load(self.local.read_text(encoding="utf-8"))
        self.assertEqual(list(saved), ["version", "rules"])
        self.assertEqual(saved["version"], configuration.VERSION)
        self.assertEqual(saved["rules"], {"app(editor)": [
            {"state(working)": {"colors": {"bg": "blue", "font": "red"}}},
            {"state(working)": {"colors": {"bg": "green"}}},
            {"state(completed)": "$state(working)"},
            {"notes": {"status(working)": "leave this metadata key"}},
        ]})

    # @proves s-5c0064
    # @proves s-5c0065
    # @proves s-5c0066
    # @proves s-5c0067
    # {#ut-k6w9cf}
    def test_v5_migration_converts_references_and_preserves_unrelated_yaml(self):
        source = {"version": "4.1.0", "rules": {"app(editor)": {
            "status(working)": {"colors": {"bg": "blue"}},
            "state(working)": {"colors": {"font": "white"}},
            "status(completed)": "$status(working)",
            "memo": {"status(working)": "a literal key"},
            "description": "This uses the literal text $status(working)",
        }}, "allow-in-git": False}
        self.assertEqual(configuration.migrate_config_to_v5(source), {
            "version": "5.0.0",
            "rules": [{"app(editor)": [
                {"state(working)": {"colors": {"bg": "blue"}}},
                {"state(working)": {"colors": {"font": "white"}}},
                {"state(completed)": "$state(working)"},
                {"memo": {"status(working)": "a literal key"}},
                {"description": "This uses the literal text $status(working)"},
            ]}, {"allow-in-git": False}],
        })
        self.assertIn("status(working)", source["rules"]["app(editor)"])

    # @proves s-k7v4jp
    # @proves s-5c0063
    # @proves s-5c0071
    # {#ut-j3w9kf}
    def test_config_leaves_current_major_and_unknown_versions_intact(self):
        original = b"version: 5.0.9\nrules: {label: current}\n# retain\n"
        self.local.write_bytes(original)
        self.assertEqual(configuration.read_config(self.local), {"label": "current"})
        self.assertEqual(self.local.read_bytes(), original)
        for rejected in ("3.0.0", "6.0.0", "mistyped"):
            with self.subTest(version=rejected):
                self.write(self.local, {"version": rejected, "rules": {}}, legacy=True)
                original = self.local.read_bytes()
                with self.assertRaisesRegex(ValueError, rf"\.tuicolors.*{rejected}"):
                    configuration.read_config(self.local)
                self.assertEqual(self.local.read_bytes(), original)
        future = b"version: 6.0.0\nsettings: {label: new-format}\n"
        self.local.write_bytes(future)
        with self.assertRaisesRegex(ValueError, r"unsupported version.*6.0.0"):
            configuration.read_config(self.local)
        self.assertEqual(self.local.read_bytes(), future)
        self.write(self.local, {"version": "4.1.0", "rules": {
            "status(working)": {"colors": {"bg": "green"}},
        }}, legacy=True)
        self.assertEqual(configuration.read_config(self.local), {
            "state(working)": {"colors": {"bg": "green"}},
        })
        self.assertEqual(self.local.read_text().splitlines()[0], f"version: {configuration.VERSION}")
        self.local.write_text("version: 4.0.0\nstatus(working): {colors: {bg: blue}}\n")
        self.assertEqual(configuration.read_config(self.local), {
            "state(working)": {"colors": {"bg": "blue"}},
        })

    # @proves s-5c0068
    # {#ut-k9x5jc}
    def test_versioned_config_runs_each_registered_step(self):
        self.write(self.local, {"version": "3.1.0", "rules": {"foo": "red"}}, legacy=True)

        def advance(document):
            return {"version": "4.0.0", "rules": {
                "status(working)": {"colors": {"bg": document["rules"]["foo"]}},
            }}

        with patch.dict(configuration.CONFIG_MIGRATIONS, {3: advance}):
            self.assertEqual(self.app().color("working"), [("red", None)])
        self.assertEqual(yaml.safe_load(self.local.read_text())["version"], configuration.VERSION)

    # @proves s-5c0061
    # @proves s-5c0070
    # {#ut-g2d7rh}
    def test_config_migration_is_saved_only_with_a_valid_edit(self):
        self.write(self.local, {"status(working)": {"colors": {"bg": "blue"}}}, legacy=True)
        original = self.local.read_bytes()
        with self.assertRaisesRegex(ValueError, "missing"):
            update_config(self.project, lambda body: {**body, "include": "missing"})
        self.assertEqual(self.local.read_bytes(), original)
        update_config(self.project, lambda body: {**body, "label": "edited"})
        saved = yaml.safe_load(self.local.read_text())
        self.assertEqual(list(saved), ["version", "rules"])
        self.assertEqual(saved["version"], configuration.VERSION)
        self.assertEqual(saved["rules"], {
            "state(working)": {"colors": {"bg": "blue"}}, "label": "edited",
        })

    # @proves s-5c0061
    # {#ut-f7j4vp}
    def test_serialized_config_has_release_header_and_ordered_rules(self):
        body = [{"state(working)": {"colors": {"bg": "blue"}}},
                {"state(working)": {"colors": {"font": "white"}}}]
        text = configuration.serialize_config(body)
        self.assertEqual(text.splitlines()[:2], [f"version: {configuration.VERSION}", "rules:"])
        self.assertEqual(yaml.safe_load(text), {"version": configuration.VERSION, "rules": body})

    # @proves s-5c0073
    # {#ut-z4r8hw}
    def test_legacy_theme_rules_and_references_load_without_rewriting_theme(self):
        legacy = self.themes / "legacy"
        source = (b"status(working): {colors: {bg: blue, font: white}}\n"
                  b"status(completed): '$status(working)'\n")
        legacy.write_bytes(source)
        self.write(self.local, {"include": "legacy"})
        self.assertEqual(self.app().color("completed"), [("blue", None)])
        self.assertEqual(legacy.read_bytes(), source)

    # @proves s-v8m4qa
    # @proves s-f4d2nk
    # @proves s-5c0008
    # {#ut-s4y7bc}
    def test_idle_timeouts_follow_directory_and_app_scopes(self):
        self.assertEqual(self.app().idle_timeouts, ())
        self.write(self.home_config, {"timeouts": {"idle": [120000, 600000]}})
        self.write(self.local, {
            "app(editor)": {"timeouts": {"idle": [125, 700]}},
            "dir(child)": {"app(editor)": {"timeouts": {"idle": []}}},
            "app(viewer)": {"timeouts": {"other": 100}},
        })
        self.assertEqual(self.app().idle_timeouts, (.125, .7))
        self.assertEqual(self.app(directory=self.child).idle_timeouts, ())
        self.assertEqual(self.app("viewer", self.child).idle_timeouts,
                         (120.0, 600.0))
        configuration.set_scoped_variable(
            self.project, "*", "editor", "*", "timeouts.idle", [950],
        )
        configuration.set_scoped_variable(
            self.project, "*", "editor", "working", "colors.bg", "blue",
        )
        self.assertEqual(self.app().idle_timeouts, (.95,))
        configuration.clear_scoped_variable(
            self.project, "*", "editor", "*", "timeouts.idle",
        )
        self.assertEqual(self.app().idle_timeouts, (120.0, 600.0))

    # @proves s-5c0003
    # {#ut-j2k7vm}
    def test_status_accepts_idle_thresholds_and_checks_their_location(self):
        source = "state(blocked):\n  timeouts:\n    idle: "
        self.write_rules_text(source + "[900, 1800]\n")
        self.assertEqual(self.app().idle_timeouts_for("blocked"), (.9, 1.8))
        self.write_rules_text(source + "[900, 900]\n")
        with self.assertRaisesRegex(
            ValueError, r"\.tuicolors:5:.*timeouts\.idle.*increasing",
        ):
            self.app()

    # @proves s-5c0004
    # @proves s-5c0005
    # @proves s-5c0006
    # @proves s-5c0007
    # {#ut-f8h3nq}
    def test_status_timeout_resolution_follows_scopes_order_and_family(self):
        self.assertEqual(self.app().idle_timeouts_for("blocked"), ())
        self.write(self.home_config, {"state(working)": {
            "timeouts": {"idle": [250]},
        }})
        self.assertEqual(self.app("zsh").idle_timeouts_for("working-build"),
                         (.25,))
        self.assertEqual(self.app("zsh").idle_timeouts_for(
            "working-build-interacted", fallback=False,
        ), ())
        self.assertEqual(self.app().idle_timeouts_for("working-build"), ())

        self.write(self.local, {"app(zsh)": [
            {"timeouts": {"idle": [1000]}},
            {"state(working-*)": {"timeouts": {"idle": [500]}}},
            {"state(working-build)": {"timeouts": {"idle": []}}},
            {"state(working-build-interacted)": {
                "timeouts": {"idle": [600, 1200]},
            }},
            {"state(blocked)": {"timeouts": {"idle": [700]}}},
            {"dir(child)": {"timeouts": {"idle": [800]}}},
        ]})
        app = self.app("zsh")
        self.assertEqual(app.idle_timeouts, (1.0,))
        self.assertEqual(app.idle_timeouts_for("working-build"), ())
        self.assertEqual(app.idle_timeouts_for("working-test"), (.5,))
        self.assertEqual(app.idle_timeouts_for(
            "working-test-interacted", fallback=False,
        ), (.5,))
        self.assertEqual(app.idle_timeouts_for(
            "working-build-interacted", fallback=False,
        ), (.6, 1.2))
        self.assertEqual(app.idle_timeouts_for("blocked"), (.7,))
        self.assertEqual(app.idle_timeouts_for("completed"), (1.0,))
        self.assertEqual(app.idle_timeouts_for(
            "completed-interacted", fallback=False,
        ), (1.0,))
        self.assertEqual(
            self.app("zsh", self.child).idle_timeouts_for("blocked"), (.8,),
        )

    # @proves s-5c0047
    # {#ut-k9x4hn}
    def test_setting_status_timeouts_preserves_app_wide_values(self):
        self.write(self.local, {"app(editor)": {"timeouts": {"idle": [1000]}}})
        configuration.set_scoped_variable(
            self.project, "*", "editor", "*", "timeouts.idle", [1500],
            state_explicit=True,
        )
        configuration.set_scoped_variable(
            self.project, "*", "editor", "blocked", "timeouts.idle", [2000],
        )
        app = self.app()
        self.assertEqual(app.idle_timeouts, (1.0,))
        self.assertEqual(app.idle_timeouts_for("completed"), (1.5,))
        self.assertEqual(app.idle_timeouts_for("blocked"), (2.0,))

    # @proves s-5c0049
    # {#ut-j5r8hv}
    def test_clearing_status_timeouts_restores_inherited_values(self):
        self.write(self.local, {"dir(*)": {"app(editor)": {
            "timeouts": {"idle": [1000]},
            "state(*)": {"timeouts": {"idle": [1500]}},
            "state(blocked)": {"timeouts": {"idle": [2000]}},
        }}})
        configuration.clear_scoped_variable(
            self.project, "*", "editor", "blocked", "timeouts.idle",
        )
        self.assertEqual(self.app().idle_timeouts_for("blocked"), (1.5,))
        configuration.clear_scoped_variable(
            self.project, "*", "editor", "*", "timeouts.idle",
            state_explicit=True,
        )
        self.assertEqual(self.app().idle_timeouts_for("blocked"), (1.0,))
        self.assertEqual(self.app().idle_timeouts, (1.0,))

    # @proves s-b6r7wp
    # {#ut-j6n3tf}
    def test_invalid_idle_timeouts_report_the_field_location(self):
        for value in ("20", "[5, 5]", "[10, 5]", "[0]", "[-1]", "[true]",
                      "[.inf]", "[.nan]", "['20']"):
            with self.subTest(value=value):
                self.write_rules_text("app(editor):\n  timeouts:\n    idle: " + value + "\n")
                with self.assertRaisesRegex(
                    ValueError, r"\.tuicolors:5:.*timeouts\.idle.*increasing",
                ):
                    self.app()

    # @proves s-5c0009
    # {#ut-w6n2gm}
    def test_strict_status_colors_only_apply_matching_globs(self):
        self.write(self.home_config, {
            "state(blocked*)": {"colors": {"bg": "red", "font": "white"}},
            "state(working)": {"colors": {"font": "green"}},
        })
        self.write(self.local, {
            "state(blocked-interacted)": {"colors": {"bg": "blue"}},
            "state(blocked)": {"colors": {"bg": "gold"}},
        })
        app = self.app("zsh")
        self.assertEqual(app.color("blocked-interacted", fallback=False),
                         [("blue", None)])
        self.assertEqual(app.color("blocked-interacted", channel="font",
                                   fallback=False), [("white", None)])
        self.assertEqual(app.color("blocked-idle", fallback=False),
                         [("red", None)])
        self.assertIsNone(app.color("working-build-idle", channel="font",
                                    fallback=False))
        self.assertEqual(app.color("working-build", channel="font"),
                         [("green", None)])

    # @proves s-5c0010
    # {#ut-g7x5dn}
    def test_strict_status_visuals_only_apply_matching_globs(self):
        self.write(self.home_config, {
            "state(blocked*)": {"cursor": {"colors": {"bg": "pink"}}},
        })
        self.write(self.local, {
            "state(blocked-interacted)": {"cursor": {"shape": "block"}},
            "state(blocked)": {"cursor": {"shape": "bar"}},
            "state(working)": {"cursor": {"colors": {"font": "green"}}},
            "state(completed)": {"selection": {"colors": {"bg": "white"}}},
        })
        app = self.app("zsh")
        self.assertEqual(app.visuals("blocked-interacted", fallback=False), {
            "cursor.shape": "block", "cursor.colors.bg": [("pink", None)],
        })
        self.assertEqual(app.visuals("working-build-idle", fallback=False), {})
        self.assertEqual(app.visuals("working-build"), {
            "cursor.colors.font": [("green", None)],
            "selection.colors.bg": [("white", None)],
        })
        self.assertEqual(app.visuals("blocked-interacted",
                                     exact_pattern=True), {
            "cursor.shape": "block",
        })

    # @proves s-q6v2zc
    # @proves s-5c0012
    # @proves s-5c0013
    # {#ut-c8h5td}
    def test_variant_color_sequences_leave_status_visuals_independent(self):
        self.write(self.local, {
            "theme": {
                "lighter": {"colors": {"bg": ["red", "gold"], "font": "navy"},
                            "cursor": {"shape": "block"}},
                "darker": {"colors": {"bg": "blue", "font": "pink"},
                           "cursor": {"shape": "underline"}},
            },
            "state(blocked)": {
                "colors": ["$theme.lighter", 900, "$theme.darker"],
                "cursor": {"shape": "bar"},
            },
            "state(blocked-interacted)": {"colors": "$theme.darker.colors"},
        })
        app = self.app()
        frames = app.color("blocked")
        self.assertEqual(frames[0][0].frames, (("red", .5), ("gold", .5)))
        self.assertEqual(frames[0][1], .9)
        self.assertEqual(frames[1], ("blue", .5))
        self.assertEqual(app.color("blocked", channel="font"),
                         [("navy", .9), ("pink", .5)])
        self.assertEqual(app.visuals("blocked"), {"cursor.shape": "bar"})
        self.assertEqual(app.color("blocked-interacted"), [("blue", None)])
        self.assertEqual(app.color("blocked-interacted", channel="font"),
                         [("pink", None)])
        self.assertEqual(app.visuals("blocked-interacted"), {})

    # @proves s-5c0031
    # @proves s-5c0032
    # @proves s-5c0033
    # {#ut-p9j2fk}
    def test_scalar_status_alias_copies_resolved_fields_and_reports_cycles(self):
        self.write(self.home_config, {
            "state(blocked-idle)": "$state(blocked)",
            "state(blocked-idle-1)": "$state(blocked-idle)",
            "state(visual-only-alias)": "$state(visual-only)",
        })
        self.write(self.local, {
            "state(blocked)": {
                "colors": {"bg": ["navy", 350, "blue"]},
                "cursor": {"shape": "bar", "colors": {"bg": "white"}},
                "palette": {"red": {"font": "red"}},
            },
            "state(visual-only)": {"cursor": {"shape": "underline"}},
            "state(cycle-a)": "$state(cycle-b)",
            "state(cycle-b)": "$state(cycle-a)",
        })
        app = self.app()
        for state in ("blocked-idle", "blocked-idle-1"):
            self.assertEqual(app.color(state), [("navy", .35), ("blue", .5)])
            self.assertIsNone(app.color(state, channel="font"))
            self.assertEqual(app.visuals(state), {
                "cursor.shape": "bar", "cursor.colors.bg": [("white", None)],
                "palette.red.font": [("red", None)],
            })
        self.assertIsNone(app.color("visual-only-alias"))
        self.assertEqual(app.visuals("visual-only-alias"),
                         {"cursor.shape": "underline"})
        for inspect in (app.color, app.visuals):
            with self.assertRaisesRegex(ValueError,
                                        r"\.tuicolors:\d+:.*circular.*reference"):
                inspect("cycle-a")

    # @proves s-l4p8mz
    # {#ut-q8m2kz}
    def test_prefix_state_aliases_keep_the_matched_suffix(self):
        self.write(self.local, {
            "state(starting*)": "$state(ready*)",
            "state(ready)": {"colors": {"bg": "navy"}},
            "state(ready-child)": {
                "colors": {"bg": "teal", "font": "white"},
                "cursor": {"shape": "bar"},
            },
            "state(ready-loop)": "$state(starting-loop)",
        })
        app = self.app()
        self.assertEqual(app.color("starting"), [("navy", None)])
        self.assertEqual(app.color("starting-child"), [("teal", None)])
        self.assertEqual(app.color("starting-child", channel="font"), [("white", None)])
        self.assertEqual(app.visuals("starting-child"), {"cursor.shape": "bar"})
        for inspect in (app.color, app.visuals):
            with self.assertRaisesRegex(ValueError, "circular state reference"):
                inspect("starting-loop")
        self.write(self.local, {"state(starting)": "$state(ready*)"})
        with self.assertRaisesRegex(ValueError, "state prefix ending in"):
            self.app()

    # @proves s-z5q8mf
    # @proves s-f4m9vr
    # @proves s-n8q2kh
    # {#ut-j6r9cm}
    def test_launch_aliases_migrate_once_and_preserve_overrides(self):
        home_rules = [{"app(*)": {
            "state(completed)": {"colors": {"bg": "navy", "font": "white"}},
            "state(completed-notice)": {"colors": {"bg": "teal"},
                                        "cursor": {"shape": "bar"}},
        }}, {"app(editor)": {"state(launched)": {"colors": {"bg": "green"}}}}]
        self.write(self.home_config, {"version": "5.0.1", "rules": home_rules}, legacy=True)
        self.write(self.local, {"version": "5.0.1", "rules": {"app(editor)": {
            "state(launched)": {"colors": {"bg": "red"},
                                "cursor": {"shape": "underline"}},
        }}}, legacy=True)
        project_before = self.local.read_bytes()
        editor = self.app()
        viewer = self.app("viewer")
        self.assertEqual(self.local.read_bytes(), project_before)
        expected_defaults = [
            {"state(launched)": "$state(completed)"},
            {"state(launched*)": "$state(completed*)"},
        ]
        self.assertEqual(yaml.safe_load(self.home_config.read_text()), {
            "version": configuration.VERSION, "rules": [*expected_defaults, *home_rules],
        })
        self.assertEqual(viewer.color("launched"), [("navy", None)])
        self.assertEqual(editor.color("launched"), [("red", None)])
        self.assertEqual(editor.color("launched", channel="font"), [("white", None)])
        self.assertEqual(editor.visuals("launched"), {"cursor.shape": "underline"})
        self.assertEqual(editor.color("launched-notice"), [("teal", None)])
        self.assertEqual(editor.visuals("launched-notice"), {"cursor.shape": "bar"})
        self.write(self.home_config, home_rules)
        home_before = self.home_config.read_bytes()
        self.assertIsNone(self.app("viewer").color("launched", fallback=False))
        self.assertEqual(self.home_config.read_bytes(), home_before)

        custom = {"state(launched)": {"colors": {"bg": "blue"}}}
        self.write(self.home_config, {"version": "5.0.1", "rules": [*home_rules, custom]},
                   legacy=True)
        self.assertEqual(configuration.read_config(self.home_config),
                         [expected_defaults[1], *home_rules, custom])

    # @proves s-d6n4qp
    # {#ut-v8j5qc}
    def test_distinguishes_scoped_app_rules_from_generic_configuration(self):
        self.write(self.home_config, {"app(*)": {"state(working)": {"colors": {"bg": "black"}}}})
        self.write(self.local, {"dir(child)": {"app(ed*)": {"label": "app"}}})
        self.assertFalse(Config(self.project).has_app_rules("editor"))
        config = Config(self.child)
        self.assertTrue(config.has_app_rules("editor"))
        self.assertFalse(config.has_app_rules("viewer"))

    # @proves s-5c0045
    # @proves s-v6b2n5
    # @proves s-a9q5f2
    # @proves s-5c0072
    # {#ut-j5dy8q}
    def test_scoped_field_parser_preserves_globs_and_enforces_order(self):
        split = configuration.split_field_path
        self.assertEqual(split("dir(.config/project*).app(ed*).state(active).colors.bg"), (
            {"dir": ".config/project*", "app": "ed*", "state": "active"},
            "colors.bg",
        ))
        self.assertEqual(split("app(ed*).state(active)"), (
            {"app": "ed*", "state": "active"}, "",
        ))
        self.assertEqual(split("theme.lighter.colors.bg"), ({}, "theme.lighter.colors.bg"))
        self.assertEqual(split("dir(/tmp/project).colors", allow_absolute_directory=True), (
            {"dir": "/tmp/project"}, "colors",
        ))
        for invalid in ("app(editor).dir(*).colors", "state(foo).app(editor).colors",
                        "app(ed).app(other).colors", "dir().colors", "dir(*)..colors",
                        "dir(*).", "app(editor.colors", "colors.app(editor)",
                        "dir(/tmp/project).colors", "status(working).colors"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                split(invalid)

    # @proves s-5c0044
    # @proves s-5c0046
    # @proves s-a6x8m3
    # @proves s-h8g4t5
    # @proves s-5c0025
    # {#it-y4qr7m}
    def test_scoped_writes_reuse_equivalent_paths_and_keep_prior_fields(self):
        self.write(self.local, {
            "theme": {"lighter": {"colors": {"bg": "teal", "font": "white"}}},
            "app(editor)": {"state(working)": {"cursor": {"shape": "bar"}}},
        })
        write = configuration.set_scoped_variable
        write(self.project, "*", "editor", "working", "colors", "$theme.lighter")
        saved = configuration.read_config(self.local)
        self.assertNotIn("app(editor)", saved)
        state = saved["dir(*)"]["app(editor)"]["state(working)"]
        self.assertEqual(state["colors"], "$theme.lighter")
        self.assertEqual(state["cursor"], {"shape": "bar"})
        write(self.project, "*", "editor", "*", "accent", "blue")
        write(self.project, "*", "editor", "working", "colors.bg", "$accent")
        app = self.app()
        self.assertEqual(app.color("working"), [("blue", None)])
        self.assertEqual(app.color("working", channel="font"), [("white", None)])
        self.assertEqual(app.visuals("working"), {"cursor.shape": "bar"})

    # @proves s-a6x8m3
    # {#ut-z5gn3r}
    def test_canonicalizing_touched_rules_preserves_interleaved_precedence(self):
        source = [
            {"app(editor)": {"dir(*)": {"colors": {"bg": "red"}}}},
            {"app(*)": {"state(working)": {"colors": {"bg": "blue"}}}},
            {"dir(*)": {"app(editor)": {"state(working)": {"colors": {"font": "pink"}}}}},
            {"app(editor)": {"dir(child)": {"colors": {"font": "white"}}}},
        ]
        self.write(self.local, source)
        before = [self.app(directory=path).color("working", channel=channel)
                  for path in (self.project, self.child) for channel in ("bg", "font")]
        canonical = configuration.canonical_edit_scopes(source, "*")
        self.assertEqual(canonical[-1], source[-1])
        self.assertEqual([next(iter(row)) for row in canonical[0]["dir(*)"]],
                         ["app(editor)", "app(*)", "app(editor)"])
        self.write(self.local, canonical)
        after = [self.app(directory=path).color("working", channel=channel)
                 for path in (self.project, self.child) for channel in ("bg", "font")]
        self.assertEqual(after, before)

    # @proves s-5c0015
    # @proves s-5c0017
    # @proves s-5c0021
    # @proves s-6crx8k
    # @proves s-gb3d4v
    # @proves s-5c0022
    # @proves s-k5uf2c
    # @proves s-x8bp6t
    # {#it-q2t9w5}
    def test_status_visuals_cascade_independently_with_family_and_resets(self):
        self.write(self.home_config, {
            "state(working)": {"wallpaper": "images/working.png"},
            "state(completed)": {"shader": "7-mono_tint"},
        })
        self.write(self.local, {"app(zsh)": [
            {"state(working*)": {"cursor": {"shape": "blinking   underline"}}},
            {"state(working-compile)": {"cursor": {"shape": None}}},
            {"state(error)": {"wallpaper": "~/images/failed.png"}},
            {"state(idle)": {"cursor": None, "shader": None}},
        ]})
        app = self.app("zsh", self.child)
        self.assertEqual(app.visuals("working-test"), {
            "cursor.shape": "blinking underline",
            "wallpaper": str(self.home / "images/working.png"),
            "shader": "7-mono_tint",
        })
        self.assertIsNone(app.visuals("working-compile")["cursor.shape"])
        self.assertEqual(app.visuals("error-build")["wallpaper"],
                         str(self.home / "images/failed.png"))
        self.assertEqual(app.visuals("working*", exact_pattern=True), {
            "cursor.shape": "blinking underline",
        })
        self.assertEqual(app.visuals("working-compile", exact_pattern=True), {
            "cursor.shape": None,
        })
        self.assertEqual(app.visuals("idle"), {
            "cursor.shape": None, "cursor.colors.bg": None,
            "cursor.colors.font": None, "shader": None,
        })
        self.assertEqual(self.app().visuals("other"), {"shader": "7-mono_tint"})

    # @proves s-gb3d4v
    # @proves s-5c0022
    # @proves s-5c0021
    # @proves s-6crx8k
    # @proves s-k5uf2c
    # @proves s-q7bn5r
    # @proves s-5c0020
    # {#ut-w8p3h9}
    def test_visual_selection_checks_the_status_its_family_then_completed(self):
        self.write(self.local, {
            "state(completed)": {"shader": "glow", "wallpaper": "assets/day.png",
                                  "colors": {"bg": "red"}},
            "state(working)": "$theme.work",
            "theme": {"work": {"cursor": {"shape": "bar", "colors": {"bg": "blue"}}}},
            "state(working-build)": {"shader": None},
        })
        self.write(self.child / ".tuicolors", {"theme": {"work": {
            "cursor": {"colors": {"bg": ["$state(completed).colors.bg", 400, "white"]}},
        }}})
        app = self.app("zsh", self.child)
        working = {"cursor.shape": "bar", "wallpaper": str(self.project / "assets/day.png"),
                   "cursor.colors.bg": [("red", 0.4), ("white", 0.5)]}
        self.assertEqual(app.visuals("working-test"), {
            **working, "shader": "glow",
        })
        self.assertEqual(app.visuals("working-build"), {
            **working, "shader": None,
        })
        self.assertEqual(app.visuals("working-build", exact_pattern=True), {
            "shader": None,
        })

    # @proves s-c7hf2z
    # @proves s-n4ga8p
    # @proves s-t6qp3h
    # @proves s-z3dr9v
    # @proves s-q7bn5r
    # @proves s-r6av8x
    # {#ut-r4c9kh}
    def test_visual_color_aliases_use_the_final_theme_and_preserve_other_fields(self):
        self.write(self.home_config, {
            "theme": {"lighter": {"colors": {"bg": "teal", "font": "white"}}},
            "state(working)": [
                {"colors": {"bg": "red", "font": "yellow"}},
                {"cursor": {"shape": "bar"}},
                {"cursor": "$theme.lighter"},
                {"selection": "$theme.lighter"},
                {"cursor": {"colors": {"bg": ["blue", 300, "green"]}}},
            ],
        })
        self.write(self.local, {"theme": {"lighter": {"colors": {"font": "pink"}}}})
        app = self.app()
        self.assertEqual(app.visuals("working"), {
            "cursor.shape": "bar",
            "cursor.colors.bg": [("blue", 0.3), ("green", 0.5)],
            "cursor.colors.font": [("pink", None)],
            "selection.colors.bg": [("teal", None)],
            "selection.colors.font": [("pink", None)],
        })
        self.assertEqual(app.color("working"), [("red", None)])
        self.assertEqual(app.color("working", channel="font"), [("yellow", None)])

    # @proves s-5c0017
    # {#ut-n9c4v8}
    def test_shader_name_accepts_only_lowercase_extension_identifiers(self):
        self.assertEqual(shader_name("7-mono_tint"), "7-mono_tint")
        for name in ("../untrusted", "Uppercase", "-relative", "", False):
            with self.subTest(name=name), self.assertRaises(ValueError):
                shader_name(name)

    # @proves s-5c0016
    # @proves s-v9k3fy
    # @proves s-c4x9jy
    # {#ut-t4d7k2}
    def test_title_substitution_applies_to_each_supplied_original(self):
        title = r"s#(job)/#\1 & \& \##g"
        working = TitleSubstitution.parse(title)
        self.assertEqual(working.source, title)
        self.assertEqual(working.apply("job/job/"), "job job/ & #job job/ & #")
        self.assertEqual(working.apply("pending"), "pending")
        self.assertEqual(TitleSubstitution.parse("s/job/task/").apply("job job"),
                         "task job")
        self.assertEqual(working, TitleSubstitution.parse(title))

    # @proves s-w8k3yn
    # @proves s-5c0020
    # @proves s-q7bn5r
    # {#it-c9r4x6}
    def test_whole_variant_inherits_visuals_and_resolves_cursor_color_late(self):
        self.write(self.themes / "profile.yml", {"theme": {"work": {
            "wallpaper": "assets/work.png",
            "cursor": {"shape": "bar", "colors": {"bg": "green"}},
        }}})
        self.write(self.local, [
            {"state(working)": "$theme.work"},
            {"include": "profile"},
            {"state(completed)": {"colors": {"bg": "blue", "font": "white"}}},
        ])
        self.write(self.child / ".tuicolors", {"theme": {"work": {
            "cursor": {"colors": {"bg": ["$state(completed).colors.bg", 400,
                                         "$state(completed).colors.font"]}},
        }}})
        settings = self.app(directory=self.child).visuals("working")
        self.assertEqual(settings, {
            "wallpaper": str(self.themes / "assets/work.png"),
            "cursor.shape": "bar",
            "cursor.colors.bg": [("blue", 0.4), ("white", 0.5)],
        })

    # @proves s-5c0015
    # @proves s-w8k3yn
    # @proves s-b2wn6f
    # @proves s-j9sv3h
    # @proves s-x8bp6t
    # @proves s-v5ma2y
    # @proves s-6crx8k
    # {#ut-w5k8h3}
    def test_visual_fields_parse_paths_and_cursor_values_from_their_rules(self):
        def parse(key, value):
            origin = Rule(key, value, self.local, None, (), None)
            return {name: entry.value for name, entry in
                    visual_fields(origin, "state(working)").items()}

        self.assertEqual(parse("wallpaper", "images/app.png"), {
            "wallpaper": str(self.project / "images/app.png"),
        })
        self.assertEqual(parse("wallpaper", "~/images/app.png"), {
            "wallpaper": str(self.home / "images/app.png"),
        })
        cursor = parse("cursor", {"shape": "blinking bar", "colors": {
            "bg": ["blue", 250, "default"], "font": "yellow",
        }})
        self.assertEqual(cursor["cursor.shape"], "blinking bar")
        self.assertEqual(cursor["cursor.colors.bg"].expand(),
                         [("blue", 0.25), (None, 0.5)])
        self.assertEqual(cursor["cursor.colors.font"].expand(), [("yellow", None)])
        selection = parse("selection", {"colors": {
            "bg": "teal", "font": ["black", 200, "white"],
        }})
        self.assertEqual(selection["selection.colors.bg"].expand(), [("teal", None)])
        self.assertEqual(selection["selection.colors.font"].expand(),
                         [("black", 0.2), ("white", 0.5)])
        self.assertEqual(parse("cursor", None), {
            "cursor.shape": None, "cursor.colors.bg": None,
            "cursor.colors.font": None,
        })
        self.assertEqual(parse("cursor", {"colors": None}), {
            "cursor.colors.bg": None, "cursor.colors.font": None,
        })
        selection_defaults = {"selection.colors.bg": None, "selection.colors.font": None}
        self.assertEqual(parse("selection", None), selection_defaults)
        self.assertEqual(parse("selection", {"colors": None}), selection_defaults)

    # @proves s-r5twq8
    # {#ut-v8f2p4}
    def test_invalid_visual_names_the_yaml_location_and_field(self):
        for key, value in (
            ("wallpaper", False), ("shader", "../untrusted"),
            ("title", False), ("title", "s/x/y/e"), ("title", r"s/(x)/\2/"),
            ("title", "s9x9y9"), ("title", "s/x/\x00/"),
            ("title", "s/x/\x1b/"), ("title", "s/x/\x7f/"),
            ("cursor", False),
            ("cursor", {"shape": "triangle"}),
            ("cursor", {"shape": False}),
            ("cursor", {"color": "not-a-color"}),
            ("cursor", {"colors": {"bg": "not-a-color"}}),
            ("selection", {"colors": {"font": "not-a-color"}}),
            ("selection", {"colors": False}),
        ):
            with self.subTest(key=key, value=value):
                self.write(self.local, {"state(working)": {key: value}})
                members = [key]
                while isinstance(value, dict):
                    name, value = next(iter(value.items()))
                    members.append(name)
                field = r"\.".join(members)
                with self.assertRaisesRegex(
                    ValueError, rf"\.tuicolors:\d+: state\(working\)\.{field}",
                ):
                    self.app().visuals("working")

    # @proves s-tc0010
    # {#ut-f4d7xm}
    def test_read_yaml_decodes_configuration_as_utf8(self):
        self.local.write_bytes("label: lumière\n".encode("utf-8"))
        self.assertEqual(read_yaml(self.local), {"label": "lumière"})

    # @proves s-tc0011
    # @proves s-tc0033
    # @proves s-tc0192
    # {#ut-p6x9vk}
    def test_home_precedes_root_and_ancestor_documents(self):
        self.write(self.home_config, {
            "app(editor)": {"first": "blue", "inherited": "yellow"},
        })
        self.write(self.root / ".tuicolors", {"app(editor)": {"first": "red"}})
        self.write(self.local, {"color-working": "teal"})
        self.write(self.child / ".tuicolors", {
            "app(editor)": {"first": "green"},
        })
        config = Config(self.child)
        self.assertEqual(config.sources, [
            self.home_config, self.root / ".tuicolors", self.local,
            self.child / ".tuicolors",
        ])
        editor = config.for_app("editor")
        self.assertEqual(editor.values["first"].value, "green")
        self.assertEqual(editor.values["inherited"].value, "yellow")
        self.assertEqual(config.for_app("codex").color("working"), [("teal", None)])
        self.assertFalse(config.home_allow_in_git)
        self.write(self.home_config, {"allow-in-git": True})
        self.assertTrue(Config(self.child).home_allow_in_git)

    # @proves s-tc0016
    # @proves s-tc0017
    # @proves s-tc0028
    # @proves s-5c0075
    # {#ut-d2h6rw}
    def test_scope_selector_accepts_legacy_and_current_spellings(self):
        for key in ("directory-children/*", "directory(children/*)",
                    "dir(children/*)"):
            with self.subTest(key=key):
                self.assertEqual(scope_selector(key), ("directory", "children/*"))
        for key in ("app-ed*", "app(ed*)"):
            with self.subTest(key=key):
                self.assertEqual(scope_selector(key), ("app", "ed*"))
        self.assertEqual(scope_selector("state(work*)"), ("state", "work*"))
        self.assertIsNone(scope_selector("status(work*)"))

    # @proves s-tc0029
    # @proves s-5c0060
    # {#ut-j3m8ps}
    def test_normalizes_legacy_scopes_and_color_references(self):
        self.assertEqual(normalize_rules({"directory-*": [{"app-ed*": [
            {"bg-color-working": "#123456"},
            {"font-color-completed": "$bg-color-working"},
        ]}]}), {"dir(*)": [{"app(ed*)": [
            {"state(working)": {"colors": {"bg": "#123456"}}},
            {"state(completed)": {"colors": {
                "font": "$state(working).colors.bg",
            }}},
        ]}]})

    # @proves s-5c0014
    # {#ut-y8r2mk}
    def test_unquoted_hex_error_names_the_source_status_and_channel(self):
        self.write_rules_text(
            "directory-*:\n- app-codex:\n  - state(working):\n"
            "      colors:\n        bg: #050505\n",
        )
        with self.assertRaisesRegex(
            ValueError,
            r"\.tuicolors:6: state\(working\)\.colors\.bg.*Quote hexadecimal",
        ):
            self.app("codex")

    # @proves s-tc0013
    # @proves s-tc0023
    # @proves s-5c0002
    # @proves s-tc0026
    # {#ut-r9f3xw}
    def test_directory_specificity_precedes_document_order_except_for_ties(self):
        self.write(self.local, [
            {"dir(child)": {"colors": {"bg": "red"}}},
            {"directory(ch*)": {"colors": {"bg": "navy"}}},
            {"dir(child)": {"colors": {"bg": "blue"}}},
            {"app(editor)": [{"colors": {"bg": "yellow"}},
                             {"colors": {"font": "white"}}]},
            {"directory(*)": {"colors": {"font": "black"}}},
        ])
        editor = self.app(directory=self.child)
        self.assertEqual(editor.color("working"), [("blue", None)])
        self.assertEqual(editor.color("working", channel="font"), [("black", None)])
        self.assertEqual(self.app().color("working"), [("yellow", None)])
        self.write(self.local, {"directory(*)": {
            "app(editor)": {"colors": {"bg": "yellow", "font": "white"}},
        }})
        self.assertEqual(self.app(directory=self.child).color("working"),
                         [("yellow", None)])

    # @proves s-tc0018
    # @proves s-tc0020
    # @proves s-tc0021
    # @proves s-tc0022
    # @proves s-tc0072
    # @proves s-tc0073
    # @proves s-5c0040
    # @proves s-y3k8jm
    # {#ut-v7q4nc}
    def test_nested_relative_scopes_apply_to_the_including_app(self):
        self.write(self.themes / "profile.yml", {"dir(child)": [
            {"app(edit*)": {
                "state-file": "custom-state.yml",
                "accent": "navy",
                "theme": {"darker": {"colors": {"font": "white"}}},
                "state(working)": {
                    "colors": {"bg": "$accent", "font": "$theme.darker.colors.font"},
                },
            }},
        ]})
        self.write(self.local, [
            {"colors": {"font": "gray"}},
            {"directory(.)": {"colors": {"bg": "black"}}},
            {"directory(*)": {"theme": {"base": {"colors": {"bg": "black"}}}}},
            {"app(editor)": [{"include": "profile"}]},
        ])
        local = self.app()
        self.assertEqual(local.color("working"), [("black", None)])
        self.assertEqual(local.values["theme.base.colors.bg"].value, "black")
        nested = self.app(directory=self.child)
        self.assertEqual(nested.color("working"), [("navy", None)])
        self.assertEqual(nested.color("working", channel="font"), [("white", None)])
        self.assertEqual(nested.values["theme.base.colors.bg"].value, "black")
        self.assertEqual(nested.path, self.child / "custom-state.yml")
        excluded = self.app("edits", directory=self.child)
        self.assertIsNone(excluded.color("working"))
        self.assertEqual(excluded.color("working", channel="font"), [("gray", None)])
        self.write_rules_text("app(*): &scope\n  dir(*): *scope\n")
        with self.assertRaisesRegex(ValueError, r"\.tuicolors:4: circular YAML scope"):
            self.app()

    # @proves s-tc0019
    # @proves s-5c0001
    # {#ut-x3c8mw}
    def test_every_matching_app_selector_is_required(self):
        self.write(self.local, {"app(e*)": {"dir(child)": {"app(*r)": {
            "state(w?rk*)": {"colors": {"bg": "navy"}},
        }}}})
        self.assertEqual(
            self.app("editor", directory=self.child).color("working"),
            [("navy", None)],
        )
        self.assertIsNone(self.app("edits", self.child).color("working"))
        self.assertIsNone(self.app("other", self.child).color("working"))
        self.assertIsNone(self.app("editor", self.child).color("ready"))
        self.assertIsNone(self.app("editor").color("working"))

    # @proves s-tc0015
    # @proves s-tc0055
    # @proves s-tc0082
    # @proves s-vr2n7m
    # {#ut-b9r5ph}
    def test_resolves_each_inherited_palette_field_and_value_independently(self):
        self.write(self.home_config, {
            "accent": "blue",
            "theme": {"darker": {
                "colors": {"bg": "#010203", "font": "white"},
                "cursor": {"shape": "bar", "colors": {"bg": "green"}},
                "selection": {"colors": {"font": "white"}},
            }},
            "state(working)": {"colors": {
                "bg": "$accent", "font": "$theme.darker.colors.font",
            }},
            "state(completed)": "$theme.darker",
        })
        self.write(self.local, {"accent": "green", "theme": {
            "darker": {"colors": {"font": "pink"},
                       "cursor": {"colors": {"font": "white"}},
                       "selection": {"colors": {"bg": "navy"}}},
        }})
        app = self.app()
        self.assertEqual(app.color("working"), [("green", None)])
        self.assertEqual(app.color("working", channel="font"), [("pink", None)])
        self.assertEqual(app.color("completed"), [("#010203", None)])
        self.assertEqual(app.visuals("completed"), {
            "cursor.shape": "bar", "cursor.colors.bg": [("green", None)],
            "cursor.colors.font": [("white", None)],
            "selection.colors.bg": [("navy", None)],
            "selection.colors.font": [("white", None)],
        })

    # @proves s-5c0011
    # @proves s-tc0054
    # @proves s-5c0018
    # @proves s-5c0019
    # {#ut-g4m8rx}
    def test_named_values_and_unscoped_colors_follow_app_scope(self):
        self.write(self.local, {
            "accent": "teal",
            "metadata": {"enabled": True, "depth": [3, None]},
            "colors": {"bg": "$accent"},
            "selection": {"colors": {"font": "green"}},
            "app(editor)": {"accent": "pink", "colors": {"font": "white"},
                            "cursor": {"colors": {"bg": "pink"}}},
        })
        editor, viewer = self.app(), self.app("viewer")
        self.assertEqual(editor.values["metadata"].value,
                         {"enabled": True, "depth": [3, None]})
        for state in ("working", "completed", "custom-state"):
            self.assertEqual(editor.color(state), [("pink", None)])
            self.assertEqual(editor.color(state, channel="font"), [("white", None)])
            self.assertEqual(viewer.color(state), [("teal", None)])
            self.assertIsNone(viewer.color(state, channel="font"))
            self.assertEqual(editor.visuals(state), {
                "cursor.colors.bg": [("pink", None)],
                "selection.colors.font": [("green", None)],
            })
            self.assertEqual(viewer.visuals(state), {
                "selection.colors.font": [("green", None)],
            })

    # @proves s-tc0036
    # @proves s-h8g4t5
    # @proves s-vm2g9x
    # {#ut-k9c5bf}
    def test_each_color_declaration_only_updates_its_channel(self):
        self.write(self.local, {
            "theme": {"lighter": {
                "colors": {"bg": "red", "font": "pink"},
                "palette": {"black": {"bg": "navy", "font": "white"}},
            }},
            "state(working)": {"colors": "$theme.lighter"},
            "state(completed)": {"colors": "$theme.lighter.palette.black"},
        })
        self.write(self.child / ".tuicolors", {
            "theme": {"lighter": {"colors": {"bg": "teal"}}},
            "state(working)": {"colors": {"font": "white"}},
        })
        nested = self.app(directory=self.child)
        self.assertEqual(nested.color("working"), [("teal", None)])
        self.assertEqual(nested.color("working", channel="font"), [("white", None)])
        self.assertEqual(self.app().color("working", channel="font"), [("pink", None)])
        self.assertEqual(nested.color("completed"), [("navy", None)])
        self.assertEqual(nested.color("completed", channel="font"),
                         [("white", None)])

    # @proves s-5c0028
    # @proves s-5c0039
    # @proves s-5c0025
    # @proves s-5c0058
    # {#ut-c3v9dx}
    def test_whole_palette_and_status_sequences_expand_both_channels(self):
        self.write(self.local, {
            "theme": {"darker": {"colors": {"bg": "navy", "font": "white"}}},
            "state(*)": {"state-file": "active.yml", "accent": "pink"},
            "state(working)": "$theme.darker",
            "state(completed)": {"colors": {
                "bg": ["teal", 900, "blue"], "font": ["$accent", 800, "green"],
            }},
            "state(blocked)": ["$state(working)", 250, "$state(completed)"],
            "state(alarm)": [
                "$state(completed)", "250ms", "$state(working)", "stop",
            ],
        })
        app = self.app()
        self.assertEqual(app.color("blocked"),
                         [("navy", .25), ("teal", .9), ("blue", .5)])
        self.assertEqual(app.color("blocked", channel="font"),
                         [("white", .25), ("pink", .8), ("green", .5)])
        alarm = app.color("alarm")
        self.assertEqual(alarm[0][0].frames, (("teal", .9), ("blue", .5)))
        self.assertEqual(alarm[0][1], .25)
        self.assertEqual(alarm[1], ("navy", float("inf")))
        self.assertEqual(app.path, self.project / "active.yml")

    # @proves s-5c0023
    # @proves s-jbr72v
    # @proves s-5c0024
    # @proves s-hqp5x6
    # @proves s-y4aj86
    # @proves s-5c0046
    # @proves s-5c0048
    # {#ut-m5g8q2}
    def test_ansi_palette_channels_follow_their_own_cascade(self):
        names = ("black", "red", "green", "yellow", "blue", "purple", "cyan",
                 "white")
        self.write(self.home_config, {
            "theme": {"day": {"palette": {
                name: {"bg": name, "font": ["white", 150, "default"]}
                for name in names
            }}},
            "state(working)": "$theme.day",
            "state(completed)": {"palette": {"red": {"font": "yellow"}}},
        })
        self.write(self.local, {"app(zsh)": [
            {"theme": {"day": {"palette": {"red": {"font": "pink"}}}}},
            {"state(working)": {"palette": {"red": {"bg": "gold"}}}},
            {"state(working-lint)": {"palette": {"red": {"font": None}}}},
        ]})
        app = self.app("zsh")
        expected = {
            **{f"palette.{name}.bg": [(name, None)] for name in names},
            **{f"palette.{name}.font": [("white", .15), (None, .5)]
               for name in names},
            "palette.red.bg": [("gold", None)],
            "palette.red.font": [("pink", None)],
        }
        self.assertEqual(app.visuals("working-test"), expected)
        self.assertEqual(app.visuals("working-lint"), {
            **expected, "palette.red.font": None,
        })
        self.assertEqual(app.visuals("working-lint", exact_pattern=True), {
            "palette.red.font": None,
        })
        write, clear = (
            configuration.set_scoped_variable,
            configuration.clear_scoped_variable,
        )
        write(self.project, "*", "zsh", "working", "palette.red.font", "blue")
        self.assertEqual(self.app("zsh").visuals("working"), {
            **expected, "palette.red.font": [("blue", None)],
        })
        clear(self.project, "*", "zsh", "working", "palette.red.font")
        self.assertEqual(self.app("zsh").visuals("working"), expected)

    # @proves s-5c0023
    # @proves s-jbr72v
    # {#ut-p7d3fw}
    def test_ansi_palette_accepts_base_roles_as_paired_patterns(self):
        names = ("black", "red", "green", "yellow", "blue", "purple", "cyan",
                 "white")
        rule = Rule("palette", {
            name: {"bg": name, "font": ["$accent", 350, "default"]}
            for name in names
        }, self.local, None, (), None)
        fields = visual_fields(rule, "state(working)")
        self.assertEqual(set(fields), {
            f"palette.{name}.{channel}"
            for name in names for channel in ("bg", "font")
        })
        for name in names:
            self.assertEqual(fields[f"palette.{name}.bg"].value.expand(),
                             [(name, None)])
            font = fields[f"palette.{name}.font"].value
            self.assertEqual(font.expand(lambda ref: [(ref, None)]),
                             [("accent", .35), (None, .5)])

    # @proves s-lf7zp4
    # {#ut-q8d4kx}
    def test_invalid_ansi_palette_reports_the_yaml_location_and_path(self):
        for body, field in (
            ("orange: {font: red}", "palette.orange"),
            ("red: {foreground: white}", "palette.red.foreground"),
            ("red: {bg: [blue, -20]}", "palette.red.bg"),
            ("black: false", "palette.black"),
        ):
            with self.subTest(body=body):
                self.write_rules_text(f"state(working):\n  palette: {{{body}}}\n")
                with self.assertRaisesRegex(
                    ValueError,
                    rf"\.tuicolors:4: state\(working\)\.{field}",
                ):
                    self.app()

    # @proves s-vm2g9x
    # @proves s-r3j7vf
    # @proves s-h5n7t9
    # {#ut-x8j5zp}
    def test_ansi_pairs_and_leaves_resolve_after_theme_cascade(self):
        self.write(self.home_config, {
            "state(working)": "$theme.day",
            "state(completed)": {
                "colors": "$theme.day.palette.black",
                "palette": {"blue": {"font": "$theme.day.red.font"}},
            },
            "theme": {"day": {
                "colors": "$theme.day.palette.black",
                "palette": {
                    "red": {"font": "$theme.day.colors.font"},
                    "black": {"bg": "$theme.day.blue.bg", "font": "white"},
                    "blue": {"bg": "navy"},
                },
            }},
        })
        self.write(self.local, {"theme": {"day": {"palette": {
            "black": {"font": "yellow"},
        }}}})
        app = self.app()
        for state in ("working", "completed"):
            self.assertEqual(app.color(state), [("navy", None)])
            self.assertEqual(app.color(state, channel="font"),
                             [("yellow", None)])
        self.assertEqual(app.visuals("working")["palette.red.font"],
                         [("yellow", None)])
        self.assertEqual(app.visuals("completed")["palette.blue.font"],
                         [("yellow", None)])
        configuration.set_scoped_variable(
            self.home, "*", None, "*", "theme.day.colors.bg", "black",
        )
        app = self.app()
        self.assertEqual(app.color("working"), [("black", None)])
        self.assertEqual(app.color("working", channel="font"), [("yellow", None)])
        self.write(self.local, {"theme": {"day": {"palette": {
            "black": {"font": "$theme.day.red.font"},
        }}}})
        with self.assertRaisesRegex(ValueError, r"circular color reference"):
            self.app().color("working", channel="font")

    # @proves s-5c0034
    # @proves s-5c0036
    # @proves s-5c0037
    # @proves s-rx6v92
    # @proves s-e5qj9v
    # {#ut-j2w5qm}
    def test_variant_sequence_combines_corresponding_leaves(self):
        self.write(self.local, {
            "theme": {
                "darker": {
                    "colors": {"bg": "navy"},
                    "cursor": {"shape": "bar", "colors": {"bg": "gold"}},
                    "selection": {"colors": {"font": "green"}},
                    "palette": {"red": {
                        "bg": None, "font": ["pink", 300, "cyan"],
                    }},
                    "title": None,
                },
                "lighter": {
                    "colors": {"bg": "blue"},
                    "cursor": {"shape": "block"},
                    "selection": {"colors": {"font": "black"}},
                    "palette": {"red": {"bg": "red", "font": "yellow"}},
                    "title": "s/^/Busy: /",
                },
            },
            "state(*)": {
                "colors": {"font": "white"},
                "palette": {"purple": {"font": "purple"}},
                "title": "s/^/Inherited: /",
            },
            "state(blocked)": ["$theme.darker", 200, "$theme.lighter", 750],
        })
        app = self.app()
        self.assertEqual(app.color("blocked"), [("navy", .2), ("blue", .75)])
        self.assertEqual(app.color("blocked", channel="font"), [("white", None)])
        visuals = app.visuals("blocked")
        palette_font = visuals.pop("palette.red.font")
        self.assertEqual(palette_font[0][0].frames, (("pink", .3), ("cyan", .5)))
        self.assertEqual(palette_font[0][1], .2)
        self.assertEqual(palette_font[1], ("yellow", .75))
        self.assertEqual(visuals, {
            "palette.red.bg": [(None, .2), ("red", .75)],
            "palette.purple.font": [("purple", None)],
            "cursor.shape": "bar",
            "cursor.colors.bg": [("gold", .2), ("gold", .75)],
            "selection.colors.font": [("green", .2), ("black", .75)],
            "title": None,
        })

    # @proves s-5c0035
    # @proves s-5c0036
    # {#ut-y9z3wx}
    def test_named_status_sequence_animates_the_effective_ansi_palette(self):
        self.write(self.local, {
            "state(*)": {"palette": {"red": {"bg": "red"}}},
            "state(working)": "$theme.day",
            "state(completed)": {"palette": {
                "blue": {"bg": ["blue", 200, "light blue"], "font": "white"},
            }},
            "state(blocked)": ["$state(working)", 400, "$state(completed)"],
            "state(alert)": ["$state(*)", 300],
            "theme": {"day": {"palette": {"blue": {"bg": "navy"}}}},
        })
        self.assertEqual(self.app().visuals("blocked"), {
            "palette.red.bg": [("red", .4), ("red", .5)],
            "palette.blue.bg": [("navy", .4), ("blue", .2), ("light blue", .5)],
            "palette.blue.font": [("white", .4), ("white", .5)],
        })
        self.assertEqual(self.app().visuals("alert")["palette.red.bg"],
                         [("red", .3)])

    # @proves s-tc0076
    # @proves s-tc0077
    # @proves s-tc0078
    # @proves s-tc0080
    # @proves s-vm2g9x
    # {#ut-h5c7pq}
    def test_palette_description_named_variants_and_channel_fields(self):
        palette = {
            "description": "A dim workspace",
            "darker": {
                "colors": "$theme.darker.palette.black",
                "palette": {"black": {"bg": "navy", "font": "white"}},
            },
            "lighter": {"colors": {"bg": "teal", "font": "yellow"}},
        }
        self.write(self.local, {
            "theme": palette,
            "colors": {"bg": "$theme.darker.colors.bg",
                       "font": "$theme.lighter.colors.font"},
            "state(completed)": "$theme.darker",
        })
        app = self.app()
        self.assertEqual(app.values["theme.description"].value,
                         palette["description"])
        self.assertEqual(app.values["theme.darker.colors.font"].value,
                         "$theme.darker.palette.black.font")
        self.assertEqual(app.values["theme.lighter.colors.bg"].value, "teal")
        self.assertEqual(app.color("working"), [("navy", None)])
        self.assertEqual(app.color("working", channel="font"), [("yellow", None)])
        self.assertEqual(app.color("completed", channel="font"), [("white", None)])

    # @proves s-nh2f6k
    # @proves s-5c0038
    # {#ut-q8mv9r}
    def test_composed_variant_retains_independent_visual_fields_and_theme_name(self):
        self.write(self.themes / "base-palette.yml", {"theme": {"lighter": {
            "colors": {"bg": "navy", "font": "white"},
            "cursor": {"shape": "bar", "colors": {"bg": "gold", "font": "black"}},
            "selection": {"colors": {"bg": "teal", "font": "white"}},
            "title": "s/^/Working: /",
            "wallpaper": "art.png",
            "shader": "pane-glow",
        }}})
        self.write(self.themes / "highlight.yml", {"theme": {"lighter": {
            "cursor": {"colors": {"font": "navy"}},
            "selection": {"colors": {"bg": "blue"}},
        }}})
        self.write(self.themes / "editor-style.yml", [
            {"include": "base-palette"}, {"include": "highlight"},
        ])
        self.write(self.local, [
            {"include": "base-palette"},
            {"app(editor)": [
                {"include": "editor-style"}, {"state(working)": "$theme.lighter"},
            ]},
        ])
        app = self.app()
        visual = app.visuals("working")
        self.assertEqual(visual, {
            "cursor.shape": "bar", "cursor.colors.bg": [("gold", None)],
            "cursor.colors.font": [("navy", None)],
            "selection.colors.bg": [("blue", None)],
            "selection.colors.font": [("white", None)],
            "title": TitleSubstitution.parse("s/^/Working: /"),
            "wallpaper": str(self.themes / "art.png"), "shader": "pane-glow",
        })
        self.assertEqual(app.color("working"), [("navy", None)])
        self.assertEqual(app.values["theme.name"].value, "editor-style")
        self.assertEqual(self.app("viewer").values["theme.name"].value,
                         "base-palette")

    # @proves s-tc0066
    # {#ut-m8b2qf}
    def test_unset_and_explicit_terminal_default_colors_use_no_override(self):
        self.write(self.local, {"state(working)": {"colors": {"bg": "default"}}})
        app = self.app()
        self.assertIsNone(app.color("working"))
        self.assertIsNone(app.color("working", channel="font"))

    # @proves s-tc0014
    # @proves s-5c0001
    # @proves s-tc0127
    # @proves s-r4m8wq
    # {#ut-p9g5bc}
    def test_last_matching_status_is_independent_for_each_channel(self):
        self.write(self.local, {"app(*)": [
            {"state(working)": {"colors": {"bg": "black"}}},
            {"state(working-b*)": {"colors": {"bg": "black"}}},
            {"state(working-build)": {"colors": {"bg": "pink"}}},
            {"state(working-b?ild)": {"colors": {"bg": "navy"}}},
            {"state(working-build)": {"colors": {"font": "white"}}},
            {"state(completed)": {"colors": {"bg": "teal"}}},
            {"state(error)": {"colors": {"bg": "red"}}},
        ]})
        for shell in ("zsh", "bash", "fish", "tcsh"):
            with self.subTest(shell=shell):
                app = self.app(shell)
                self.assertEqual(app.color("working-build"), [("navy", None)])
                self.assertEqual(app.color("working-build", channel="font"),
                                 [("white", None)])
                self.assertEqual(app.color("working-lint"), [("black", None)])
                self.assertEqual(app.color("completed-build"), [("teal", None)])
                self.assertEqual(app.color("error-build"), [("red", None)])
        self.assertIsNone(self.app().color("error-build"))

    # @proves s-tc0056
    # @proves s-5c0026
    # @proves s-tc0058
    # @proves s-tc0059
    # @proves s-tc0062
    # @proves s-5c0029
    # @proves s-5c0030
    # {#ut-n4x7zk}
    def test_references_resolve_after_includes_and_report_source_errors(self):
        self.write(self.home_config, {
            "accent": "black",
            "state(blocked)": ["$state(working)", "$state(completed)"],
            "state(completed)": {"colors": {"bg": "$accent", "font": "white"}},
        })
        self.write(self.themes / "profile.yml", {"accent": "navy"})
        self.write(self.local, {"include": "profile"})
        app = self.app()
        self.assertEqual(app.color("blocked"), [("navy", .5), ("navy", .5)])
        self.assertEqual(app.color("blocked", channel="font"),
                         [("white", .5), ("white", .5)])
        self.write_rules_text(
            "metadata: {kind: dark}\n"
            "state(working): {colors: {bg: '$metadata'}}\n"
            "state(waiting): ['$state(unknown)']\n"
            "state(saving): ['$state(saving)']\n",
        )
        app = self.app()
        self.assertEqual(app.values["metadata"].value, {"kind": "dark"})
        for state, message in (
            ("working", r"\.tuicolors:3:.*metadata: expected a color"),
            ("waiting", r"\.tuicolors:5:.*undefined color reference"),
            ("saving", r"\.tuicolors:6:.*circular color reference"),
        ):
            with self.subTest(state=state):
                with self.assertRaisesRegex(ValueError, message):
                    app.color(state)

    # @proves s-tc0030
    # @proves s-tc0032
    # @proves s-tc0035
    # {#ut-q7c4vd}
    def test_configuration_ignore_rules_stay_at_the_repository_root(self):
        (self.project / ".git").mkdir()
        ignore = self.project / ".gitignore"
        ignore.write_bytes(b"# Original\ncache/\n")
        target = self.child / ".tuicolors"
        ignore_project_config(target, allow_in_git=False, home_allow_in_git=False)
        ignore_project_config(target, allow_in_git=False, home_allow_in_git=False)
        self.assertEqual(ignore.read_bytes(), (
            b"# Original\ncache/\n.tuicolors\n.tuicolors.lock\n"
            b".tuicolors-state\n.tuicolors-state.lock\n"
        ))
        self.assertFalse((self.child / ".gitignore").exists())
        ignore_project_config(target, allow_in_git=True, home_allow_in_git=False)
        self.assertTrue(ignore.read_bytes().endswith(b"!/child/.tuicolors\n"))

    # @proves s-tc0030
    # @proves s-tc0031
    # {#ut-z6w8hr}
    def test_state_ignore_rules_cover_defaults_custom_paths_and_locks(self):
        (self.project / ".git").mkdir()
        ignore = self.project / ".gitignore"
        ignore_project_state(self.child / ".tuicolors-state")
        ignore_project_state(self.child / "logs[editor]" / "custom.yml")
        self.assertEqual(ignore.read_bytes(), (
            b".tuicolors-state\n.tuicolors-state.lock\n"
            b"/child/logs\\[editor\\]/custom.yml\n"
            b"/child/logs\\[editor\\]/custom.yml.lock\n"
        ))

    # @proves s-tc0034
    # @proves s-tc0096
    # @proves s-tc0097
    # @proves s-bh4p2m
    # {#ut-z4h9mv}
    def test_config_edit_validation_happens_before_the_atomic_replace(self):
        (self.project / ".git").mkdir()
        self.write(self.home_config, {"allow-in-git": True})
        self.write(self.local, {"allow-in-git": False})
        inode = self.local.stat().st_ino
        update_config(self.project, lambda doc: {**doc, "label": "lumière"})
        saved = self.local.read_bytes()
        self.assertNotEqual(self.local.stat().st_ino, inode)
        self.assertEqual(yaml.safe_load(saved)["rules"]["label"], "lumière")
        self.assertIn(b"/.tuicolors\n", (self.project / ".gitignore").read_bytes())
        with self.assertRaisesRegex(ValueError, r"not-found"):
            update_config(self.project, lambda doc: {**doc, "include": "not-found"})
        self.assertEqual(self.local.read_bytes(), saved)

    # @proves s-b7r2q4
    # @proves s-tc0137
    # @proves s-tc0138
    # @proves s-tc0139
    # @proves s-5c0055
    # {#ut-b6q8tf}
    def test_inline_palette_preserves_variant_assignment_and_scopes(self):
        self.write(self.local, {
            "state(working)": "$theme.darker", "state(completed)": "$theme.lighter",
        })
        set_palette(self.project, "child", "editor", "#646464")
        directory = configuration.read_config(self.local)["dir(child)"]
        self.assertTrue(configuration.document_entry(directory, "app(editor)", ()))
        app = self.app(directory=self.child)
        self.assertEqual(app.values["theme.description"].value,
                         "set via `tuicolors set color #646464`")
        for variant, expected in (("darker", "#505050"), ("lighter", "#787878")):
            background = app.values[f"theme.{variant}.colors.bg"].value
            font = app.values[f"theme.{variant}.colors.font"].value
            self.assertEqual(resolve(background), expected)
            self.assertEqual(font, f"contrast {background}")
            self.assertEqual(resolve(font), "#ffffff")
        self.assertEqual(resolve(app.color("working")[0][0]), "#505050")
        self.assertEqual(resolve(app.color("completed")[0][0]), "#787878")

    # @proves s-5c0056
    # @proves s-tc0155
    # @proves s-e2m5bk
    # @proves s-w3v8cz
    # {#ut-k3v7cn}
    def test_set_colors_saves_a_preset_as_one_configuration_update(self):
        states = {"working": "teal", "completed": "green", "error": "red"}
        with patch("tuicolors_config.update_config", wraps=update_config) as write:
            set_colors(self.project, "*", "*", "bg", states)
        write.assert_called_once()
        self.assertEqual(configuration.read_config(self.local)["dir(*)"], [
            {"app(*)": [{f"state({state})": [{"colors": {"bg": expression}}]}
                        for state, expression in states.items()]},
        ])
        app = self.app(directory=self.child)
        for state, expression in states.items():
            self.assertEqual(app.color(state), [(expression, None)])
        self.local.write_text(
            "directory-*:\n- app-codex:\n  - state(working):\n"
            "      colors:\n        bg: #050505\n",
            encoding="utf-8",
        )
        set_colors(self.project, "*", "codex", "bg", {"working": "#050505"})
        app = self.app("codex")
        self.assertEqual(app.color("working"), [("#050505", None)])
        repaired = self.local.read_bytes()
        with self.assertRaisesRegex(ValueError, r"unsupported color: invalid-color"):
            set_colors(self.project, "*", "codex", "bg", {"working": "invalid-color"})
        self.assertEqual(self.local.read_bytes(), repaired)

    # @proves s-tc0027
    # @proves s-tc0130
    # @proves s-5c0057
    # @proves s-t7x6kn
    # {#ut-p8n3rf}
    def test_set_options_matches_the_selected_scope_for_a_state_file(self):
        set_options(self.project, "child", "editor", {"state-file": "logs/state.yml"})
        self.assertEqual(configuration.read_config(self.local), {
            "dir(child)": [{"app(editor)": [{"state(*)": [{"state-file": "logs/state.yml"}]}]}],
        })
        self.assertEqual(self.app(directory=self.child).path,
                         self.child / "logs" / "state.yml")
        self.assertEqual(self.app().path, self.project / ".tuicolors-state")
        self.assertEqual(self.app("other", self.child).path,
                         self.child / ".tuicolors-state")
        before = self.local.read_bytes()
        for path in (".tuicolors", str(self.child / "state.yml")):
            with self.subTest(path=path):
                with self.assertRaisesRegex(ValueError, r"state-file"):
                    set_options(self.project, "child", "editor", {"state-file": path})
                self.assertEqual(self.local.read_bytes(), before)

    # @proves s-q5cc6n
    # @proves s-5c0044
    # @proves s-5c0046
    # @proves s-5c0054
    # @proves s-5c0059
    # @proves s-r6mg2t
    # @proves s-jx3z6n
    # {#ut-v6k9qb}
    def test_set_variable_updates_only_its_named_field_and_scope(self):
        self.write(self.local, {"theme": {
            "darker": {"colors": {"bg": "navy", "font": "yellow"}},
        }})
        set_variable(self.project, "*", None, "profile", {"count": 2})
        set_variable(self.project, "*", "editor", "theme.darker.colors.bg", "teal")
        editor = self.app(directory=self.child)
        self.assertEqual(editor.values["theme.darker.colors.bg"].value, "teal")
        self.assertEqual(editor.values["theme.darker.colors.font"].value, "yellow")
        self.assertEqual(editor.values["profile"].value, {"count": 2})
        viewer = self.app("viewer")
        self.assertEqual(viewer.values["theme.darker.colors.bg"].value, "navy")
        self.assertEqual(viewer.values["profile"].value, {"count": 2})
        saved = configuration.read_config(self.local)
        directory = saved["dir(*)"]
        wildcard_app = configuration.document_entry(directory, "app(*)", ())
        wildcard_state = configuration.document_entry(wildcard_app, "state(*)", ())
        self.assertEqual(configuration.document_entry(wildcard_state, "profile", None),
                         {"count": 2})
        selected_app = configuration.document_entry(directory, "app(editor)", ())
        self.assertTrue(configuration.document_entry(selected_app, "theme", ()))
        before = self.local.read_bytes()
        with self.assertRaises(ValueError):
            set_variable(self.project, "*", None, "theme.darker.colors.border", "red")
        self.assertEqual(self.local.read_bytes(), before)
        with self.assertRaisesRegex(ValueError, r"state-file requires state\(\*\)"):
            configuration.set_scoped_variable(self.project, "*", "editor", "working",
                                              "state-file", ".state")
        self.assertEqual(self.local.read_bytes(), before)

        self.write(self.local, {"theme": {"lighter": {"colors": {
            "bg": "teal", "font": "white",
        }}}})
        set_variable(self.project, "*", "editor", "cursor", "$theme.lighter")
        set_variable(self.project, "*", "editor", "cursor.colors.bg", "blue")
        set_variable(self.project, "*", "editor", "state(working)", {
            "selection": "$theme.lighter",
        })
        set_variable(self.project, "*", "editor", "state(working).selection.colors.font", "pink")
        self.assertEqual(self.app().visuals("working"), {
            "cursor.colors.bg": [("blue", None)],
            "cursor.colors.font": [("white", None)],
            "selection.colors.bg": [("teal", None)],
            "selection.colors.font": [("pink", None)],
        })

    # @proves s-5c0048
    # @proves s-x4f8w2
    # @proves s-k7d2m5
    # @proves s-h8p4r6
    # @proves s-5c0053
    # @proves s-w9t2c4
    # {#ut-f6p8v3}
    def test_clear_unsets_exact_local_fields_and_preserves_other_rules(self):
        self.write(self.home_config, {"colors": {"bg": "navy"}})
        palette = self.themes / "profile.yml"
        self.write(palette, {"theme": {"lighter": {"colors": {
            "bg": "green", "font": "white",
        }}}, "selection": {"colors": {"bg": "red"}}})
        self.write(self.local, [
            {"include": "profile"},
            {"directory(*)": {"app(editor)": [
                {"state(working)": {"colors": {"bg": "black", "font": "teal"}}},
                {"state(completed)": {"colors": {"bg": "yellow"}}},
                {"state(working)": [
                    {"colors": {"bg": "blue"}},
                    {"cursor": {"shape": "bar", "colors": {"bg": "orange"}}},
                ]},
                {"selection": "$theme.lighter"},
            ]}},
            {"app(viewer)": {"colors": {"bg": "pink"}}},
            {"app(editor)": {"dir(child)": {"state(working)": {
                "colors": {"bg": "orange"},
            }}}},
        ])
        home_before, theme_before = self.home_config.read_bytes(), palette.read_bytes()

        clear = configuration.clear_scoped_variable
        clear(self.project, "*", "editor", "working", "colors.bg")
        clear(self.project, "*", "editor", "working", "cursor.colors")
        clear(self.project, "*", "editor", "*", "selection.colors")

        app = self.app()
        self.assertEqual(app.color("working"), [("navy", None)])
        self.assertEqual(app.color("working", channel="font"), [("teal", None)])
        self.assertEqual(app.color("completed"), [("yellow", None)])
        self.assertEqual(app.visuals("working"), {
            "cursor.shape": "bar", "selection.colors.bg": [("red", None)],
        })
        self.assertEqual(self.app("viewer").color("working"), [("pink", None)])
        self.assertEqual(self.app(directory=self.child).color("working"),
                         [("orange", None)])
        updated = configuration.read_config(self.local)
        scope = next(row["dir(*)"] for row in updated if "dir(*)" in row)
        self.assertEqual(configuration.document_entry(scope, "app(editor)", ()), [
            {"state(working)": {"colors": {"font": "teal"}}},
            {"state(completed)": {"colors": {"bg": "yellow"}}},
            {"state(working)": [{"cursor": {"shape": "bar"}}]},
        ])
        self.assertEqual(updated[0], {"include": "profile"})
        self.assertEqual(self.home_config.read_bytes(), home_before)
        self.assertEqual(palette.read_bytes(), theme_before)

        with self.local.open("ab") as stream:
            stream.write(b"# A repeated clear leaves comments untouched\n")
        before = self.local.read_bytes()
        clear(self.project, "*", "editor", "working", "colors.bg")
        clear(self.child, "*", "editor", "working", "colors.bg")
        self.assertEqual(self.local.read_bytes(), before)
        self.assertFalse((self.child / ".tuicolors").exists())

        self.write(self.local, [
            {"include": "profile"},
            {"app(editor)": {"colors": "$theme.lighter",
                              "cursor": "$theme.lighter"}},
        ])
        clear(self.project, "*", "editor", "*", "colors.bg")
        clear(self.project, "*", "editor", "*", "cursor.colors")
        app = self.app()
        self.assertEqual(app.color("working"), [("navy", None)])
        self.assertEqual(app.color("working", channel="font"), [("white", None)])
        self.assertNotIn("cursor.colors.bg", app.visuals("working"))

        set_variable(self.project, "*", "editor", "cursor", {"colors": {
            "bg": "$theme.lighter.colors.bg", "font": "$theme.lighter.colors.font",
        }})
        clear(self.project, "*", "editor", "*", "cursor.colors.bg")
        app = self.app()
        self.assertEqual(app.visuals("working")["cursor.colors.font"],
                         [("white", None)])
        self.assertNotIn("cursor.colors.bg", app.visuals("working"))

    # @proves s-c4s7m2
    # @proves s-tc0091
    # @proves s-tc0092
    # @proves s-tc0093
    # @proves s-tc0094
    # @proves s-tc0095
    # @proves s-r6j4qn
    # @proves s-b8m3vx
    # {#ut-g7r4hx}
    def test_set_theme_replaces_equivalent_includes_and_places_new_reference_last(self):
        self.write(self.themes / "profile.yml", {"colors": {"bg": "navy"}})
        self.write(self.local, [
            {"include": "before"},
            {"include": "app(codex)"},
            {"app(editor)": {"colors": {"bg": "pink"}}},
            {"directory(*)": [{"include": "also_before"}, {"label": "shared"}]},
            {"app(*)": {"directory(*)": {"include": "nested_before"}}},
        ])
        self.assertEqual(set_theme(self.project, "*", None, "profile"), "profile")
        self.assertEqual(configuration.read_config(self.local), [
            {"include": "app(codex)"},
            {"app(editor)": {"colors": {"bg": "pink"}}},
            {"dir(*)": [{"label": "shared"}, {"include": "theme(profile)"}]},
        ])
        self.assertEqual(self.app(directory=self.child).color("working"),
                         [("navy", None)])
        self.write(self.local, {
            "app(editor)": {
                "directory(child)": {"colors": {"bg": "teal"}},
                "directory(*)": {"colors": {"bg": "pink"}},
            },
        })
        set_theme(self.project, "*", "editor", "profile")
        self.assertEqual(configuration.read_config(self.local), {
            "app(editor)": [{"dir(child)": {"colors": {"bg": "teal"}}}],
            "dir(*)": [{"app(editor)": [{"include": "theme(profile)"}]}],
        })

    # @proves s-a6u3kv
    # @proves s-w9e5qn
    # @proves s-v8k4jx
    # @proves s-m9z2pt
    # @proves s-r6j4qn
    # {#ut-j6w3zx}
    def test_add_theme_keeps_existing_layers_and_appends_in_scope(self):
        self.write(self.themes / "base.yml", {
            "colors": {"bg": "navy"}, "cursor": {"shape": "bar"},
        })
        self.write(self.themes / "overlay.yml", {"cursor": {"shape": "block"}})
        existing = [
            {"include": "base"},
            {"app(editor)": [{"label": "editor"}]},
            {"cursor": {"shape": "underline"}},
        ]
        self.write(self.local, {"dir(*)": existing})

        configuration.add_theme(self.project, "*", "editor", "overlay")
        configuration.add_theme(self.project, "*", "editor", "overlay")
        configuration.add_theme(self.project, "child", None, "overlay")

        self.assertEqual(configuration.read_config(self.local), {
            "dir(*)": [*existing, {"app(editor)": [
                {"include": "theme(overlay)"}, {"include": "theme(overlay)"},
            ]}],
            "dir(child)": [{"include": "theme(overlay)"}],
        })
        self.assertEqual(self.app().color("working"), [("navy", None)])
        self.assertEqual(self.app().values["label"].value, "editor")
        self.assertEqual(self.app().visuals("working")["cursor.shape"], "block")
        self.assertEqual(self.app("shell").visuals("working")["cursor.shape"],
                         "underline")
        self.assertEqual(self.app("shell", directory=self.child)
                         .visuals("working")["cursor.shape"], "block")

    # @proves s-r8x6wd
    # @proves s-j5k7yn
    # {#ut-x4m2df}
    def test_add_theme_validates_and_applies_git_policy_before_replacing(self):
        (self.project / ".git").mkdir()
        ignore = self.project / ".gitignore"
        ignore.write_bytes(b"# Existing\ncache/\n")
        self.write(self.home_config, {"allow-in-git": True})
        self.write(self.local, {"allow-in-git": False})
        self.write(self.themes / "overlay.yml", {"cursor": {"shape": "block"}})

        previous_inode = self.local.stat().st_ino
        configuration.add_theme(self.project, "*", None, "overlay")
        self.assertNotEqual(self.local.stat().st_ino, previous_inode)
        self.assertEqual(configuration.read_config(self.local), {
            "allow-in-git": False,
            "dir(*)": [{"include": "theme(overlay)"}],
        })
        saved = self.local.read_bytes()
        ignored = ignore.read_bytes()
        self.assertTrue(ignored.startswith(b"# Existing\ncache/\n"))
        self.assertIn(b"/.tuicolors\n", ignored)

        with self.assertRaisesRegex(ValueError, "unknown"):
            configuration.add_theme(self.project, "child", None, "unknown")
        self.assertEqual(self.local.read_bytes(), saved)
        self.assertEqual(ignore.read_bytes(), ignored)
