"""Parse and resolve color expressions shared by the CLI and monitor."""

import math
import re

COLORS = {
    "black": "#000000", "white": "#ffffff", "gray": "#808080", "silver": "#c0c0c0",
    "red": "#ff0000", "maroon": "#800000", "orange": "#ffa500", "yellow": "#ffff00",
    "olive": "#808000", "lime": "#00ff00", "green": "#008000", "teal": "#008080",
    "cyan": "#00ffff", "aqua": "#00ffff", "blue": "#0000ff", "navy": "#000080",
    "purple": "#800080", "violet": "#ee82ee", "magenta": "#ff00ff", "fuchsia": "#ff00ff",
    "pink": "#ffc0cb", "brown": "#a52a2a", "gold": "#ffd700", "indigo": "#4b0082",
}
MODIFIER = {"dark": 0.8, "light": 1.2}
NUMBER = r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)"
FACTOR = re.compile(rf"({NUMBER})\s*\*\s*")
HEX = re.compile(r"#[0-9a-f]{6}", re.IGNORECASE)
RGB = re.compile(r"\(\s*([0-9]{1,3})\s*,\s*([0-9]{1,3})\s*,\s*([0-9]{1,3})\s*\)")
DURATION = re.compile(rf"({NUMBER})\s*(?:ms)?", re.IGNORECASE)
TITLE = re.compile(r"\btitle\b", re.IGNORECASE)
LEGACY_PALETTE = (
    "#332400", "#0b3264", "#082b35", "#112538", "#0c2c1e", "#2d102b",
    "#102914", "#251331", "#17143a", "#0d2b25", "#2b2916", "#241930",
    "#300d25", "#0c1b32", "#302006", "#21102f", "#24242a", "#301015",
    "#34120b", "#092a2a", "#11193a", "#211039", "#2e101e", "#1d2a20",
    "#30290a", "#101939",
)


def resolve(value, directory="", title=None):
    if not isinstance(value, str):
        raise ValueError("expected a color expression")
    source = " ".join(value.lower().split())
    factor = 1.0
    while source:
        prefix, _, remainder = source.partition(" ")
        number = FACTOR.match(source)
        if number:
            factor *= float(number[1])
            source = source[number.end():]
        elif prefix in MODIFIER:
            factor *= MODIFIER[prefix]
            source = remainder
        else:
            break
    if not math.isfinite(factor):
        raise ValueError("color multiplier must be finite")
    if HEX.fullmatch(source):
        channels = [int(source[i:i + 2], 16) for i in (1, 3, 5)]
    elif match := RGB.fullmatch(source):
        channels = [int(channel) for channel in match.groups()]
        if max(channels) > 255:
            raise ValueError("RGB channels must be between 0 and 255")
    else:
        name = "gray" if source == "grey" else source
        color = COLORS.get(name)
        if source in {"directory", "title"}:
            label = title if source == "title" and title else directory
            letter = re.search(r"[a-z]", label.lower())
            color = LEGACY_PALETTE[ord(letter[0]) - ord("a")] if letter else LEGACY_PALETTE[0]
        if color is None:
            raise ValueError(f"unsupported color: {value}")
        channels = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(min(255, channel * factor)):02x}" for channel in channels)


def frames(value):
    if isinstance(value, str):
        # A comma inside an RGB tuple is followed by its closing parenthesis.
        parts = [part.strip() for part in re.split(r",(?![^()]*\))", value)]
        if len(parts) == 1:
            return [(value, None)]
    elif isinstance(value, list):
        parts = value
    else:
        raise ValueError("expected a color or a sequence")
    result = []
    index = 0
    while index < len(parts):
        color = parts[index]
        index += 1
        if not isinstance(color, str) or not color.strip() or DURATION.fullmatch(color):
            raise ValueError("each sequence frame must begin with a color")
        duration = 500.0
        if index < len(parts):
            following = parts[index]
            override = DURATION.fullmatch(following) if isinstance(following, str) else None
            if type(following) in (int, float) or override:
                duration = float(override[1] if override else following)
                index += 1
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError("duration must be a positive finite number of milliseconds")
        result.append((color, duration / 1000))
    if not result:
        raise ValueError("color sequences must contain at least one color")
    return result


def checked_frames(value):
    result = frames(value)
    for expression, _ in result:
        resolve(expression)
    return result


def legacy_color(value):
    """Translate v2 shade expressions and trailing multipliers to v3 syntax."""
    if isinstance(value, list):
        return [legacy_color(part) for part in value]
    if not isinstance(value, str):
        return value
    value = value.lower()
    if match := re.fullmatch(rf"(.+?)\s*\*\s*({NUMBER})", value):
        return f"{match[2]} * {legacy_color(match[1])}"
    if value.startswith("very "):
        word, _, rest = value[5:].partition(" ")
        return legacy_color(f"{word} {word} {rest}")
    return re.sub(r"\bbright\b", "light", value)
