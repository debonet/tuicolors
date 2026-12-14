"""Color parsing shared by the CLI, state-file reader, and terminal adapters."""

from __future__ import annotations

import re
import colorsys
import hashlib
import math
import secrets
from pathlib import Path


NAMED_COLORS = {
    "amber": "#332400",
    "black": "#000000",
    "blue": "#0b3264",
    "cyan": "#082b35",
    "denim": "#112538",
    "emerald": "#0c2c1e",
    "fuchsia": "#2d102b",
    "green": "#102914",
    "heliotrope": "#251331",
    "indigo": "#17143a",
    "jade": "#0d2b25",
    "khaki": "#2b2916",
    "lavender": "#241930",
    "magenta": "#300d25",
    "navy": "#0c1b32",
    "ochre": "#302006",
    "purple": "#21102f",
    "quartz": "#24242a",
    "red": "#301015",
    "scarlet": "#34120b",
    "teal": "#092a2a",
    "ultramarine": "#11193a",
    "violet": "#211039",
    "wine": "#2e101e",
    "white": "#ffffff",
    "xanadu": "#1d2a20",
    "yellow": "#30290a",
    "zaffre": "#101939",
}
NAMED_COLORS.update(
    {
        "dark amber": NAMED_COLORS["amber"],
        "dark blue": NAMED_COLORS["blue"],
        "dark cyan": NAMED_COLORS["cyan"],
        "dark green": NAMED_COLORS["green"],
        "dark gray": "#404040",
        "dark indigo": NAMED_COLORS["indigo"],
        "dark purple": NAMED_COLORS["purple"],
        "dark red": NAMED_COLORS["red"],
        "dark teal": NAMED_COLORS["teal"],
        "dark violet": NAMED_COLORS["violet"],
        "dark yellow": NAMED_COLORS["yellow"],
    }
)

_HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
_RGB_TUPLE = re.compile(r"^\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)$")
_COLOR_FRAME = re.compile(r"^(.*?)\s*\|\s*(\d+(?:\.\d+)?)\s*(?:ms)?$", re.IGNORECASE)
DIRECTORY_PALETTE = (
    "#332400", "#0b3264", "#082b35", "#112538", "#0c2c1e", "#2d102b",
    "#102914", "#251331", "#17143a", "#0d2b25", "#2b2916", "#241930",
    "#300d25", "#0c1b32", "#302006", "#21102f", "#24242a", "#301015",
    "#34120b", "#092a2a", "#11193a", "#211039", "#2e101e", "#1d2a20",
    "#30290a", "#101939",
)
LETTER_COLORS = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", DIRECTORY_PALETTE))
DEFAULT_FRAME_SECONDS = 0.5


def _duration_seconds(milliseconds: str | int | float, state: str) -> float:
    try:
        seconds = float(milliseconds) / 1000
    except (OverflowError, TypeError, ValueError) as exc:
        raise ValueError(f"color-{state} duration must be a finite number of milliseconds") from exc
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError(f"color-{state} duration must be a positive finite number of milliseconds")
    return seconds


def parse_color(value: str, allow_random: bool = False) -> str:
    """Return an RGB color as lowercase ``#rrggbb``."""
    value = value.strip()
    if _HEX_COLOR.fullmatch(value):
        return value.lower()

    match = _RGB_TUPLE.fullmatch(value)
    if match:
        channels = tuple(int(channel) for channel in match.groups())
        if any(channel > 255 for channel in channels):
            raise ValueError("RGB tuple channels must be between 0 and 255")
        return "#" + "".join(f"{channel:02x}" for channel in channels)

    if value.lower() == "random":
        if not allow_random:
            raise ValueError("random is supported by 'tuicolors set' only")
        hue = secrets.randbelow(3600) / 3600
        saturation = 0.58 + secrets.randbelow(33) / 100
        brightness = 0.27 + secrets.randbelow(20) / 100
        rgb = colorsys.hsv_to_rgb(hue, saturation, brightness)
        return "#" + "".join(f"{round(channel * 255):02x}" for channel in rgb)

    name = re.sub(r"[\s_-]+", " ", value.lower()).strip()
    if name in NAMED_COLORS:
        return NAMED_COLORS[name]

    choices = ", ".join(sorted(NAMED_COLORS))
    raise ValueError(
        f"use a supported color name ({choices}), #rrggbb, or an RGB tuple (r,g,b)"
    )


def directory_color(directory: str | Path) -> str:
    """Choose the established dark shade using the directory name's first letter."""
    name = Path(directory).name
    match = re.search(r"[A-Za-z]", name)
    if match:
        letter = match.group(0).upper()
    else:
        digest = hashlib.sha256(name.encode("utf-8")).digest()
        letter = chr(ord("A") + digest[0] % 26)
    return LETTER_COLORS[letter]


def title_color(title: str) -> str:
    """Choose the established letter color from the actual terminal title."""
    match = re.search(r"[A-Za-z]", title)
    if match:
        return LETTER_COLORS[match.group(0).upper()]
    digest = hashlib.sha256(title.encode("utf-8")).digest()
    return LETTER_COLORS[chr(ord("A") + digest[0] % 26)]


def adjust_brightness(color: str, factor: float) -> str:
    red, green, blue = (int(color[index : index + 2], 16) / 255 for index in (1, 3, 5))
    hue, lightness, saturation = colorsys.rgb_to_hls(red, green, blue)
    lightness = min(0.82, max(0.01, lightness * factor))
    channels = colorsys.hls_to_rgb(hue, lightness, saturation)
    return "#" + "".join(f"{round(channel * 255):02x}" for channel in channels)


def resolve_color(value: str, base_color: str, title: str | None = None) -> str:
    expression = re.sub(r"\s+", " ", value.strip().lower())
    if expression == "directory":
        return base_color
    if expression == "dark directory":
        return adjust_brightness(base_color, 0.55)
    if expression == "bright directory":
        return adjust_brightness(base_color, 1.8)
    title_base = title_color(title) if title else base_color
    if expression == "title":
        return title_base
    if expression == "dark title":
        return adjust_brightness(title_base, 0.55)
    if expression == "bright title":
        return adjust_brightness(title_base, 1.8)
    very = re.fullmatch(r"very (dark|bright) (.+)", expression)
    if very:
        shade, source = very.groups()
        color = resolve_color(f"{shade} {source}", base_color, title)
        return adjust_brightness(color, 0.55 if shade == "dark" else 1.8)
    return parse_color(value)


def state_frame(
    document: dict,
    state: str,
    directory: str,
    phase: int = 0,
    title: str | None = None,
) -> tuple[str, float | None]:
    if title is None:
        stored_title = document.get("terminal-title")
        title = stored_title if isinstance(stored_title, str) else None
    configured_base = document.get("color", "directory")
    if configured_base is None:
        configured_base = "directory"
    if not isinstance(configured_base, str):
        raise ValueError("color must be a color expression")
    base = resolve_color(configured_base, directory_color(directory))
    configured = document.get(f"color-{state}")
    if configured is None:
        configured = {
            "working": "very dark directory",
            "blocked": ["dark directory", "very dark directory"],
            "completed": "dark directory",
        }[state]
    if isinstance(configured, str):
        match = _COLOR_FRAME.fullmatch(configured)
        if match:
            duration = _duration_seconds(match.group(2), state)
            return resolve_color(match.group(1), base, title), duration
        return resolve_color(configured, base, title), None
    if not isinstance(configured, list) or not configured:
        raise ValueError(f"color-{state} must be a color expression or a non-empty sequence")

    frames = []
    index = 0
    while index < len(configured):
        item = configured[index]
        duration = DEFAULT_FRAME_SECONDS
        if not isinstance(item, str):
            raise ValueError(f"color-{state} sequence items must begin with a color expression")
        color_expression = item
        match = _COLOR_FRAME.fullmatch(item)
        if match:
            color_expression = match.group(1)
            duration = _duration_seconds(match.group(2), state)
        elif index + 1 < len(configured) and isinstance(configured[index + 1], (int, float)) and not isinstance(configured[index + 1], bool):
            duration = _duration_seconds(configured[index + 1], state)
            index += 1
        frames.append((resolve_color(color_expression, base, title), duration))
        index += 1
    return frames[phase % len(frames)]


def state_color(document: dict, state: str, directory: str, phase: int = 0, title: str | None = None) -> str:
    return state_frame(document, state, directory, phase, title)[0]
