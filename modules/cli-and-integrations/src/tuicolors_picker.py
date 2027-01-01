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
from tuicolors_themes import ThemeResolver, theme_include
from tuicolors_visuals import ANSI_COLOR_FIELDS, ANSI_PALETTE_NAMES


ALTERNATE_SCREEN = "\033[?1049h"
RESTORE_SCREEN = "\033[0m\033[?1049l"
RESET_STYLE = "\033[0m"
VARIANTS = ("lighter", "darker")
SWATCH_WIDTH = 30
SWATCH_HEIGHT = 5
SWATCH_MARGIN = 2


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
    width = max(0, (columns or 80) - 1)
    rows = rows or 24
    start = 2 if rows >= 4 else 1
    min_preview_width = SWATCH_WIDTH + 2 * SWATCH_MARGIN
    list_width = min(30, width // 3, width - min_preview_width - 2)
    if list_width >= 8:
        return Viewport(
            width, start, list_width, rows - start + 1, 1, list_width + 3,
            width - list_width - 2, rows,
        )
    return Viewport(width, 1, 0, 0, 1, 1, width, rows)


# @implements s-c4tb8w
# @implements s-pd3k8n
# @implements s-g6r9vn
# @tested-by #ut-7g4k6m
# #im-48ea311c
def theme_preview(name, directory):
    source = directory / ".tuicolors"
    settings = AppRules()
    for rule in ThemeResolver().expand({"include": theme_include(name)}, source):
        selector = scope_selector(rule.key)
        if selector is None:
            settings.add(rule)
        elif selector[0] == "state":
            settings.add_state(rule, selector[1], directory)
    config = AppConfig(
        "theme preview", source, settings.colors, settings.values,
        visual_variants=settings.visual_variants,
    )
    palette = {}
    for variant in VARIANTS:
        colors = {}
        scope = f"theme.{variant}"
        for channel in COLOR_CHANNELS:
            key = f"{scope}.colors.{channel}"
            if origin := settings.values.get(key):
                frames = config.expand_color(key, rule_color(origin), origin, ())
                if color := first_color(frames, directory.name):
                    colors[channel] = color
        entries = config.resolve_visuals(
            settings.visual_variants.get(scope, {}), ANSI_COLOR_FIELDS, (),
        )
        swatches = {}
        for field, frames in entries.items():
            if color := first_color(frames, directory.name):
                _, role, channel = field.split(".")
                swatches.setdefault(role, {})[channel] = color
        if swatches:
            colors["palette"] = swatches
        palette[variant] = colors
    return palette


def first_color(frames, directory):
    expression = next(color_expressions(frames or ()), None)
    return resolve(expression, directory) if expression is not None else None


def color_style(channel, value):
    if value is None:
        return ""
    red, green, blue = bytes.fromhex(value[1:])
    code = 48 if channel == "bg" else 38
    return f"\033[{code};2;{red};{green};{blue}m"


def at(row, column, text):
    return f"\033[{row};{column}H{text}"


# @implements s-g4n7xq
# @implements s-r6k9qn
# @implements s-t5v8fb
# @implements s-v8j3bw
# @implements s-c8v4nh
# @implements s-y5p7dg
# @tested-by #ut-g3p9zd
# @tested-by #ut-w7c3vm
# @tested-by #ut-h6n8ps
# @tested-by #ut-t4d6kv
# #im-a89a44c5
def swatch_slots(length, size):
    return max(0, (length - SWATCH_MARGIN) // (size + SWATCH_MARGIN))


def swatches_per_page(view):
    columns = swatch_slots(view.preview_width, SWATCH_WIDTH)
    rows = swatch_slots(view.preview_rows // 2 - 1, SWATCH_HEIGHT)
    return columns * rows


def distribute(total, size, count):
    space = total - size * count
    return [
        index * size + (index + 1) * space // (count + 1)
        for index in range(count)
    ]


def palette_rows(width, height, palette, style, swatches):
    count = len(swatches)
    cols = min(count, swatch_slots(width, SWATCH_WIDTH))
    rows = (count + cols - 1) // cols
    lines = [style + " " * width] * height
    for row, start in zip(distribute(height, SWATCH_HEIGHT, rows),
                          range(0, count, cols)):
        end = min(start + cols, count)
        blank = []
        labeled = []
        written = 0
        for col, index in zip(
            distribute(width, SWATCH_WIDTH, end - start), swatches[start:end],
        ):
            role = ANSI_PALETTE_NAMES[index]
            colors = palette.get(role, {})
            font = color_style("font", colors.get("font")) or f"\033[{30 + index}m"
            bg = color_style("bg", colors.get("bg")) or f"\033[{40 + index}m"
            prefix = style + " " * (col - written) + font + bg
            blank.append(prefix + " " * SWATCH_WIDTH)
            labeled.append(prefix + role.center(SWATCH_WIDTH))
            written = col + SWATCH_WIDTH
        trailing = style + " " * (width - written)
        padding = ["".join(blank) + trailing] * (SWATCH_HEIGHT // 2)
        lines[row:row + SWATCH_HEIGHT] = [
            *padding, "".join(labeled) + trailing, *padding,
        ]
    return lines


def preview_panel(view, colors, title, row, height, swatches):
    style = RESET_STYLE + "".join(
        color_style(channel, colors.get(channel)) for channel in COLOR_CHANNELS
    )
    width = view.preview_width
    if not height:
        return ""
    if colors and swatches:
        lines = [style + title[:width].center(width)]
        lines.extend(palette_rows(width, height - 1,
                                  colors.get("palette", {}), style, swatches))
    else:
        hint = "Resize for swatches" if colors else "Preview unavailable"
        labels = (title, hint) if height > 1 or not colors else (hint,)
        lines = [style + label[:width].center(width) for label in labels[:height]]
    lines.extend([style + " " * width] * (height - len(lines)))
    return "".join(at(row + index, view.preview_col, line + RESET_STYLE)
                   for index, line in enumerate(lines))


def draw_picker(output, names, selected, first, view, palette, swatches, page):
    rendered = [RESET_STYLE, "\033[2J"]
    if view.list_rows and view.start_row == 2:
        title = "Up/Down Left/Right Enter Esc/q"
        rendered.append(at(1, 1, title[:view.list_width]))
    for index, name in enumerate(names[first:first + view.list_rows], start=first):
        active = index == selected
        label = (("> " if active else "  ") + name)[:view.list_width]
        if active:
            label = "\033[7m" + label.ljust(view.list_width) + RESET_STYLE
        rendered.append(at(view.start_row + index - first, 1, label))
    if view.preview_rows:
        lighter_rows = (view.preview_rows + 1) // 2
        darker_rows = view.preview_rows - lighter_rows
        lighter_title = "Lighter"
        if not view.list_rows:
            prefix = "Lighter  > "
            name_width = max(0, view.preview_width - len(prefix) - len(page))
            lighter_title = prefix + names[selected][:name_width]
        rendered.append(preview_panel(
            view, palette.get("lighter", {}), lighter_title + page,
            view.preview_row, lighter_rows, swatches,
        ))
        rendered.append(preview_panel(
            view, palette.get("darker", {}), "Darker" + page,
            view.preview_row + lighter_rows, darker_rows, swatches,
        ))
    if view.list_rows:
        rendered.append(at(view.start_row + selected - first,
                           view.list_width + 1, ""))
    else:
        rendered.append(at(1, view.width + 1, ""))
    output.write("".join(rendered))
    output.flush()


def available_byte(fd, timeout):
    return os.read(fd, 1) if select.select([fd], [], [], timeout)[0] else None


def picker_key(fd):
    key = available_byte(fd, 0.1)
    if key in (b"", b"\x03", b"q"):
        return "cancel"
    if key in (b"\r", b"\n"):
        return "select"
    if key == b"\x1b":
        if available_byte(fd, 0.04) in (b"[", b"O"):
            arrows = {b"A": "up", b"B": "down", b"C": "right", b"D": "left"}
            return arrows.get(available_byte(fd, 0.04))
        return "cancel"
    return None


# @implements s-p8kc5r
# @implements s-c4tb8w
# @implements s-s7c5nk
# @implements s-k5r9vz
# @implements s-h2t8mv
# @implements s-q6m4ht
# @implements s-x8tw4k
# @implements s-m8b5yr
# @tested-by #ut-v8y7j4
# @tested-by #ut-j3f9k2
# @tested-by #ut-c7h4b5
# @tested-by #ut-k6f9q7
# @tested-by #ut-b6h3kv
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

    selected = first = page = 0
    previous = None
    try:
        tty.setcbreak(input_fd, termios.TCSANOW)
        sys.stdout.write(ALTERNATE_SCREEN)
        sys.stdout.flush()
        while True:
            size = os.get_terminal_size(output_fd)
            view = viewport(size.columns, size.lines)
            capacity = swatches_per_page(view)
            swatch_count = len(ANSI_PALETTE_NAMES)
            pages = ((swatch_count + capacity - 1) // capacity
                     if capacity else 1)
            page = min(page, pages - 1)
            if previous != (size, selected, page):
                first = max(first, selected - view.list_rows + 1)
                first = min(first, selected, max(0, len(names) - view.list_rows))
                start = page * capacity
                swatches = range(start, min(start + capacity, swatch_count))
                page_text = f"  {page + 1}/{pages}" if pages > 1 else ""
                draw_picker(sys.stdout, names, selected, first, view,
                            preview(names[selected]), swatches, page_text)
                previous = size, selected, page
            key = picker_key(input_fd)
            if key == "select":
                return names[selected]
            if key == "cancel":
                return None
            if key == "up":
                selected = max(0, selected - 1)
            elif key == "down":
                selected = min(len(names) - 1, selected + 1)
            elif key == "left":
                page = max(0, page - 1)
            elif key == "right":
                page = min(pages - 1, page + 1)
    finally:
        try:
            termios.tcsetattr(input_fd, termios.TCSANOW, previous_mode)
        finally:
            sys.stdout.write(RESTORE_SCREEN)
            sys.stdout.flush()
