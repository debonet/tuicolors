from pathlib import Path
import sys
import unittest


bootstrap_dir = next(
    parent / "bin" for parent in Path(__file__).resolve().parents
    if (parent / "bin" / "tuicolors_bootstrap.py").is_file()
)
sys.path.insert(0, str(bootstrap_dir))

from tuicolors_bootstrap import add_module_paths

add_module_paths()

from tuicolors_colors import resolve


class ColorContrastTests(unittest.TestCase):
    # @proves s-tc0050
    # {#ut-ugg4sn}
    def test_contrast_uses_relative_luminance_at_the_mid_gray_threshold(self):
        self.assertEqual(resolve("contrast #7f7f7f"), "#ffffff")
        self.assertEqual(resolve("contrast #808080"), "#000000")
        self.assertEqual(resolve("contrast dark #808080"), "#ffffff")
        self.assertEqual(resolve("contrast light #808080"), "#000000")
        self.assertEqual(resolve("contrast blue"), "#ffffff")
        self.assertEqual(resolve("contrast lime"), "#000000")
