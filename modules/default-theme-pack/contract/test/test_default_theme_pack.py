from pathlib import Path

import yaml


PACK = Path(__file__).resolve().parents[2]
FALLBACK_BACKGROUNDS = {"black": "#000000", "0.64 * gray": "#525252"}
ANSI_ROLES = {"black", "red", "green", "yellow", "blue", "purple", "cyan", "white"}


def stock_themes():
    return sorted(path for path in PACK.iterdir()
                  if path.is_file() and not path.suffix and path.name[0].islower())


# @proves s-j4mt7k
# @proves s-tc0083
# @proves s-b4w9kp
# {#ut-q5w9hr}
def test_stock_theme_pack_and_fallback():
    themes = stock_themes()
    assert len(themes) == 21
    assert not list(PACK.glob("*.yml"))
    assert PACK / "default" in themes
    for path in themes:
        theme = yaml.safe_load(path.read_text(encoding="utf-8"))["theme"]
        assert theme["description"].strip(), path.name
        for variant in ("lighter", "darker"):
            assert all(theme[variant]["colors"][channel] for channel in ("bg", "font")), path.name
    theme = yaml.safe_load((PACK / "default").read_text(encoding="utf-8"))["theme"]
    for variant in ("lighter", "darker"):
        colors = theme[variant]["colors"]
        assert colors["bg"]
        assert colors["font"] == "default"
    assert theme["lighter"]["colors"]["bg"] != theme["darker"]["colors"]["bg"]


def luminance(color):
    channels = (value / 255 for value in bytes.fromhex(color.removeprefix("#")))
    linear = (
        value / 12.92 if value <= 0.04045
        else ((value + 0.055) / 1.055) ** 2.4
        for value in channels
    )
    return sum(
        component * weight
        for component, weight in zip(linear, (0.2126, 0.7152, 0.0722))
    )


def contrast(first_color, second_color):
    low, high = sorted((luminance(first_color), luminance(second_color)))
    return (high + 0.05) / (low + 0.05)


# @proves s-k3t6d9
# {#ut-h5q2g8}
def test_stock_cursor_colors_stand_out_from_their_paired_palette():
    for path in stock_themes():
        theme = yaml.safe_load(path.read_text(encoding="utf-8"))["theme"]
        for variant in ("lighter", "darker"):
            terminal_bg = theme[variant]["colors"]["bg"]
            terminal_bg = FALLBACK_BACKGROUNDS.get(terminal_bg, terminal_bg)
            cursor = theme[variant]["cursor"]["colors"]
            assert set(cursor) == {"bg", "font"}, (path.name, variant)
            assert contrast(terminal_bg, cursor["bg"]) >= 3, (path.name, variant)
            assert contrast(cursor["bg"], cursor["font"]) >= 4.5, (path.name, variant)


# @proves s-ak72db
# @proves s-h4d9cv
# {#ut-a7m5n2}
def test_stock_variants_have_legible_paired_ansi_palettes():
    for path in stock_themes():
        theme = yaml.safe_load(path.read_text(encoding="utf-8"))["theme"]
        for variant in ("lighter", "darker"):
            terminal_bg = theme[variant]["colors"]["bg"]
            terminal_bg = FALLBACK_BACKGROUNDS.get(terminal_bg, terminal_bg)
            palette = theme[variant]["palette"]
            assert set(palette) == ANSI_ROLES, (path.name, variant)
            assert len({pair["font"] for pair in palette.values()}) == len(ANSI_ROLES)
            for role, pair in palette.items():
                context = path.name, variant, role
                assert set(pair) == {"bg", "font"}, context
                assert contrast(terminal_bg, pair["font"]) >= 4.5, context
                assert contrast(pair["bg"], pair["font"]) >= 4.5, context
