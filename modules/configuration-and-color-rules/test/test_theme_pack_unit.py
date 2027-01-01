import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


bootstrap_dir = next(
    parent / "bin" for parent in Path(__file__).resolve().parents
    if (parent / "bin" / "tuicolors_bootstrap.py").is_file()
)
sys.path.insert(0, str(bootstrap_dir))

from tuicolors_bootstrap import ROOT, add_module_paths

add_module_paths()

from tuicolors_themes import (
    ThemeResolver,
    install_theme,
    install_theme_pack,
    installed_themes,
    migrate_theme_registry,
    theme_pack_files,
    uninstall_theme,
    write_text,
)


def palette(color):
    return f"- state(working): {{colors: {{bg: {color}}}}}\n"


class ThemePackUnitTests(unittest.TestCase):
    def setUp(self):
        (ROOT / "tmp").mkdir(exist_ok=True)
        workspace = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.addCleanup(workspace.cleanup)
        self.workspace = Path(workspace.name).resolve()
        self.pack = self.workspace / "local themes"
        self.pack.mkdir()
        config_home = self.workspace / "config"
        self.installed = config_home / "tuicolors" / "themes"
        self.env = {"XDG_CONFIG_HOME": str(config_home)}
        self.shared = self.workspace / "installation" / "themes"
        shared = patch("tuicolors_themes.SHARED_THEME_DIRS", (self.shared,))
        shared.start()
        self.addCleanup(shared.stop)

    def put_theme(self, file, content):
        source = self.pack / file
        source.write_text(content, encoding="utf-8")
        return source

    # @proves s-h5xy9z
    # {#ut-z4a6r1}
    def test_pack_write_failure_restores_previous_installation(self):
        installed_coral = self.installed / "coral"
        write_text(installed_coral, palette("teal"))
        self.put_theme("coral", palette("orange"))
        self.put_theme("ocean", "include: coral\n")
        self.put_theme("surf", palette("blue"))

        def fail_on_surf(target, content):
            if target.name == "surf":
                raise OSError("simulated write failure")
            write_text(target, content)

        with patch.dict(os.environ, self.env):
            with patch("tuicolors_themes.write_text", side_effect=fail_on_surf):
                with self.assertRaisesRegex(OSError, "simulated write failure"):
                    install_theme(self.pack, replace=True, normalize=lambda value: value)
        self.assertEqual(sorted(path for path in self.installed.iterdir() if not path.suffix and not path.name.startswith(".")), [installed_coral])
        self.assertEqual(installed_coral.read_text(), palette("teal"))

    # @proves s-h5xy9z
    # {#ut-a2w6k8}
    def test_pack_install_can_keep_existing_themes(self):
        write_text(self.installed / "coral", palette("teal"))
        self.put_theme("coral", palette("orange"))
        self.put_theme("ocean.yaml", palette("blue"))

        with patch.dict(os.environ, self.env):
            install_theme(
                self.pack, replace=False, normalize=lambda value: value, skip_existing=True
            )

        self.assertEqual((self.installed / "coral").read_text(), palette("teal"))
        self.assertEqual((self.installed / "ocean").read_text(), palette("blue"))

    # @proves s-h5xy9z
    # @proves s-f8nd6q
    # @proves s-c9qy2h
    # @proves s-d3vp9w
    # @proves s-c5k9tw
    # {#ut-d8k7pv}
    def test_theme_packs_share_the_installer_and_keep_individual_names(self):
        root = ROOT / "modules" / "default-theme-pack"
        stock_names = set(theme_pack_files(root))
        source = self.put_theme("ocean.yaml", palette("blue"))
        target = self.installed / "ocean"
        with patch.dict(os.environ, self.env):
            install_theme(source, replace=False, normalize=lambda value: value)
            before = target.read_bytes()
            install_theme_pack(
                self.pack, replace=True, normalize=lambda value: value,
                skip_existing=False,
            )
            self.assertEqual(target.read_bytes(), before)
            source.write_text(palette("teal"))
            install_theme_pack(
                self.pack, replace=True, normalize=lambda value: value,
                skip_existing=False,
            )
            self.assertEqual(target.read_text(), palette("teal"))
            install_theme_pack(
                root, replace=False, normalize=lambda value: value,
                skip_existing=False,
            )
            self.assertEqual(set(installed_themes()),
                             stock_names | {"ocean"})
            rule, identity = ThemeResolver().expand(
                {"include": "ocean"}, self.workspace / ".tuicolors",
            )
            self.assertEqual(rule.value, {"colors": {"bg": "teal"}})
            self.assertEqual(identity.value, {"name": "ocean"})

    # @proves s-tc0085
    # @proves s-tc0086
    # @proves s-tc0087
    # @proves s-nm4r8p
    # {#ut-m7p2fd}
    def test_install_named_yaml_with_explicit_replacement(self):
        theme = self.put_theme("deep-ocean_2.yaml", palette("blue"))
        invalid = self.put_theme("Ocean.yaml", palette("blue"))
        for environment, registry in (
            (self.env, self.installed),
            ({"HOME": str(self.workspace)}, self.workspace / ".config/tuicolors/themes"),
        ):
            with self.subTest(registry=registry), patch.dict(os.environ, environment, clear=True):
                install_theme(theme, replace=False, normalize=lambda value: value)
                self.assertEqual((registry / "deep-ocean_2").read_text(),
                                 theme.read_text())
                with self.assertRaisesRegex(ValueError, "use --replace"):
                    install_theme(theme, replace=False, normalize=lambda value: value)
                with self.assertRaisesRegex(ValueError, "lowercase identifier"):
                    install_theme(invalid, replace=False, normalize=lambda value: value)
                install_theme(theme, replace=True, normalize=lambda value: value)

    # @proves s-tc0088
    # @proves s-w4k7tv
    # {#ut-v8f3nc}
    def test_list_reads_only_installed_theme_names(self):
        for name in ("b", "a", "invalid name", "c.yaml"):
            write_text(self.installed / name, palette("blue"))
        write_text(self.shared / "c", palette("orange"))
        write_text(self.shared / "shared_only", palette("orange"))
        (self.installed / "directory").mkdir()
        with patch.dict(os.environ, self.env):
            self.assertEqual(installed_themes(), ["a", "b", "c", "shared_only"])

    # @proves s-h9r3kx
    # {#ut-n4y7pr}
    def test_migration_removes_suffixes_and_preserves_conflicting_themes(self):
        legacy = self.installed / "coral.yml"
        target = self.installed / "coral"
        earlier = self.installed / "blue.yaml"
        write_text(legacy, palette("red"))
        write_text(target, palette("teal"))
        write_text(earlier, palette("blue"))
        with patch.dict(os.environ, self.env):
            with self.assertRaisesRegex(ValueError, "already has a theme"):
                migrate_theme_registry()
            self.assertEqual(target.read_text(), palette("teal"))
            self.assertEqual(legacy.read_text(), palette("red"))
            self.assertTrue(earlier.is_file())
            target.unlink()
            migrate_theme_registry()
            migrate_theme_registry()
        self.assertEqual(target.read_text(), palette("red"))
        self.assertEqual((self.installed / "blue").read_text(), palette("blue"))
        self.assertFalse(legacy.exists())
        self.assertFalse(earlier.exists())

    # @proves s-tc0089
    # {#ut-d9n2fh}
    def test_uninstall_preserves_configuration_references_and_other_themes(self):
        config = self.workspace / ".tuicolors"
        write_text(config, "include: ocean\n")
        write_text(self.installed / "ocean", palette("blue"))
        write_text(self.installed / "reef", palette("red"))
        with patch.dict(os.environ, self.env):
            uninstall_theme("ocean")
            with self.assertRaisesRegex(ValueError, "not installed"):
                uninstall_theme("ocean")
        self.assertEqual(config.read_text(), "include: ocean\n")
        self.assertFalse((self.installed / "ocean").exists())
        self.assertEqual((self.installed / "reef").read_text(), palette("red"))

    # @proves s-tc0068
    # @proves s-tc0069
    # @proves s-tc0071
    # @proves s-tc0074
    # @proves s-tc0075
    # @proves s-nh2f6k
    # @proves s-nr8g4w
    # @proves s-ni7c3q
    # {#ut-e8j7px}
    def test_named_includes_expand_in_place_and_can_repeat(self):
        write_text(self.installed / "blue", "accent: blue\n")
        write_text(self.installed / "nested", "- theme: blue\n- accent: teal\n")
        config = self.workspace / ".tuicolors"
        write_text(self.workspace / "relative", "accent: silver\n")
        with patch.dict(os.environ, self.env):
            result = list(ThemeResolver().expand([
                {"accent": "red"},
                {"include": "nested"},
                {"include": "./relative"},
                {"include": "blue"},
            ], config))
        self.assertEqual([(rule.key, rule.value) for rule in result], [
            ("accent", "red"), ("accent", "blue"),
            ("theme", {"name": "blue"}),
            ("accent", "teal"), ("theme", {"name": "nested"}),
            ("accent", "silver"),
            ("accent", "blue"), ("theme", {"name": "blue"}),
        ])

    # @proves s-tc0070
    # @proves s-x7dp2x
    # @proves s-v7x3nd
    # @proves s-m4d8tk
    # @proves s-h9v3cm
    # @proves s-j3k8wm
    # {#ut-e2d6jq}
    def test_registry_resolution_and_relative_theme_paths(self):
        write_text(self.installed / "onyx_denim", "accent: black\n")
        write_text(self.installed / "config.yml", "accent: gold\n")
        nested = self.workspace / "nested"
        nested.mkdir()
        write_text(nested / "config.yml", "accent: red\n")
        source = nested / ".tuicolors"
        apps = self.workspace / "installation" / "tuicolors_apps"
        app_theme = apps / "editor" / "theme"
        write_text(app_theme, "accent: yellow\n")
        write_text(self.installed / "app_editor", "accent: gray\n")
        write_text(self.installed / "personal", "accent: teal\n")
        write_text(self.installed / "shared", "accent: purple\n")
        shared_theme = self.shared / "shared"
        write_text(shared_theme, "accent: blue\n")
        with patch.dict(os.environ, self.env), patch("tuicolors_themes.APP_THEME_DIR", apps):
            resolver = ThemeResolver()
            [rule] = resolver.expand({"include": "config.yml"}, source)
            self.assertEqual(rule.value, "red")
            write_text(nested / "migrated", "accent: teal\n")
            [rule] = resolver.expand({"include": "./migrated.yml"}, source)
            self.assertEqual(rule.value, "teal")
            rule, _ = resolver.expand({"include": "coolors_onyx_denim"}, source)
            self.assertEqual(rule.value, "black")
            for name, color in (("theme(shared)", "blue"), ("shared", "purple"),
                                ("theme(personal)", "teal"), ("app(editor)", "yellow"),
                                ("app_editor", "yellow")):
                with self.subTest(name=name):
                    rule, _ = resolver.expand({"include": name}, source)
                    self.assertEqual(rule.value, color)
            self.assertEqual({shared_theme, app_theme} - resolver.stamps.keys(), set())
            with self.assertRaisesRegex(ValueError, "invalid named include"):
                list(resolver.expand({"include": "app(../../editor)"}, source))
            write_text(shared_theme, "accent: orange\n")
            rule, identity = ThemeResolver().expand({"include": "theme(shared)"}, source)
            self.assertEqual((rule.value, identity.value), ("orange", {"name": "shared"}))

    # @proves s-5c0042
    # @proves s-b7m5rx
    # {#ut-az7s3k}
    def test_theme_installs_only_its_referenced_wallpapers_for_file_and_pack(self):
        portrait = Path("wallpapers/ocean/portrait.png")
        landscape = Path("wallpapers/dune/assets/landscape.png")
        ocean = self.put_theme("ocean",
                               f"theme:\n  lighter:\n    wallpaper: {portrait}\n")
        self.put_theme("dune", f"app(editor):\n  - state(blocked):\n"
                                 f"      wallpaper: {landscape}\n")
        for path, data in ((portrait, b"portrait"), (landscape, b"landscape")):
            image = self.pack / path
            image.parent.mkdir(parents=True, exist_ok=True)
            image.write_bytes(data)
        unused = portrait.with_name("unused.png")
        (self.pack / unused).write_bytes(b"unused")
        with patch.dict(os.environ, self.env):
            install_theme(ocean, replace=False, normalize=lambda value: value)
            self.assertEqual((self.installed / portrait).read_bytes(), b"portrait")
            self.assertFalse((self.installed / landscape).exists())
            self.assertFalse((self.installed / unused).exists())
            (self.pack / portrait).write_bytes(b"changed")
            install_theme(self.pack, replace=False,
                          normalize=lambda value: value, skip_existing=True)
            self.assertEqual((self.installed / portrait).read_bytes(), b"portrait")
            self.assertEqual((self.installed / landscape).read_bytes(), b"landscape")
            self.assertFalse((self.installed / unused).exists())
            self.assertEqual((self.installed / "dune").read_text(),
                             (self.pack / "dune").read_text())

            (self.pack / landscape).unlink()
            with self.assertRaisesRegex(ValueError, "cannot read wallpaper"):
                install_theme(self.pack, replace=True, normalize=lambda value: value)
            self.assertEqual((self.installed / portrait).read_bytes(), b"portrait")
            self.assertEqual((self.installed / landscape).read_bytes(), b"landscape")

    # @proves s-h5xy9z
    # {#ut-sc8pn4}
    def test_pack_failure_restores_updated_wallpapers_with_shared_basename(self):
        for name in ("first", "second"):
            path = Path("wallpapers") / name / "state.png"
            self.put_theme(f"{name}",
                           f"state(working):\n  wallpaper: {path}\n")
            source_image = self.pack / path
            source_image.parent.mkdir(parents=True)
            source_image.write_text(f"updated {name}")
            write_text(self.installed / path, f"original {name}")

        def fail_on_second(target, content):
            if target.name == "second":
                raise OSError("simulated write failure")
            write_text(target, content)

        with patch.dict(os.environ, self.env):
            with patch("tuicolors_themes.write_text", side_effect=fail_on_second):
                with self.assertRaisesRegex(OSError, "simulated write failure"):
                    install_theme(self.pack, replace=True, normalize=lambda value: value)
        self.assertFalse((self.installed / "first").exists())
        for name in ("first", "second"):
            path = self.installed / "wallpapers" / name / "state.png"
            self.assertEqual(path.read_text(), f"original {name}")

    # @proves s-tc0099
    # @proves s-tc0100
    # {#ut-y2k8qw}
    def test_theme_load_errors_preserve_the_source_and_include_chain(self):
        source = self.workspace / ".tuicolors"
        write_text(self.installed / "outer", "- include: inner\n")
        inner = self.installed / "inner"
        write_text(inner, "- include: missing\n")
        with patch.dict(os.environ, self.env):
            with self.assertRaisesRegex(
                ValueError, r"inner.*missing.*outer -> inner -> missing",
            ):
                list(ThemeResolver().expand({"include": "outer"}, source))
            write_text(inner, "- include: outer\n")
            with self.assertRaisesRegex(
                ValueError, r"inner.*circular.*outer -> inner -> outer",
            ):
                list(ThemeResolver().expand({"include": "outer"}, source))
            write_text(inner, "- accent: [\n")
            with self.assertRaisesRegex(ValueError, r"(?s)inner.*outer -> inner"):
                list(ThemeResolver().expand({"include": "outer"}, source))
