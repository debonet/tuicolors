"""Parse and resolve color expressions shared by the CLI and monitor."""

from colorsys import hsv_to_rgb, rgb_to_hsv
from dataclasses import dataclass
from functools import cache
import math
from pathlib import Path
import re

import yaml

COLOR_CHANNELS = ("bg", "font")
LEGACY_COLOR_KEYS = {
    "bg-color": "bg", "font-color": "font", "bgcolor": "bg", "fontcolor": "font",
    "color-bg": "bg", "color-font": "font", "color": "bg", "colordef": "bg",
}
STATE_REF = r"state\(([^\s(),$\[\]*?]+|\*)\)"
STATE_REFERENCE = re.compile(rf"\${STATE_REF}")
STATE_COLOR_REFERENCE = re.compile(rf"{STATE_REF}\.colors\.(bg|font)")
LEGACY_STATE_REFERENCE = re.compile(r"\$status(?=\(([^\s(),$\[\]*?]+|\*)\))")
REFERENCE = re.compile(rf"\$({STATE_COLOR_REFERENCE.pattern}|[^\s$,\[\]*?]+)")
MODIFIER = {"dark": 0.8, "light": 1.2}
HSV_OPPOSITE = {"opposite_hue": 0, "opposite_saturation": 1, "opposite_brightness": 2}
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


def color_name(value):
    return "".join(char for char in value.casefold() if char.isalnum())


@cache
def named_colors():
    # @implements s-tc0039
    # @tested-by #ut-f9qx3a
    # #im-f295a953
    path = Path(__file__).with_name("tuicolors_named_colors")
    with path.open(encoding="utf-8") as stream:
        catalog = yaml.load(stream, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
    return {color_name(name): color for name, color in catalog.items()}


def named_color(value):
    # @implements s-tc0040
    # @tested-by #ut-f4ws7t
    # #im-f855c056
    if not value.startswith("$"):
        return named_colors().get(color_name(value))


def legacy_color_selector(key):
    for prefix, channel in LEGACY_COLOR_KEYS.items():
        if key.startswith(prefix + "-"):
            return channel, key[len(prefix) + 1:]
        if key == prefix and prefix not in {"color", "colordef"}:
            return channel, None
    return None


def state_color_key(state, channel):
    return f"state({state}).colors.{channel}"


def state_rule_key(key):
    if isinstance(key, str) and key.startswith("status("):
        return "state(" + key.removeprefix("status(")
    return key


def state_rule_reference(value):
    return LEGACY_STATE_REFERENCE.sub("$state", value)


def canonical_reference(key):
    key = state_rule_key(key)
    if selector := legacy_color_selector(key):
        channel, state = selector
        return state_color_key(state if state is not None else "*", channel)
    return key


def canonical_references(value, ancestors=()):
    if isinstance(value, str):
        return REFERENCE.sub(lambda match: "$" + canonical_reference(match[1]),
                             state_rule_reference(value))
    if isinstance(value, list) and id(value) not in ancestors:
        nested_ancestors = (*ancestors, id(value))
        return [canonical_references(item, nested_ancestors) for item in value]
    return value


def canonical_colors(value):
    if not isinstance(value, dict):
        return value
    return {channel: canonical_references(color) for channel, color in value.items()}


def structured_color_rule(key, value):
    # @implements s-tc0192
    # @implements s-5c0060
    # @tested-by #ut-b8j6sn
    # #im-14a0ad94
    if selector := legacy_color_selector(key):
        channel, state = selector
        colors = {channel: canonical_references(value)}
        return ("colors", colors) if state is None else (f"state({state})", {"colors": colors})
    if key == "colors":
        value = canonical_colors(value)
    elif key == "colorset" and isinstance(value, dict):
        value = {name: canonical_colors(variant) for name, variant in value.items()}
    elif key == "theme" and isinstance(value, dict):
        value = {
            name: {**variant, "colors": canonical_colors(variant["colors"])}
            if isinstance(variant, dict) and "colors" in variant else variant
            for name, variant in value.items()
        }
    return key, value


def split_modifiers(value):
    if not isinstance(value, str):
        raise ValueError("expected a color expression")
    text = " ".join(value.split())
    source = text
    operations = []
    factor = 1.0
    while source:
        prefix, _, remainder = source.partition(" ")
        if not remainder.startswith("$") and named_color(source) is not None:
            break
        prefix = prefix.lower()
        number = FACTOR.match(source)
        if number:
            factor *= float(number[1])
            source = source[number.end():]
        elif prefix in MODIFIER:
            factor *= MODIFIER[prefix]
            source = remainder
        elif prefix == "contrast" or prefix in HSV_OPPOSITE:
            operations.extend((factor, prefix))
            factor = 1.0
            source = remainder
        else:
            break
    operations.append(factor)
    if any(isinstance(operation, float) and not math.isfinite(operation) for operation in operations):
        raise ValueError("color multiplier must be finite")
    return source, text[:len(text) - len(source)], operations


def add_color_modifiers(modifiers, color):
    modifiers = modifiers.rstrip()
    expression = f"{modifiers} {color}"
    if split_modifiers(expression)[0] != split_modifiers(color)[0]:
        if modifiers in MODIFIER:
            return f"{MODIFIER[modifiers]} * {color}"
        # End the modifier prefix before a catalog name can consume it.
        return f"{modifiers} 1 * {color}"
    return expression


def relative_luminance(channels):
    linear = []
    for channel in channels:
        srgb = round(channel) / 255
        linear.append(srgb / 12.92 if srgb <= 0.04045 else ((srgb + 0.055) / 1.055) ** 2.4)
    red, green, blue = linear
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


MID_GRAY_LUMINANCE = relative_luminance((128, 128, 128))


def contrast_color(channels):
    return (255, 255, 255) if relative_luminance(channels) < MID_GRAY_LUMINANCE else (0, 0, 0)


def resolve(value, directory="", title=None):
    # @implements s-tc0038
    # @implements s-tc0043
    # @implements s-tc0044
    # @implements s-tc0045
    # @implements s-tc0046
    # @implements s-tc0047
    # @implements s-tc0048
    # @implements s-tc0049
    # @implements s-tc0050
    # @tested-by #ut-u3th2p
    # @tested-by #ut-x2mq8n
    # @tested-by #ut-z3hg2c
    # @tested-by #ut-ugg4sn
    # #im-70e3f2b2
    source, _, operations = split_modifiers(value)
    source = source.lower()
    if source == "default":
        return None
    if HEX.fullmatch(source):
        channels = [int(source[i:i + 2], 16) for i in (1, 3, 5)]
    elif match := RGB.fullmatch(source):
        channels = [int(channel) for channel in match.groups()]
        if max(channels) > 255:
            raise ValueError("RGB channels must be between 0 and 255")
    else:
        color = named_color(source)
        if source in {"directory", "title"}:
            label = title if source == "title" and title else directory
            letter = re.search(r"[a-z]", label.lower())
            color = LEGACY_PALETTE[ord(letter[0]) - ord("a")] if letter else LEGACY_PALETTE[0]
        if color is None:
            raise ValueError(f"unsupported color: {value}")
        channels = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    for operation in reversed(operations):
        if isinstance(operation, float):
            channels = [min(255, channel * operation) for channel in channels]
            continue
        if operation == "contrast":
            channels = contrast_color(channels)
            continue
        hsv = list(rgb_to_hsv(*(channel / 255 for channel in channels)))
        component = HSV_OPPOSITE[operation]
        hsv[component] = (hsv[component] + 0.5) % 1 if component == 0 else 1 - hsv[component]
        channels = [channel * 255 for channel in hsv_to_rgb(*hsv)]
    return "#" + "".join(f"{round(channel):02x}" for channel in channels)


@dataclass(frozen=True)
class ColorReference:
    key: str
    modifiers: str


@dataclass(frozen=True)
class ColorWindow:
    frames: tuple


def color_expressions(frames):
    for expression, _ in frames:
        if isinstance(expression, ColorWindow):
            yield from color_expressions(expression.frames)
        else:
            yield expression


def window_frames(frames, duration, default):
    if duration is None:
        return [(expression, inherited if inherited is not None else default)
                for expression, inherited in frames]
    frames = tuple(frames)
    if not frames:
        return []
    if len(frames) == 1 and frames[0][1] is None:
        return [(frames[0][0], duration)]
    return [(ColorWindow(frames), duration)]


def modified_frames(frames, modifiers):
    for expression, duration in frames:
        if isinstance(expression, ColorWindow):
            expression = ColorWindow(tuple(modified_frames(
                expression.frames, modifiers,
            )))
        elif expression is not None:
            expression = add_color_modifiers(modifiers, expression)
            resolve(expression)
        yield expression, duration


@dataclass
class ColorPattern:
    frames: list
    repeat: bool = False

    def expand(self, lookup=None):
        # @implements s-tc0052
        # @implements s-tc0056
        # @implements s-5c0026
        # @implements s-tc0060
        # @implements s-5c0027
        # @implements s-m3c7y8
        # @implements s-j9f4m6
        # @implements s-n9e2k6
        # @implements s-k4a9r2
        # @implements s-c7h2f4
        # @tested-by #ut-c6kp5t
        # @tested-by #ut-p4m7x2
        # #im-44c54a65
        result = []
        default = 0.5 if self.repeat else None
        for color, duration in self.frames:
            if isinstance(color, ColorPattern):
                frames = color.expand(lookup)
            elif isinstance(color, ColorReference):
                if lookup is None:
                    raise ValueError("color references require a state rule")
                frames = lookup(color.key)
                if color.modifiers:
                    frames = list(modified_frames(frames, color.modifiers))
            else:
                frames = [(color, None)]
            result.extend(window_frames(frames, duration, default))
        return result


def parse_expression(value):
    if "$" in value:
        value = state_rule_reference(value)
        source, modifiers, _ = split_modifiers(value)
        if named_color(source) is None:
            match = REFERENCE.fullmatch(source)
            if match is None:
                raise ValueError(f"invalid color reference {source!r}; use $name or $state(state).colors.bg")
            return ColorReference(canonical_reference(match[1]), modifiers)
    return value if resolve(value) is not None else None


def is_stop(value):
    return isinstance(value, str) and value.strip().casefold() == "stop"


def timing_suffix(value):
    if is_stop(value):
        return math.inf
    number = DURATION.fullmatch(value) if isinstance(value, str) else None
    if type(value) not in (int, float) and number is None:
        return None
    duration = float(number[1] if number else value) / 1000
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("duration must be a positive finite number of milliseconds")
    return duration


def parse_pattern(value, ancestors=()):
    # @implements s-tc0041
    # @implements s-tc0042
    # @implements s-g3d9u6
    # @implements s-q9v4e2
    # @implements s-v5q2n4
    # @implements s-n8z3m7
    # @tested-by #ut-k9fp7q
    # @tested-by #ut-v6m2qr
    # #im-c1f8fa5a
    if isinstance(value, str):
        # A comma inside an RGB tuple is followed by its closing parenthesis.
        parts = [part.strip() for part in re.split(r",(?![^()]*\))", value)]
        if len(parts) == 1 or named_color(split_modifiers(value)[0]) is not None:
            return ColorPattern([(parse_expression(value), None)])
    elif isinstance(value, list):
        if id(value) in ancestors:
            raise ValueError("circular color pattern")
        ancestors = (*ancestors, id(value))
        parts = value
    else:
        raise ValueError("expected a color or a sequence")
    result = []
    index = 0
    while index < len(parts):
        color = parts[index]
        index += 1
        if isinstance(color, list):
            expression = parse_pattern(color, ancestors)
        elif isinstance(color, str) and color.strip() and timing_suffix(color) is None:
            expression = parse_expression(color)
        else:
            raise ValueError("each sequence item must begin with a color or pattern")
        duration = timing_suffix(parts[index]) if index < len(parts) else None
        if duration is not None:
            index += 1
        result.append((expression, duration))
    if not result:
        raise ValueError("color sequences must contain at least one color")
    return ColorPattern(result, repeat=True)


def checked_frames(value):
    return parse_pattern(value).expand()


def legacy_color(value, ancestors=()):
    """Translate v2 shade expressions and trailing multipliers to v3 syntax."""
    if isinstance(value, list):
        if id(value) in ancestors:
            raise ValueError("circular color pattern")
        nested_ancestors = (*ancestors, id(value))
        return [legacy_color(part, nested_ancestors) for part in value]
    if not isinstance(value, str):
        return value
    value = value.lower()
    if match := re.fullmatch(rf"(.+?)\s*\*\s*({NUMBER})", value):
        return f"{match[2]} * {legacy_color(match[1])}"
    if value.startswith("very "):
        word, _, rest = value[5:].partition(" ")
        return legacy_color(f"{word} {word} {rest}")
    return re.sub(r"\bbright\b", "light", value)
