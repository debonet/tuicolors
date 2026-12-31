from pathlib import Path

import yaml


PACK = Path(__file__).resolve().parents[2]


# @proves s-j4mt7k
# @proves s-tc0083
# {#ut-q5w9hr}
def test_stock_theme_pack_and_fallback():
    themes = sorted(PACK.glob("*.yml"))
    assert len(themes) == 21
    assert PACK / "default.yml" in themes
    for path in themes:
        theme = yaml.safe_load(path.read_text(encoding="utf-8"))["theme"]
        assert theme["description"].strip(), path.name
        for variant in ("lighter", "darker"):
            assert all(theme[variant]["colors"][channel] for channel in ("bg", "font")), path.name
    theme = yaml.safe_load((PACK / "default.yml").read_text(encoding="utf-8"))["theme"]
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


# @proves s-k3t6d9
# {#ut-h5q2g8}
def test_stock_cursor_colors_stand_out_from_their_paired_palette():
    fallback = {"black": "#000000", "0.64 * gray": "#525252"}
    for path in sorted(PACK.glob("*.yml")):
        theme = yaml.safe_load(path.read_text(encoding="utf-8"))["theme"]
        for variant in ("lighter", "darker"):
            terminal_bg = theme[variant]["colors"]["bg"]
            cursor = theme[variant]["cursor"]["colors"]
            assert set(cursor) == {"bg", "font"}, (path.name, variant)
            fill = luminance(cursor["bg"])
            terminal = luminance(fallback.get(terminal_bg, terminal_bg))
            low, high = sorted((terminal, fill))
            assert (high + 0.05) / (low + 0.05) >= 3, (path.name, variant)
            low, high = sorted((fill, luminance(cursor["font"])))
            assert (high + 0.05) / (low + 0.05) >= 4.5, (path.name, variant)
