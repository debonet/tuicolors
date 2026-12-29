from contextlib import ExitStack
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml

ROOT = next(parent for parent in Path(__file__).resolve().parents
            if (parent / "bin" / "tuicolors_bootstrap.py").is_file())
sys.path.insert(0, str(ROOT / "bin"))

from tuicolors_bootstrap import add_module_paths

add_module_paths()

from tuicolors_colors import resolve
from tuicolors_config import (
    Config, config_sources, normalize_rules, scope_selector, set_colors,
    set_options, set_palette, set_theme, set_variable, update_config,
)
from tuicolors_files import ignore_project_config, ignore_project_state, read_yaml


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

    def write(self, path, value):
        path.write_text(
            yaml.safe_dump(value, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )

    def app(self, name="editor", directory=None):
        return Config(directory or self.project).for_app(name)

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
    # {#ut-d2h6rw}
    def test_scope_selector_accepts_legacy_and_current_spellings(self):
        for key in ("directory-children/*", "directory(children/*)",
                    "dir(children/*)"):
            with self.subTest(key=key):
                self.assertEqual(scope_selector(key), ("directory", "children/*"))
        for key in ("app-ed*", "app(ed*)"):
            with self.subTest(key=key):
                self.assertEqual(scope_selector(key), ("app", "ed*"))

    # @proves s-tc0029
    # @proves s-tc0193
    # {#ut-j3m8ps}
    def test_normalizes_legacy_scopes_and_color_references(self):
        self.assertEqual(normalize_rules({"directory-*": [{"app-ed*": [
            {"bg-color-working": "#123456"},
            {"font-color-completed": "$bg-color-working"},
        ]}]}), {"directory(*)": [{"app(ed*)": [
            {"status(working)": {"colors": {"bg": "#123456"}}},
            {"status(completed)": {"colors": {
                "font": "$status(working).colors.bg",
            }}},
        ]}]})

    # @proves s-g8r4mc
    # {#ut-y8r2mk}
    def test_unquoted_hex_error_names_the_source_status_and_channel(self):
        self.local.write_text(
            "directory-*:\n- app-codex:\n  - status(working):\n"
            "      colors:\n        bg: #050505\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(
            ValueError,
            r"\.tuicolors:4: status\(working\)\.colors\.bg.*Quote hexadecimal",
        ):
            self.app("codex")

    # @proves s-tc0013
    # @proves s-tc0023
    # @proves s-tc0025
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
    # @proves s-tc0081
    # @proves s-y3k8jm
    # {#ut-v7q4nc}
    def test_nested_relative_scopes_apply_to_the_including_app(self):
        self.write(self.themes / "profile.yml", {"dir(child)": [
            {"app(edit*)": {
                "state-file": "custom-state.yml",
                "accent": "navy",
                "theme": {"darker": {"colors": {"font": "white"}}},
                "status(working)": {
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
        self.local.write_text("app(*): &scope\n  dir(*): *scope\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, r"\.tuicolors:2: circular YAML scope"):
            self.app()

    # @proves s-tc0019
    # @proves s-tc0024
    # {#ut-x3c8mw}
    def test_every_matching_app_selector_is_required(self):
        self.write(self.local, {"app(e*)": {"dir(child)": {"app(*r)": {
            "status(w?rk*)": {"colors": {"bg": "navy"}},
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
    # {#ut-b9r5ph}
    def test_resolves_each_inherited_palette_field_and_value_independently(self):
        self.write(self.home_config, {
            "accent": "blue",
            "theme": {"darker": {"colors": {"bg": "#010203", "font": "white"}}},
            "status(working)": {"colors": {
                "bg": "$accent", "font": "$theme.darker.colors.font",
            }},
            "status(completed)": {"colors": {"bg": "$theme.darker.colors.bg"}},
        })
        self.write(self.local, {"accent": "green", "theme": {
            "darker": {"colors": {"font": "pink"}},
        }})
        app = self.app()
        self.assertEqual(app.color("working"), [("green", None)])
        self.assertEqual(app.color("working", channel="font"), [("pink", None)])
        self.assertEqual(app.color("completed"), [("#010203", None)])

    # @proves s-tc0037
    # @proves s-tc0054
    # {#ut-g4m8rx}
    def test_named_values_and_unscoped_colors_follow_app_scope(self):
        self.write(self.local, {
            "accent": "teal",
            "metadata": {"enabled": True, "depth": [3, None]},
            "colors": {"bg": "$accent"},
            "app(editor)": {"accent": "pink", "colors": {"font": "white"}},
        })
        editor, viewer = self.app(), self.app("viewer")
        self.assertEqual(editor.values["metadata"].value,
                         {"enabled": True, "depth": [3, None]})
        for state in ("working", "completed", "custom-state"):
            self.assertEqual(editor.color(state), [("pink", None)])
            self.assertEqual(editor.color(state, channel="font"), [("white", None)])
            self.assertEqual(viewer.color(state), [("teal", None)])
            self.assertIsNone(viewer.color(state, channel="font"))

    # @proves s-tc0036
    # {#ut-k9c5bf}
    def test_each_color_declaration_only_updates_its_channel(self):
        self.write(self.local, {"status(working)": {
            "colors": {"bg": "teal", "font": "pink"},
        }})
        self.write(self.child / ".tuicolors", {"status(working)": {
            "colors": {"font": "white"},
        }})
        nested = self.app(directory=self.child)
        self.assertEqual(nested.color("working"), [("teal", None)])
        self.assertEqual(nested.color("working", channel="font"), [("white", None)])

    # @proves s-tc0063
    # @proves s-tc0064
    # @proves s-tc0079
    # {#ut-c3v9dx}
    def test_whole_palette_and_status_sequences_expand_both_channels(self):
        self.write(self.local, {
            "theme": {"darker": {"colors": {"bg": "navy", "font": "white"}}},
            "status(working)": "$theme.darker",
            "status(completed)": {"colors": {
                "bg": ["teal", 900, "blue"], "font": ["pink", 800, "green"],
            }},
            "status(blocked)": ["$status(working)", 250, "$status(completed)"],
        })
        app = self.app()
        self.assertEqual(app.color("blocked"),
                         [("navy", .25), ("teal", .9), ("blue", .5)])
        self.assertEqual(app.color("blocked", channel="font"),
                         [("white", .25), ("pink", .8), ("green", .5)])

    # @proves s-tc0076
    # @proves s-tc0077
    # @proves s-tc0078
    # @proves s-tc0080
    # {#ut-h5c7pq}
    def test_palette_description_named_variants_and_channel_fields(self):
        palette = {
            "description": "A dim workspace",
            "darker": {"colors": {"bg": "navy", "font": "white"}},
            "lighter": {"colors": {"bg": "teal", "font": "yellow"}},
        }
        self.write(self.local, {
            "theme": palette,
            "colors": {"bg": "$theme.darker.colors.bg",
                       "font": "$theme.lighter.colors.font"},
        })
        app = self.app()
        self.assertEqual(app.values["theme.description"].value,
                         palette["description"])
        self.assertEqual(app.values["theme.darker.colors.font"].value, "white")
        self.assertEqual(app.values["theme.lighter.colors.bg"].value, "teal")
        self.assertEqual(app.color("working"), [("navy", None)])
        self.assertEqual(app.color("working", channel="font"), [("yellow", None)])

    # @proves s-tc0066
    # {#ut-m8b2qf}
    def test_unset_and_explicit_terminal_default_colors_use_no_override(self):
        self.write(self.local, {"status(working)": {"colors": {"bg": "default"}}})
        app = self.app()
        self.assertIsNone(app.color("working"))
        self.assertIsNone(app.color("working", channel="font"))

    # @proves s-tc0014
    # @proves s-tc0024
    # @proves s-tc0127
    # @proves s-r4m8wq
    # {#ut-p9g5bc}
    def test_last_matching_status_is_independent_for_each_channel(self):
        self.write(self.local, {"app(*)": [
            {"status(working)": {"colors": {"bg": "black"}}},
            {"status(working-b*)": {"colors": {"bg": "black"}}},
            {"status(working-build)": {"colors": {"bg": "pink"}}},
            {"status(working-b?ild)": {"colors": {"bg": "navy"}}},
            {"status(working-build)": {"colors": {"font": "white"}}},
            {"status(completed)": {"colors": {"bg": "teal"}}},
            {"status(error)": {"colors": {"bg": "red"}}},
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
    # @proves s-tc0057
    # @proves s-tc0058
    # @proves s-tc0059
    # @proves s-tc0062
    # @proves s-tc0065
    # @proves s-tc0067
    # {#ut-n4x7zk}
    def test_references_resolve_after_includes_and_report_source_errors(self):
        self.write(self.home_config, {
            "accent": "black",
            "status(blocked)": ["$status(working)", "$status(completed)"],
            "status(completed)": {"colors": {"bg": "$accent", "font": "white"}},
        })
        self.write(self.themes / "profile.yml", {"accent": "navy"})
        self.write(self.local, {"include": "profile"})
        app = self.app()
        self.assertEqual(app.color("blocked"), [("navy", .5), ("navy", .5)])
        self.assertEqual(app.color("blocked", channel="font"),
                         [("white", .5), ("white", .5)])
        self.local.write_text(
            "metadata: {kind: dark}\n"
            "status(working): {colors: {bg: '$metadata'}}\n"
            "status(waiting): ['$status(unknown)']\n"
            "status(saving): ['$status(saving)']\n",
            encoding="utf-8",
        )
        app = self.app()
        self.assertEqual(app.values["metadata"].value, {"kind": "dark"})
        for state, message in (
            ("working", r"\.tuicolors:1:.*metadata: expected a color"),
            ("waiting", r"\.tuicolors:3:.*undefined color reference"),
            ("saving", r"\.tuicolors:4:.*circular color reference"),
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
        self.assertEqual(yaml.safe_load(saved)["label"], "lumière")
        self.assertIn(b"/.tuicolors\n", (self.project / ".gitignore").read_bytes())
        with self.assertRaisesRegex(ValueError, r"not-found"):
            update_config(self.project, lambda doc: {**doc, "include": "not-found"})
        self.assertEqual(self.local.read_bytes(), saved)

    # @proves s-tc0136
    # @proves s-tc0137
    # @proves s-tc0138
    # @proves s-tc0139
    # @proves s-tc0140
    # {#ut-b6q8tf}
    def test_inline_palette_preserves_variant_assignment_and_scopes(self):
        self.write(self.local, {
            "status(working)": "$theme.darker", "status(completed)": "$theme.lighter",
        })
        set_palette(self.project, "child", "editor", "#646464")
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

    # @proves s-tc0145
    # @proves s-tc0155
    # @proves s-e2m5bk
    # @proves s-w3v8cz
    # {#ut-k3v7cn}
    def test_set_colors_saves_a_preset_as_one_configuration_update(self):
        states = {"working": "teal", "completed": "green", "error": "red"}
        with patch("tuicolors_config.update_config", wraps=update_config) as write:
            set_colors(self.project, "*", "*", "bg", states)
        write.assert_called_once()
        app = self.app(directory=self.child)
        for status, expression in states.items():
            self.assertEqual(app.color(status), [(expression, None)])
        self.local.write_text(
            "directory-*:\n- app-codex:\n  - status(working):\n"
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
    # @proves s-tc0146
    # @proves s-t7x6kn
    # {#ut-p8n3rf}
    def test_set_options_matches_the_selected_scope_for_a_state_file(self):
        set_options(self.project, "child", "editor", {"state-file": "logs/state.yml"})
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
    # @proves s-t3wp9j
    # @proves s-c5gs7h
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
        before = self.local.read_bytes()
        with self.assertRaises(ValueError):
            set_variable(self.project, "*", None, "theme.darker.colors.border", "red")
        self.assertEqual(self.local.read_bytes(), before)

    # @proves s-tc0090
    # @proves s-tc0091
    # @proves s-tc0092
    # @proves s-tc0093
    # @proves s-tc0094
    # @proves s-tc0095
    # {#ut-g7r4hx}
    def test_set_theme_replaces_equivalent_includes_and_places_new_reference_last(self):
        self.write(self.themes / "profile.yml", {"colors": {"bg": "navy"}})
        self.write(self.local, [
            {"include": "before"},
            {"app(editor)": {"colors": {"bg": "pink"}}},
            {"directory(*)": [{"include": "also_before"}, {"label": "shared"}]},
            {"app(*)": {"directory(*)": {"include": "nested_before"}}},
        ])
        self.assertEqual(set_theme(self.project, "*", None, "profile"), "profile")
        self.assertEqual(yaml.safe_load(self.local.read_text()), [
            {"app(editor)": {"colors": {"bg": "pink"}}},
            {"directory(*)": [{"label": "shared"}, {"include": "profile"}]},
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
        self.assertEqual(yaml.safe_load(self.local.read_text()), {
            "app(editor)": [{"directory(child)": {"colors": {"bg": "teal"}}}],
            "directory(*)": [{"app(editor)": [{"include": "profile"}]}],
        })
