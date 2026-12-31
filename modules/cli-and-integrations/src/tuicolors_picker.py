"""Pick an installed theme using a read-only terminal preview."""

from dataclasses import dataclass
from functools import cache
import os
import select
import sys
import termios
import tty

from tuicolors_colors import COLOR_CHANNELS, color_expressions, resolve
from tuicolors_config import AppConfig, AppRules, rule_color, scope_selector
from tuicolors_themes import ThemeResolver


ALTERNATE_SCREEN = "\033[?1049h"
RESTORE_SCREEN = "\033[0m\033[?1049l"
RESET_STYLE = "\033[0m"
VARIANTS = ("lighter", "darker")


@dataclass(frozen=True)
class Viewport:
    width: int
    start_row: int
    list_width: int
    list_rows: int
    preview_row: int
    preview_col: int
    preview_width: int
    preview_rows: int


def viewport(columns, rows):
    width = max(1, (columns or 80) - 1)
    rows = rows or 24
    start = 2 if rows >= 4 else 1
    body_rows = rows - start + 1
    if width >= 44:
        list_width = min(36, width // 3)
        return Viewport(
            width, start, list_width, body_rows, start, list_width + 3,
            width - list_width - 2, body_rows,
        )
    preview_rows = min(7, max(2, body_rows // 2), body_rows - 1)
    list_rows = body_rows - preview_rows
    return Viewport(
        width, start, width, list_rows, start + list_rows, 1, width,
        preview_rows,
    )


# @implements s-c4tb8w
# @tested-by #ut-7g4k6m
# #im-48ea311c
def theme_preview(name, directory):
    source = directory / ".tuicolors"
    settings = AppRules()
    for rule in ThemeResolver().expand({"include": name}, source):
        selector = scope_selector(rule.key)
        if selector is None:
            settings.add(rule)
        elif selector[0] == "status":
            settings.add_status(rule, selector[1], directory)
    config = AppConfig(
        "theme preview", source, settings.colors, settings.values,
        visual_variants=settings.visual_variants,
    )
    palette = {}
    for variant in VARIANTS:
        colors = {}
        for channel in COLOR_CHANNELS:
            key = f"theme.{variant}.colors.{channel}"
            if origin := settings.values.get(key):
                frames = config.expand_color(key, rule_color(origin), origin, ())
                expression = next(color_expressions(frames), None)
                if expression is not None:
                    colors[channel] = resolve(expression, directory.name)
        palette[variant] = colors
    return palette


def color_style(channel, value):
    if value is None:
        return ""
    red, green, blue = bytes.fromhex(value[1:])
    code = 48 if channel == "bg" else 38
    return f"\033[{code};2;{red};{green};{blue}m"


def at(row, column, text):
    return f"\033[{row};{column}H{text}"


def preview_panel(view, colors, variant, row, height):
    style = RESET_STYLE + "".join(
        color_style(channel, colors.get(channel)) for channel in COLOR_CHANNELS
    )
    rendered = []
    for index in range(height):
        if index == 0:
            label = variant.capitalize()
        elif index == 1:
            label = "Aa Bb 123" if colors else "Preview unavailable"
        else:
            label = ""
        sample = label[:view.preview_width].center(view.preview_width)
        rendered.append(at(row + index, view.preview_col, style + sample + RESET_STYLE))
    return "".join(rendered)


def draw_picker(output, names, selected, first, view, palette):
    rendered = [RESET_STYLE, "\033[2J"]
    if view.start_row == 2:
        title = "Select a theme   Up/Down move   Enter apply   Esc cancel"
        rendered.append(at(1, 1, title[:view.width]))
    for index, name in enumerate(names[first:first + view.list_rows], start=first):
        active = index == selected
        label = (("> " if active else "  ") + name)[:view.list_width]
        if active:
            label = "\033[7m" + label.ljust(view.list_width) + RESET_STYLE
        rendered.append(at(view.start_row + index - first, 1, label))
    if view.preview_rows:
        gap = int(view.preview_rows >= 5)
        lighter_rows = min(3, (view.preview_rows - gap + 1) // 2)
        darker_rows = min(3, view.preview_rows - gap - lighter_rows)
        rendered.append(preview_panel(
            view, palette.get("lighter", {}), "lighter", view.preview_row, lighter_rows
        ))
        rendered.append(preview_panel(
            view, palette.get("darker", {}), "darker",
            view.preview_row + lighter_rows + gap, darker_rows,
        ))
    cursor_col = min(view.width, view.list_width + 1)
    rendered.append(at(view.start_row + selected - first, cursor_col, ""))
    output.write("".join(rendered))
    output.flush()


def available_byte(fd, timeout):
    return os.read(fd, 1) if select.select([fd], [], [], timeout)[0] else None


def picker_key(fd):
    key = available_byte(fd, 0.1)
    if key in (b"", b"\x03"):
        return "cancel"
    if key in (b"\r", b"\n"):
        return "select"
    if key == b"\x1b":
        if available_byte(fd, 0.04) in (b"[", b"O"):
            return {b"A": "up", b"B": "down"}.get(available_byte(fd, 0.04))
        return "cancel"
    return None


# @implements s-p8kc5r
# @implements s-c4tb8w
# @implements s-b6xq7m
# @implements s-x8tw4k
# @implements s-m8b5yr
# @tested-by #ut-v8y7j4
# @tested-by #ut-j3f9k2
# @tested-by #ut-c7h4b5
# @tested-by #ut-k6f9q7
def pick_theme(names, directory):
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise ValueError("the theme picker requires an interactive terminal")
    if not names:
        raise ValueError("no themes are installed")
    input_fd, output_fd = sys.stdin.fileno(), sys.stdout.fileno()
    previous_mode = termios.tcgetattr(input_fd)

    @cache
    def preview(name):
        try:
            return theme_preview(name, directory)
        except (ValueError, OSError, OverflowError):
            return {}

    selected = first = 0
    previous = None
    try:
        tty.setcbreak(input_fd, termios.TCSANOW)
        sys.stdout.write(ALTERNATE_SCREEN)
        sys.stdout.flush()
        while True:
            size = os.get_terminal_size(output_fd)
            if previous != (size, selected):
                view = viewport(size.columns, size.lines)
                first = max(first, selected - view.list_rows + 1)
                first = min(first, selected, max(0, len(names) - view.list_rows))
                draw_picker(sys.stdout, names, selected, first, view, preview(names[selected]))
                previous = size, selected
            key = picker_key(input_fd)
            if key == "select":
                return names[selected]
            if key == "cancel":
                return None
            if key == "up":
                selected = max(0, selected - 1)
            elif key == "down":
                selected = min(len(names) - 1, selected + 1)
    finally:
        try:
            termios.tcsetattr(input_fd, termios.TCSANOW, previous_mode)
        finally:
            sys.stdout.write(RESTORE_SCREEN)
            sys.stdout.flush()
