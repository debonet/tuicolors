from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "bin"))

from tuicolors_bootstrap import add_module_paths

add_module_paths()

import tuicolors_colors as colors


class ColorEvidenceTests(unittest.TestCase):
    # @proves s-tc0039
    # {#ut-f9qx3a}
    def test_catalog_is_loaded_from_a_separate_data_file(self):
        catalog_name = "tuicolors_named_colors.yml"
        catalog = Path(colors.__file__).with_name(catalog_name)
        self.assertTrue(catalog.is_file())
        with TemporaryDirectory(dir=ROOT / "tmp") as workspace:
            location = Path(workspace)
            (location / catalog_name).write_text(
                "Fixture sea: '#011223'\n", encoding="utf-8"
            )
            with patch.object(colors, "__file__", str(location / "colors.py")):
                self.assertEqual(
                    colors.named_colors.__wrapped__(), {"fixturesea": "#011223"}
                )

    # @proves s-tc0040
    # {#ut-f4ws7t}
    def test_named_color_ignores_case_and_separators(self):
        for name in (
            "Long Distance", "LONG-DISTANCE", "longdistance", "long_distance",
            "long.distance", "long⚡distance", "long$distance", "long,distance",
        ):
            with self.subTest(name=name):
                self.assertEqual(colors.named_color(name), "#6f456e")

    # @proves s-tc0038
    # {#ut-u3th2p}
    def test_resolver_accepts_color_forms_and_terminal_default(self):
        self.assertEqual(colors.resolve("blue"), "#0000ff")
        self.assertEqual(colors.resolve("#AbCdEf"), "#abcdef")
        self.assertEqual(colors.resolve("(12, 23, 45)"), "#0c172d")
        self.assertIsNone(colors.resolve("default"))
        with self.assertRaisesRegex(ValueError, "between 0 and 255"):
            colors.resolve("(300, 23, 45)")

    # @proves s-tc0043
    # @proves s-tc0044
    # @proves s-tc0045
    # {#ut-x2mq8n}
    def test_rgb_multipliers_accumulate_round_and_clamp(self):
        self.assertEqual(colors.resolve("dark #646464"), "#505050")
        self.assertEqual(colors.resolve("light #646464"), "#787878")
        self.assertEqual(colors.resolve("1.5 * 2 * (100, 3, 0)"), "#ff0900")
        self.assertEqual(colors.resolve("0.5 * (3, 5, 7)"), "#020204")

    # @proves s-tc0046
    # @proves s-tc0047
    # @proves s-tc0048
    # @proves s-tc0049
    # {#ut-z3hg2c}
    def test_hsv_opposites_follow_inside_out_modifier_order(self):
        self.assertEqual(colors.resolve("opposite_hue (64,128,192)"), "#c08040")
        self.assertEqual(colors.resolve("opposite_hue magenta"), "#00ff00")
        self.assertEqual(
            colors.resolve("opposite_saturation (64,128,192)"), "#80a0c0"
        )
        self.assertEqual(
            colors.resolve("opposite_brightness (64,128,192)"), "#152a3f"
        )
        self.assertEqual(colors.resolve("opposite_brightness 0.8 * red"), "#330000")
        self.assertEqual(colors.resolve("dark opposite_brightness red"), "#000000")
        self.assertEqual(
            colors.resolve("opposite_brightness light #ececec"), "#000000"
        )

    # @proves s-tc0041
    # @proves s-tc0042
    # @proves s-g3d9u6
    # {#ut-k9fp7q}
    def test_catalog_precedence_and_unambiguous_sequences(self):
        named_shade = colors.parse_pattern("dark red")
        self.assertEqual(colors.resolve(named_shade.frames[0][0]), "#8b0000")
        multiplier = colors.parse_pattern("0.8 * red")
        self.assertEqual(colors.resolve(multiplier.frames[0][0]), "#cc0000")
        self.assertFalse(colors.parse_pattern("blue, gray").repeat)
        explicit = colors.parse_pattern("blue, 250ms, gray, 1000")
        self.assertTrue(explicit.repeat)
        self.assertEqual(explicit.frames, [("blue", 0.25), ("gray", 1.0)])
        self.assertEqual(colors.parse_pattern(["blue", "gray"]).frames, [
            ("blue", None), ("gray", None),
        ])

    # @proves s-tc0052
    # @proves s-tc0056
    # @proves s-tc0057
    # @proves s-tc0060
    # @proves s-h6p4k8
    # {#ut-c6kp5t}
    def test_references_keep_frame_timing_inside_the_total_window(self):
        available = {
            "accent": [("red", 0.3), ("blue", 0.4)],
            "status(working).colors.bg": [("green", 0.9), ("cyan", 0.3)],
            "status(working).colors.font": [("white", 0.8)],
        }
        pattern = colors.parse_pattern([
            "2 * $accent", "$status(working).colors.bg", 700,
            "$status(working).colors.font", "gray",
        ])
        frames = pattern.expand(available.__getitem__)
        self.assertEqual(frames[:2], [("2 * red", 0.3), ("2 * blue", 0.4)])
        self.assertEqual(
            frames[2][0].frames, tuple(available["status(working).colors.bg"])
        )
        self.assertEqual(frames[2][1], 0.7)
        self.assertEqual(frames[3:], [("white", 0.8), ("gray", 0.5)])

    # @proves s-q9v4e2
    # @proves s-v5q2n4
    # @proves s-n8z3m7
    # {#ut-v6m2qr}
    def test_parser_accepts_nested_lists_and_rejects_recursive_lists(self):
        pattern = colors.parse_pattern([["red", 200], 100, "blue", "STOP"])
        nested, duration = pattern.frames[0]
        self.assertEqual(nested.frames, [("red", .2)])
        self.assertEqual(duration, .1)
        self.assertEqual(pattern.frames[1], ("blue", float("inf")))
        recursive = ["red"]
        recursive.append(recursive)
        with self.assertRaisesRegex(ValueError, "circular color pattern"):
            colors.parse_pattern(recursive)

    # @proves s-m3c7y8
    # @proves s-j9f4m6
    # @proves s-n9e2k6
    # @proves s-k4a9r2
    # @proves s-c7h2f4
    # {#ut-p4m7x2}
    def test_nested_patterns_keep_one_compact_pass_and_resolve_stop(self):
        natural = colors.checked_frames([["red", 300, "green"], "blue"])
        self.assertEqual(natural, [("red", .3), ("green", .5), ("blue", .5)])

        budget = colors.checked_frames([
            [["red", 300], 100, "green", "STOP"], 10**12,
            "blue", "stop",
        ])
        self.assertEqual(budget[0][1], 10**9)
        outer = budget[0][0].frames
        self.assertEqual(len(outer), 2)
        self.assertEqual(outer[0][0].frames, (("red", .3),))
        self.assertEqual(outer[0][1], .1)
        self.assertEqual(outer[1], ("green", float("inf")))
        self.assertEqual(budget[1], ("blue", float("inf")))
        self.assertEqual(colors.checked_frames("red"), [("red", None)])

        held = colors.checked_frames([["red", "green"], "stop"])
        self.assertEqual(held[0][0].frames, (("red", .5), ("green", .5)))
        self.assertEqual(held[0][1], float("inf"))

    # @proves s-tc0192
    # @proves s-tc0193
    # {#ut-b8j6sn}
    def test_legacy_colors_and_references_convert_to_structured_status(self):
        for prefix in ("color", "colordef", "bgcolor", "color-bg", "bg-color"):
            with self.subTest(prefix=prefix):
                self.assertEqual(
                    colors.structured_color_rule(f"{prefix}-working", "blue"),
                    ("status(working)", {"colors": {"bg": "blue"}}),
                )
        self.assertEqual(
            colors.structured_color_rule(
                "font-color-completed", ["$color-bg-working", 700, "white"]
            ),
            ("status(completed)", {"colors": {
                "font": ["$status(working).colors.bg", 700, "white"]
            }}),
        )
        self.assertEqual(colors.structured_color_rule("colors", {
            "bg": [["$color-bg-working", 700, "white"], 1000],
        }), ("colors", {
            "bg": [["$status(working).colors.bg", 700, "white"], 1000],
        }))
