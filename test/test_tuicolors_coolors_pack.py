from pathlib import Path
import re
import sys
import unittest

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))

from tuicolors_bootstrap import ROOT, add_module_paths

add_module_paths()

from tuicolors_colors import relative_luminance
from tuicolors_themes import theme_pack_files


PACK = ROOT / "theme-packs" / "coolors-trending"


class CoolorsThemePackTests(unittest.TestCase):
    # @proves s-tc0084
    # {#it-q8vy3c}
    def test_bundled_palette_roles_are_separate_from_stock_and_coolors_themes(self):
        roots = (ROOT / "modules/default-theme-pack", PACK)
        for root in roots:
            sources = sorted(theme_pack_files(root).values())
            self.assertTrue(sources)
            for source in sources:
                with self.subTest(theme=source.stem):
                    settings = yaml.safe_load(source.read_text(encoding="utf-8"))
                    self.assertIn("lighter", settings["theme"])
                    self.assertIn("darker", settings["theme"])
                    self.assertFalse(any(
                        key.startswith(("status(working", "status(completed"))
                        for key in settings
                    ))

    # @proves s-q9cx3m
    # @proves s-t6vq2b
    # @proves s-z8kn3p
    # @proves s-h7dm4w
    # @proves s-mx9t6c
    # {#it-8mv3qk}
    def test_coolors_pack_uses_distinct_source_palettes_with_legible_colors(self):
        themes = sorted(theme_pack_files(PACK).values())
        self.assertIn(len(themes), range(180, 221))
        stock = ROOT / "modules" / "default-theme-pack"
        stock_names = {theme.stem for theme in theme_pack_files(stock).values()}
        self.assertTrue(stock_names.isdisjoint(theme.stem for theme in themes))
        palettes = set()
        layouts = set()
        for theme in themes:
            with self.subTest(theme=theme.stem):
                self.assertFalse(theme.stem.startswith("coolors_"))
                source, content = theme.read_text(encoding="utf-8").split("\n", 1)
                match = re.fullmatch(r"# Palette from Coolors Trending: https://coolors\.co/"
                                     r"([0-9a-f]{6}(?:-[0-9a-f]{6})+)", source)
                self.assertIsNotNone(match)
                palettes.add(frozenset(match[1].split("-")))
                variants = yaml.safe_load(content)["theme"]
                self.assertTrue(variants["description"])
                layout = []
                background_luminances = []
                for variant in ("darker", "lighter"):
                    colors = variants[variant]["colors"]
                    self.assertEqual(set(colors), {"bg", "font"})
                    luminances = []
                    for channel in ("bg", "font"):
                        color = colors[channel]
                        self.assertRegex(color, r"^#[0-9a-f]{6}$")
                        layout.append(color)
                        luminances.append(relative_luminance(bytes.fromhex(color[1:])))
                    background_luminances.append(luminances[0])
                    darker, lighter = sorted(luminances)
                    self.assertGreaterEqual((lighter + 0.05) / (darker + 0.05), 4.5)
                self.assertGreater(background_luminances[1], background_luminances[0])
                layouts.add(tuple(layout))
        self.assertEqual(len(palettes), len(themes))
        self.assertEqual(len(layouts), len(themes))
