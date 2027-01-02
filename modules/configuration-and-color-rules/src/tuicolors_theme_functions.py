"""Discover executable theme functions and generate directory palettes."""

from colorsys import hls_to_rgb
from hashlib import blake2s
import os
from pathlib import Path
import re
import subprocess
from unicodedata import normalize

import yaml

from tuicolors_colors import relative_luminance
from tuicolors_files import parse_yaml


FUNCTION_TIMEOUT = 2
HOMEBREW_PREFIXES = (Path("/opt/homebrew"), Path("/usr/local"))


def absolute_env_path(name):
    value = Path(os.environ.get(name, ""))
    return value if value.is_absolute() else None


def function_locations(name):
    # @implements s-q7b3zk
    # @implements s-n7v3jd
    # @implements s-w6k2yb
    # @tested-by #ut-g5w2kv
    # #im-e498ca21
    user = absolute_env_path("XDG_CONFIG_HOME") or Path.home() / ".config"
    yield user / "tuicolors" / "functions" / name
    prefix = (absolute_env_path("TUICOLORS_HOMEBREW_PREFIX")
              or absolute_env_path("HOMEBREW_PREFIX"))
    prefixes = (prefix, *HOMEBREW_PREFIXES) if prefix else HOMEBREW_PREFIXES
    for prefix in dict.fromkeys(prefixes):
        yield prefix / "share" / "tuicolors" / "functions" / name


def run_function(path, directory, app, state):
    # @implements s-r9j5hq
    # @implements s-f8v6mw
    # @implements s-b5w7pz
    # @tested-by #ut-w2f6mn
    # #im-a6f4ca2e
    try:
        result = subprocess.run(
            [str(path), str(directory), app, state], stdin=subprocess.DEVNULL,
            capture_output=True, timeout=FUNCTION_TIMEOUT, check=True,
        )
    except subprocess.TimeoutExpired as exc:
        raise ValueError(f"timed out after {FUNCTION_TIMEOUT} seconds") from exc
    except subprocess.CalledProcessError as exc:
        raise ValueError(f"exit status {exc.returncode}") from exc
    try:
        return parse_yaml(result.stdout.decode("utf-8"))
    except (UnicodeError, yaml.YAMLError, RecursionError) as exc:
        raise ValueError(f"invalid YAML output: {exc}") from exc


COLOR_WORDS = {
    6: "red ruby scarlet brick cherry",
    24: "orange amber copper pumpkin sunset",
    53: "yellow gold golden sun sunflower honey",
    126: "green emerald forest garden moss leaf fern",
    171: "cyan aqua teal turquoise lagoon",
    214: "blue azure ocean marine sea sky denim",
    273: "purple violet lavender plum lilac orchid grape",
    330: "pink rose coral raspberry magenta",
}
WORD_HUES = {word: hue for hue, words in COLOR_WORDS.items()
             for word in words.split()}
CAMEL_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
HUE_WORD = re.compile(r"[^\W_]+", re.UNICODE)
ANSI_HUES = {
    "black": None, "red": 5, "green": 126, "yellow": 53, "blue": 221,
    "purple": 283, "cyan": 175, "white": None,
}


def directory_hue(name):
    # @implements s-q9f4mz
    # @implements s-h6v3jx
    # @implements s-c4b9yp
    # @implements s-n2p7kw
    # @tested-by #ut-z6r3pf
    # #im-d945ba3c
    text = CAMEL_BOUNDARY.sub(" ", normalize("NFKC", name)).casefold()
    words = HUE_WORD.findall(text)
    for word in words:
        if word in WORD_HUES:
            return WORD_HUES[word]
    seed = " ".join(words).encode("utf-8")
    return int.from_bytes(blake2s(seed, digest_size=4).digest(), "big") % 360


def rgb(hue, lightness, saturation):
    return tuple(round(255 * channel) for channel in
                 hls_to_rgb((hue % 360) / 360, lightness, saturation))


def hex_color(channels):
    return "#" + bytes(channels).hex()


def coordinated_hue(hue, primary):
    distance = (primary - hue + 180) % 360 - 180
    return hue + max(-13, min(13, distance / 5))


def visible_foreground(hue, lightness, saturation, *backgrounds):
    # @implements s-j7w4nz
    # @implements s-k2q9my
    # @tested-by #ut-r9p7hj
    # #im-a3e9bc4f
    min_luminance = 4.5 * (max(map(relative_luminance, backgrounds)) + 0.05) - 0.05
    foreground = rgb(hue, lightness, saturation)
    while relative_luminance(foreground) < min_luminance and lightness < 1:
        lightness = min(1, lightness + 0.02)
        foreground = rgb(hue, lightness, saturation)
    return hex_color(foreground)


def directory_variant(hue, lightness):
    # @implements s-e2h8kp
    # @tested-by #ut-m2j6rf
    # #im-d8f2ce7a
    background = rgb(hue, lightness, 0.38)
    palette = {}
    for name, role_hue in ANSI_HUES.items():
        if role_hue is not None:
            role_hue = coordinated_hue(role_hue, hue)
            saturation = 0.62
            level = 0.65
            role_bg = rgb(role_hue, lightness + 0.035, 0.42)
        else:
            role_hue, saturation = hue, 0.12
            level = 0.57 if name == "black" else 0.96
            role_bg = rgb(hue, lightness + (0.08 if name == "white" else -0.045), 0.18)
        palette[name] = {
            "bg": hex_color(role_bg),
            "font": visible_foreground(role_hue, level, saturation, background, role_bg),
        }
    return {
        "colors": {"bg": hex_color(background),
                   "font": visible_foreground(hue, 0.91, 0.30, background)},
        "palette": palette,
    }


def directory_theme(directory, app, state):
    # @implements s-u5q7px
    # @implements s-a7m2zr
    # @tested-by #ut-x8f9bp
    # #im-a4c7be2f
    name = directory.name or directory.anchor
    hue = directory_hue(name)
    return {"theme": {
        "description": f"Coordinated terminal colors for {name}.",
        "lighter": directory_variant(hue, 0.20),
        "darker": directory_variant(hue, 0.11),
    }}


BUNDLED_FUNCTIONS = {"directory": directory_theme}
