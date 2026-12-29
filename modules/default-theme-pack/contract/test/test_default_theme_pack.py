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
