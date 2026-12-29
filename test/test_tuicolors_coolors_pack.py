# @spec specs/v3-shell-colors.md
from pathlib import Path
import re
import sys
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "theme-packs" / "coolors-trending"
sys.path.insert(0, str(ROOT / "bin"))

from tuicolors_colors import relative_luminance


class CoolorsThemePackTests(unittest.TestCase):
    # @proves s-q9cx3m
    # @proves s-t6vq2b
    # @proves s-z8kn3p
    # @proves s-h7dm4w
    # @proves s-mx9t6c
    # {#it-8mv3qk}
    def test_coolors_pack_uses_distinct_source_palettes_with_legible_colors(self):
        themes = sorted(PACK.glob("*.yml"))
        self.assertIn(len(themes), range(180, 221))
        stock_names = {theme.stem for theme in (ROOT / "themes").glob("*.yml")}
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
