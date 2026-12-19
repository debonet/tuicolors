"""Parse and resolve color expressions shared by the CLI and monitor."""

from dataclasses import dataclass
import math
import re

COLOR_PREFIX = {"bg": "bg-color-", "font": "font-color-"}
COLOR_ALIASES = {"bgcolor": "bg-color", "fontcolor": "font-color",
                 "color-bg": "bg-color", "color-font": "font-color",
                 "color": "bg-color", "colordef": "bg-color"}
REFERENCE = re.compile(r"\$([^\s$,\[\]*?]+)")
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


def color_key(key):
    for alias, canonical in COLOR_ALIASES.items():
        if key.startswith(alias + "-") or (key == alias and alias not in {"color", "colordef"}):
            return canonical + key[len(alias):]
    return key


def color_selector(key):
    key = color_key(key)
    for channel, prefix in COLOR_PREFIX.items():
        if key == prefix[:-1]:
            return channel, "*"
        if key.startswith(prefix):
            return channel, key[len(prefix):]
    return None


def canonical_references(value):
    if isinstance(value, str):
        return REFERENCE.sub(lambda match: "$" + color_key(match[1]), value)
    if isinstance(value, list):
        return [canonical_references(item) if isinstance(item, str) else item for item in value]
    return value


def split_modifiers(value):
    if not isinstance(value, str):
        raise ValueError("expected a color expression")
    text = " ".join(value.split())
    source = text
    factor = 1.0
    while source:
        prefix, _, remainder = source.partition(" ")
        prefix = prefix.lower()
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
    return source, text[:len(text) - len(source)], factor


def resolve(value, directory="", title=None):
    source, _, factor = split_modifiers(value)
    source = source.lower()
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


@dataclass(frozen=True)
class ColorReference:
    key: str
    modifiers: str


@dataclass
class ColorPattern:
    frames: list
    repeat: bool = False

    def expand(self, lookup=None):
        result = []
        default = 0.5 if self.repeat else None
        for color, duration in self.frames:
            if not isinstance(color, ColorReference):
                result.append((color, duration or default))
                continue
            if lookup is None:
                raise ValueError("color references require a state rule")
            for expression, inherited in lookup(color.key):
                if color.modifiers and expression is not None:
                    expression = color.modifiers + expression
                    resolve(expression)
                result.append((expression, duration or inherited or default))
        return result


def parse_expression(value):
    if "$" in value:
        source, modifiers, _ = split_modifiers(value)
        match = REFERENCE.fullmatch(source)
        if match is None:
            raise ValueError(f"invalid color reference {source!r}; use $name or $bg-color-<state>")
        return ColorReference(color_key(match[1]), modifiers)
    resolve(value)
    return value


def parse_pattern(value):
    if isinstance(value, str):
        # A comma inside an RGB tuple is followed by its closing parenthesis.
        parts = [part.strip() for part in re.split(r",(?![^()]*\))", value)]
        if len(parts) == 1:
            return ColorPattern([(parse_expression(value), None)])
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
        duration = None
        if index < len(parts):
            following = parts[index]
            override = DURATION.fullmatch(following) if isinstance(following, str) else None
            if type(following) in (int, float) or override:
                duration = float(override[1] if override else following)
                index += 1
        if duration is not None and (not math.isfinite(duration) or duration <= 0):
            raise ValueError("duration must be a positive finite number of milliseconds")
        result.append((parse_expression(color), duration / 1000 if duration is not None else None))
    if not result:
        raise ValueError("color sequences must contain at least one color")
    return ColorPattern(result, repeat=True)


def checked_frames(value):
    return parse_pattern(value).expand()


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
