"""Parse terminal color expressions and timed sequences."""

import colorsys
import hashlib
import math
import re
import secrets

PALETTE = (
    "#332400", "#0b3264", "#082b35", "#112538", "#0c2c1e", "#2d102b",
    "#102914", "#251331", "#17143a", "#0d2b25", "#2b2916", "#241930",
    "#300d25", "#0c1b32", "#302006", "#21102f", "#24242a", "#301015",
    "#34120b", "#092a2a", "#11193a", "#211039", "#2e101e", "#1d2a20",
    "#30290a", "#101939",
)
LETTERS = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", PALETTE))
COLOR_NAMES = (
    "amber", "blue", "cyan", "denim", "emerald", "fuchsia", "green", "heliotrope",
    "indigo", "jade", "khaki", "lavender", "magenta", "navy", "ochre", "purple",
    "quartz", "red", "scarlet", "teal", "ultramarine", "violet", "wine", "xanadu",
    "yellow", "zaffre",
)
NAMED = dict(zip(COLOR_NAMES, PALETTE))
NAMED.update({f"dark {name}": color for name, color in zip(COLOR_NAMES, PALETTE)})
NAMED.update({"black": "#000000", "white": "#ffffff", "dark gray": "#404040"})
HEX = re.compile(r"#[0-9a-f]{6}", re.IGNORECASE)
SCALED = re.compile(r"(.+?)\s*\*\s*([0-9]+(?:\.[0-9]+)?)")
DYNAMIC = re.compile(r"(?:(?:very )?(?:dark|bright) )?(directory|title)")
DURATION = r"[0-9]+(?:\.[0-9]+)?"


def rgb(value):
    value = value.strip().lower()
    if HEX.fullmatch(value):
        return value
    match = re.fullmatch(r"\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)", value)
    if match:
        channels = [int(part) for part in match.groups()]
        if max(channels) > 255:
            raise ValueError("RGB channels must be between 0 and 255")
        return "#" + "".join(f"{part:02x}" for part in channels)
    normalized = re.sub(r"[\s_-]+", " ", value)
    if normalized in NAMED:
        return NAMED[normalized]
    raise ValueError(f"unsupported color: {value}")


def letter_color(text):
    match = re.search(r"[A-Za-z]", text)
    if match:
        return LETTERS[match.group().upper()]
    return PALETTE[hashlib.sha256(text.encode("utf-8")).digest()[0] % len(PALETTE)]


def shade(color, factor):
    channels = [int(color[index:index + 2], 16) / 255 for index in (1, 3, 5)]
    hue, light, saturation = colorsys.rgb_to_hls(*channels)
    light = min(0.82, max(0.01, light * factor))
    return "#" + "".join(f"{round(part * 255):02x}" for part in colorsys.hls_to_rgb(hue, light, saturation))


def resolve(value, base, title=None):
    if not isinstance(value, str):
        raise ValueError("expected a color expression")
    value = re.sub(r"\s+", " ", value.strip().lower())
    scaled = SCALED.fullmatch(value)
    if scaled:
        return scale(resolve(scaled.group(1), base, title), float(scaled.group(2)))
    if value.startswith("very dark "):
        return shade(resolve(value[5:], base, title), 0.55)
    if value.startswith("very bright "):
        return shade(resolve(value[5:], base, title), 1.8)
    source = DYNAMIC.fullmatch(value)
    if source:
        color = letter_color(title) if source.group(1) == "title" and title else base
        if value.startswith("dark "):
            return shade(color, 0.55)
        if value.startswith("bright "):
            return shade(color, 1.8)
        return color
    return rgb(value)


def scale(color, factor):
    if not math.isfinite(factor) or factor < 0:
        raise ValueError("scale must be non-negative")
    return "#" + "".join(f"{round(min(255, int(color[i:i + 2], 16) * factor)):02x}" for i in (1, 3, 5))


def color_frame(value):
    if not isinstance(value, str):
        raise ValueError("each sequence frame must begin with a color expression")
    inline = re.fullmatch(rf"(.+?)\s*\|\s*({DURATION})\s*(?:ms)?", value, re.IGNORECASE)
    if inline:
        return inline.group(1), float(inline.group(2))
    return value, None


def sequence_frames(value):
    if isinstance(value, str):
        color, duration = color_frame(value)
        yield color, duration_seconds(duration) if duration is not None else None
        return
    if not isinstance(value, list) or not value:
        raise ValueError("expected a color expression or a non-empty color sequence")
    index = 0
    while index < len(value):
        color, duration = color_frame(value[index])
        index += 1
        if duration is None and index < len(value) and type(value[index]) in (int, float):
            duration = value[index]
            index += 1
        yield color, duration_seconds(duration) if duration is not None else 0.5


def duration_seconds(milliseconds):
    seconds = float(milliseconds) / 1000
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("duration must be a positive, finite number of milliseconds")
    return seconds


def parse_sequence(arguments):
    text = " ".join(arguments).strip()
    listed = text.startswith("[") and text.endswith("]")
    if listed:
        text = text[1:-1].strip()
    values = []
    # Inside an RGB tuple a closing parenthesis follows the comma before any opening one.
    for part in re.split(r",(?![^()]*\))", text):
        part = part.strip()
        if not part:
            raise ValueError("provide a color for each frame")
        duration = re.fullmatch(rf"({DURATION})\s*(?:ms)?", part, re.IGNORECASE)
        if duration:
            values.append(float(duration.group(1)))
        else:
            expression, milliseconds = color_frame(part)
            values.append(normalize_color(expression))
            if milliseconds is not None:
                values.append(milliseconds)
    if len(values) == 1 and not listed and isinstance(values[0], str):
        return values[0]
    return values


def normalize_color(value):
    value = re.sub(r"\s+", " ", value.strip().lower())
    if value == "random":
        hue = secrets.randbelow(3600) / 3600
        channels = colorsys.hsv_to_rgb(hue, 0.75, 0.45)
        return "#" + "".join(f"{round(part * 255):02x}" for part in channels)
    color = resolve(value, PALETTE[0])
    return value if re.search(r"\b(?:directory|title)\b", value) else color


def derived_colors(value):
    completed = value
    dynamic = re.search(r"\b(?:directory|title)\b", value)
    if dynamic:
        source = DYNAMIC.fullmatch(value)
        if source and "dark " not in value:
            completed = f"dark {source.group(1)}"
        working = f"{completed} * 0.5"
    else:
        working = scale(completed, 0.5)
    return {"color-working": working, "color-completed": completed, "color-blocked": [working, completed]}
