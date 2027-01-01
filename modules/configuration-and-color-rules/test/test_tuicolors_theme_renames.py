import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml

bootstrap_dir = next(
    parent / "bin" for parent in Path(__file__).resolve().parents
    if (parent / "bin" / "tuicolors_bootstrap.py").is_file()
)
sys.path.insert(0, str(bootstrap_dir))

from tuicolors_bootstrap import ROOT, add_module_paths

add_module_paths()

from tuicolors_files import read_yaml
from tuicolors_theme_history import (
    merge_theme_history, recently_used_first, record_theme_use, theme_history_path,
)
from tuicolors_themes import (
    ThemeResolver, installed_themes, migrate_coolors_themes, theme_directory,
)


class ThemeRenameTests(unittest.TestCase):
    def setUp(self):
        (ROOT / "tmp").mkdir(exist_ok=True)
        temporary = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name).resolve()
        env = patch.dict(os.environ, {
            "XDG_CONFIG_HOME": str(self.directory / "config"),
            "XDG_STATE_HOME": str(self.directory / "state"),
        })
        env.start()
        self.addCleanup(env.stop)
        shared = patch("tuicolors_themes.SHARED_THEME_DIRS", ())
        shared.start()
        self.addCleanup(shared.stop)
        theme_directory().mkdir(parents=True)

    def put_theme(self, name, content):
        path = theme_directory() / f"{name}"
        path.write_text(content, encoding="utf-8")
        return path

    def put_history(self, history):
        path = theme_history_path()
        path.parent.mkdir(parents=True)
        path.write_text(yaml.safe_dump(history), encoding="utf-8")

    def resolve(self, resolver, name):
        rule, _ = resolver.expand({"include": name}, self.directory / ".tuicolors")
        return rule.value

    # @proves s-w6mv4z
    # @proves s-b5nj3p
    # {#ut-x3j9q7}
    def test_migrates_only_historical_names_and_preserves_custom_file_bytes(self):
        custom = "# Custom adjustment\naccent: '#123456'\n"
        legacy = self.put_theme("coolors_cobalt_denim", custom)
        untouched = self.put_theme("coolors_my_palette", "accent: teal\n")

        aliases = migrate_coolors_themes()

        self.assertEqual(aliases, {"coolors_cobalt_denim": "cobalt_denim"})
        self.assertEqual(installed_themes(), ["cobalt_denim", "coolors_my_palette"])
        self.assertEqual(untouched.read_text(), "accent: teal\n")
        self.assertFalse(legacy.exists())
        canonical = theme_directory() / "cobalt_denim"
        self.assertEqual(canonical.read_bytes(), custom.encode())
        self.assertEqual(migrate_coolors_themes(), aliases)

    # @proves s-v4kq8d
    # {#ut-c2f6h8}
    def test_deduplicates_identical_rules_and_merges_recent_history(self):
        self.put_theme("coolors_wine_denim", "# Old comment\naccent: red\n")
        canonical = self.put_theme("wine_denim", "# Local comment\naccent: red\n")
        self.put_theme("coolors_lagoon_denim", "accent: teal\n")
        self.assertEqual(migrate_coolors_themes(), {
            "coolors_wine_denim": "wine_denim",
            "coolors_lagoon_denim": "lagoon_denim",
        })
        self.assertEqual(installed_themes(), ["lagoon_denim", "wine_denim"])
        self.assertEqual(canonical.read_text(), "# Local comment\naccent: red\n")

    # @proves s-g3tp6n
    # @proves s-b5nj3p
    # {#ut-k8j5q2}
    def test_keeps_colliding_definitions_and_routes_old_name_to_custom_definition(self):
        self.put_theme("coolors_cocoa_denim", "accent: purple\n")
        self.put_theme("cocoa_denim", "accent: green\n")
        self.put_theme("cocoa_denim_legacy", "accent: orange\n")
        aliases = migrate_coolors_themes()

        self.assertEqual(aliases, {"coolors_cocoa_denim": "cocoa_denim_legacy_2"})
        self.assertEqual(installed_themes(), [
            "cocoa_denim", "cocoa_denim_legacy", "cocoa_denim_legacy_2",
        ])
        self.assertEqual((theme_directory() / "cocoa_denim").read_text(), "accent: green\n")
        self.assertEqual((theme_directory() / "cocoa_denim_legacy_2").read_text(),
                         "accent: purple\n")

    # @proves s-x7dp2x
    # @proves s-f8qs4k
    # {#it-z6f4xb}
    def test_migrated_collision_keeps_lookup_and_history_compatibility(self):
        self.put_theme("coolors_cocoa_denim", "accent: purple\n")
        self.put_theme("cocoa_denim", "accent: green\n")
        self.put_theme("cocoa_denim_legacy", "accent: orange\n")
        self.put_history({"coolors_cocoa_denim": 30, "cocoa_denim": 100})
        merge_theme_history(migrate_coolors_themes())
        resolver = ThemeResolver()
        self.assertEqual(self.resolve(resolver, "cocoa_denim"), "green")
        self.assertEqual(self.resolve(resolver, "coolors_cocoa_denim"), "purple")
        self.assertIn(theme_directory() / "coolors_cocoa_denim", resolver.stamps)
        self.assertIn(theme_directory() / "cocoa_denim_legacy_2", resolver.stamps)
        self.assertIn(theme_directory() / ".coolors-renames", resolver.stamps)
        self.assertEqual(read_yaml(theme_history_path()), {
            "cocoa_denim": 100, "cocoa_denim_legacy_2": 30,
        })

        with patch("tuicolors_theme_history.time.time_ns", return_value=200):
            with record_theme_use("coolors_cocoa_denim"):
                pass
        self.assertEqual(read_yaml(theme_history_path()), {
            "cocoa_denim": 100, "cocoa_denim_legacy_2": 200,
        })

        self.put_theme("coolors_cocoa_denim", "accent: white\n")
        self.assertEqual(self.resolve(ThemeResolver(), "coolors_cocoa_denim"), "white")

    # @proves s-f8qs4k
    # @proves s-a6hr7c
    # {#ut-y4hr8g}
    def test_merge_history_keeps_each_latest_use_after_migration(self):
        self.put_theme("wine_denim", "accent: red\n")
        self.put_theme("lagoon_denim", "accent: teal\n")
        self.put_history({
            "coolors_wine_denim": 30, "wine_denim": 20,
            "coolors_lagoon_denim": 40, "unrelated": 50,
        })
        self.assertEqual(recently_used_first(["wine_denim", "lagoon_denim"]),
                         ["lagoon_denim", "wine_denim"])
        aliases = {"coolors_wine_denim": "wine_denim", "coolors_lagoon_denim": "lagoon_denim"}
        merge_theme_history(aliases)
        self.assertEqual(read_yaml(theme_history_path()), {
            "wine_denim": 30, "lagoon_denim": 40, "unrelated": 50,
        })
        merge_theme_history(aliases)
        self.assertEqual(read_yaml(theme_history_path())["wine_denim"], 30)

    # @proves s-a8wn4m
    # {#ut-m9w6hh}
    def test_history_uses_its_own_xdg_directory_and_home_fallback(self):
        with patch.dict(os.environ, {"HOME": str(self.directory)}, clear=True):
            path = theme_history_path()
            self.assertEqual(path, self.directory / ".local/state/tuicolors/theme-history")
        with patch.dict(os.environ, {"XDG_STATE_HOME": str(self.directory / "state")}):
            path = theme_history_path()
            self.assertEqual(path, self.directory / "state/tuicolors/theme-history")

    # @proves s-x7dp2x
    # {#ut-w7p4z3}
    def test_old_known_name_resolves_without_local_migration_history(self):
        self.put_theme("onyx_denim", "accent: black\n")
        self.put_theme("invented", "accent: cyan\n")

        resolver = ThemeResolver()
        self.assertEqual(self.resolve(resolver, "coolors_onyx_denim"), "black")
        with self.assertRaisesRegex(ValueError, "coolors_invented.*is not installed"):
            self.resolve(resolver, "coolors_invented")

    # @proves s-v4kq8d
    # @proves s-b5nj3p
    # {#ut-v2q5x8}
    def test_replaces_an_identical_symlink_that_depends_on_the_old_file(self):
        source = self.put_theme("coolors_onyx_denim", "accent: black\n")
        target = theme_directory() / "onyx_denim"
        target.symlink_to(source.name)

        self.assertEqual(
            migrate_coolors_themes(), {"coolors_onyx_denim": "onyx_denim"}
        )
        self.assertFalse(source.exists())
        self.assertEqual(target.read_text(), "accent: black\n")

    # @proves s-g3tp6n
    # {#ut-p5c8k2}
    def test_collision_suffix_avoids_other_pack_theme_names(self):
        self.put_theme("coolors_cobalt_denim", "accent: purple\n")
        self.put_theme("cobalt_denim", "accent: green\n")

        with patch("tuicolors_themes.historical_coolors_names", return_value={
            "cobalt_denim", "cobalt_denim_legacy",
        }):
            self.assertEqual(migrate_coolors_themes(), {
                "coolors_cobalt_denim": "cobalt_denim_legacy_2",
            })
        self.assertEqual(installed_themes(), ["cobalt_denim", "cobalt_denim_legacy_2"])
