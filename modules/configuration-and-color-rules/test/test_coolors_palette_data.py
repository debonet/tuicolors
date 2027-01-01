from pathlib import Path
import sys
import unittest

import yaml


bootstrap = next(
    parent / "bin" for parent in Path(__file__).resolve().parents
    if (parent / "bin" / "tuicolors_bootstrap.py").is_file()
)
sys.path.insert(0, str(bootstrap))

from tuicolors_bootstrap import ROOT, add_module_paths

add_module_paths()

from tuicolors_colors import relative_luminance
from tuicolors_themes import theme_pack_files


class CoolorsPaletteDataTests(unittest.TestCase):
    # @proves s-5c0043
    # @proves s-pm4w6x
    # @proves s-t9v4hx
    # @proves s-y7m3jb
    # {#ut-v9m3za}
    def test_each_variant_has_eight_paired_roles_with_legible_ansi_colors(self):
        directory = ROOT / "theme-packs" / "coolors-trending"
        roles = {"black", "red", "green", "yellow", "blue", "purple", "cyan", "white"}
        seen_palettes = set()
        for path in sorted(theme_pack_files(directory).values()):
            theme = yaml.safe_load(path.read_text(encoding="utf-8"))["theme"]
            signature = tuple(
                tuple((role, pair["bg"], pair["font"])
                      for role, pair in sorted(theme[variant]["palette"].items()))
                for variant in ("lighter", "darker")
            )
            self.assertNotIn(signature, seen_palettes, path.name)
            seen_palettes.add(signature)
            for name in ("lighter", "darker"):
                with self.subTest(theme=path.stem, variant=name):
                    variant = theme[name]
                    palette = variant["palette"]
                    self.assertEqual(set(palette), roles)
                    bg = relative_luminance(bytes.fromhex(variant["colors"]["bg"][1:]))
                    for pair in palette.values():
                        self.assertEqual(set(pair), {"bg", "font"})
                        self.assertRegex(pair["bg"], r"^#[0-9a-f]{6}$")
                        self.assertRegex(pair["font"], r"^#[0-9a-f]{6}$")
                        font = relative_luminance(bytes.fromhex(pair["font"][1:]))
                        low, high = sorted((bg, font))
                        self.assertGreaterEqual((high + 0.05) / (low + 0.05), 4.5)
                        swatch_bg = relative_luminance(bytes.fromhex(pair["bg"][1:]))
                        low, high = sorted((swatch_bg, font))
                        self.assertGreaterEqual((high + 0.05) / (low + 0.05), 4.5)

    # @proves s-q9cx3m
    # @proves s-t6vq2b
    # @proves s-z8kn3p
    # @proves s-h7dm4w
    # @proves s-mx9t6c
    # @proves s-5c0041
    # {#ut-j6p4ke}
    def test_cobalt_denim_is_a_palette_variant_pair_in_the_coolors_pack(self):
        directory = ROOT / "theme-packs" / "coolors-trending"
        names = sorted(theme_pack_files(directory).values())
        source = directory / "cobalt_denim"
        self.assertIn(source, names)
        self.assertIn(len(names), range(180, 221))
        sources = set()
        for path in names:
            with path.open(encoding="utf-8") as stream:
                header = stream.readline().strip()
            self.assertTrue(header.startswith(
                "# Palette from Coolors Trending: https://coolors.co/",
            ))
            sources.add(frozenset(header.rsplit("/", 1)[1].split("-")))
            self.assertFalse(path.stem.startswith("coolors_"))
        self.assertEqual(len(sources), len(names))
        document = yaml.safe_load(source.read_text(encoding="utf-8"))
        self.assertNotIn("state(working*)", document)
        self.assertNotIn("state(completed*)", document)
        backgrounds = []
        for label in ("darker", "lighter"):
            colors = document["theme"][label]["colors"]
            self.assertEqual(set(colors), {"bg", "font"})
            bg, font = (
                relative_luminance(bytes.fromhex(colors[channel].removeprefix("#")))
                for channel in ("bg", "font")
            )
            backgrounds.append(bg)
            low, high = sorted((bg, font))
            self.assertGreaterEqual((high + 0.05) / (low + 0.05), 4.5)
        self.assertLess(*backgrounds)

    # @proves s-cc9g5r
    # {#ut-a4f9k2}
    def test_cursor_colors_are_legible_and_coordinate_across_the_pack(self):
        directory = ROOT / "theme-packs" / "coolors-trending"
        for path in sorted(theme_pack_files(directory).values()):
            content = path.read_text(encoding="utf-8")
            swatches = set(content.splitlines()[0].rsplit("/", 1)[1].split("-"))
            theme = yaml.safe_load(content)["theme"]
            for label in ("darker", "lighter"):
                with self.subTest(theme=path.stem, variant=label):
                    terminal = theme[label]["colors"]
                    cursor = theme[label]["cursor"]["colors"]
                    self.assertEqual(set(cursor), {"bg", "font"})
                    chosen = cursor["bg"].removeprefix("#")
                    self.assertIn(chosen, swatches | {
                        terminal["font"].removeprefix("#"), "000000", "ffffff",
                    })
                    terminal_bg, cursor_bg, cursor_font = (
                        relative_luminance(bytes.fromhex(color.removeprefix("#")))
                        for color in (terminal["bg"], cursor["bg"], cursor["font"])
                    )
                    low, high = sorted((terminal_bg, cursor_bg))
                    self.assertGreaterEqual((high + 0.05) / (low + 0.05), 3)
                    low, high = sorted((cursor_bg, cursor_font))
                    self.assertGreaterEqual((high + 0.05) / (low + 0.05), 4.5)
