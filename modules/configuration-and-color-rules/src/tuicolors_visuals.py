"""Parse optional status visuals while preserving their defining rules."""

from dataclasses import dataclass, replace
from pathlib import Path
import re

from tuicolors_colors import COLOR_CHANNELS, parse_pattern
from tuicolors_themes import rule_entries


SHADER_NAME = re.compile(r"[a-z0-9][a-z0-9_-]*")
CURSOR_SHAPE = re.compile(r"(?:blinking )?(?:block|box|bar|underline)")
VARIANT = re.compile(r"\$theme\.[^\s.,$\[\]*?]+")
VISUAL_FIELDS = frozenset({"wallpaper", "title", "shader"})
PAIRED_VISUALS = frozenset({"cursor", "selection"})
ANSI_PALETTE_NAMES = (
    "black", "red", "green", "yellow", "blue", "purple", "cyan", "white",
)
ANSI_COLOR_FIELDS = frozenset(
    f"palette.{name}.{channel}"
    for name in ANSI_PALETTE_NAMES for channel in COLOR_CHANNELS
)
VISUAL_COLOR_FIELDS = frozenset(
    f"{section}.colors.{channel}"
    for section in PAIRED_VISUALS for channel in COLOR_CHANNELS
) | ANSI_COLOR_FIELDS


# @implements s-8a7c4t
# @tested-by #ut-n9c4v8
# #im-1d35c6e1
def shader_name(value):
    if not isinstance(value, str) or not SHADER_NAME.fullmatch(value):
        raise ValueError("expected a lowercase shader name such as 'soft_glow'")
    return value


# @implements s-4d6vqw
# @implements s-v9k3fy
# @implements s-c4x9jy
# @implements s-ty6q9p
# @implements s-tt8k2r
# @implements s-td4m7v
# @implements s-tr5c8n
# @tested-by #ut-t4d7k2
# @tested-by #ut-j6w2qb
# #im-c4ec2a81
@dataclass(frozen=True)
class TitleSubstitution:
    source: str
    pattern: re.Pattern
    replacement: str
    count: int

    def apply(self, original, *, app="", directory=""):
        replacement = self._replacement_template(
            self.replacement, app=app, directory=directory
        )
        return self.pattern.sub(replacement, original, count=self.count)

    @staticmethod
    def _replacement_template(replacement, *, app="", directory=""):
        values = {"app": app, "dir": directory}

        def expand_token(token):
            escaped, braced, bare = token.groups()
            if variable := braced or bare:
                return str(values[variable]).replace("\\", r"\\")
            if escaped is None:
                return r"\g<0>"
            if escaped in "123456789":
                return rf"\g<{escaped}>"
            return escaped.replace("\\", r"\\")

        return re.sub(
            r"\\(.)|&|\$(?:\{(app|dir)\}|(app|dir)(?!\w))",
            expand_token,
            replacement,
        )

    @classmethod
    def parse(cls, source):
        syntax_error = (
            "expected a title substitution 's/pattern/replacement/' with optional 'g'"
        )
        if not isinstance(source, str) or len(source) < 4 or source[0] != "s":
            raise ValueError(syntax_error)
        if re.search(r"[\x00-\x1f\x7f-\x9f]", source):
            raise ValueError("title substitutions cannot contain control characters")
        delimiter = source[1]
        if delimiter.isalnum() or delimiter.isspace() or delimiter == "\\":
            raise ValueError(syntax_error)
        separator = re.escape(delimiter)
        part = rf"((?:\\[^\n]|[^\\{separator}\n])*){separator}"
        match = re.fullmatch(rf"s{separator}{part}{part}(g?)", source)
        if match is None:
            raise ValueError(syntax_error)

        expression, replacement, flag = match.groups()
        try:
            pattern = re.compile(expression)
            pattern.sub(cls._replacement_template(replacement), "")
        except re.error as exc:
            raise ValueError(f"invalid title substitution: {exc}") from exc
        return cls(source, pattern, replacement, 0 if flag else 1)


# @implements s-3hwq9j
# @implements s-bc7h4m
# @implements s-w8k3yn
# @implements s-b2wn6f
# @implements s-j9sv3h
# @implements s-x8bp6t
# @implements s-v5ma2y
# @implements s-6crx8k
# @implements s-r5twq8
# @tested-by #ut-v8f2p4
# @tested-by #ut-w5k8h3
# @tested-by #ut-q9k3nt
# #im-1f965dae
def visual_rule(field, rule, scope):
    value = rule.value
    try:
        if value is not None:
            if field == "wallpaper":
                if not isinstance(value, str) or not value.strip():
                    raise ValueError("expected a non-empty image file path")
                path = Path(value)
                if path.parts[:1] == ("~",):
                    path = Path.home().joinpath(*path.parts[1:])
                value = str((rule.source.parent / path).resolve())
            elif field == "title":
                value = TitleSubstitution.parse(value)
            elif field == "shader":
                value = shader_name(value)
            elif field in VISUAL_COLOR_FIELDS:
                value = parse_pattern(value)
            else:
                value = " ".join(value.split()) if isinstance(value, str) else ""
                if not CURSOR_SHAPE.fullmatch(value):
                        raise ValueError(
                            "expected [blinking] block, box, bar, or underline"
                        )
    except (ValueError, OSError, OverflowError) as exc:
        raise rule.error(f"{scope}.{field}: {exc}") from exc
    return replace(rule, key=f"{scope}.{field}", value=value)


def visual_fields(rule, scope):
    if rule.key in VISUAL_FIELDS:
        return {rule.key: visual_rule(rule.key, rule, scope)}
    section = rule.key
    if section == "palette":
        return ansi_palette_fields(rule, scope)
    if section not in PAIRED_VISUALS:
        return {}
    colors_prefix = f"{section}.colors"
    if isinstance(rule.value, str) and VARIANT.fullmatch(rule.value):
        return {
            f"{colors_prefix}.{channel}": replace(
                rule, key=f"{scope}.{colors_prefix}.{channel}",
                value=f"{rule.value[1:]}.colors.{channel}",
            )
            for channel in COLOR_CHANNELS
        }
    if rule.value is None:
        fields = visual_pair_colors(rule, scope, colors_prefix)
        if section == "cursor":
            fields["cursor.shape"] = visual_rule("cursor.shape", rule, scope)
        return fields
    if not isinstance(rule.value, dict):
        raise rule.error(f"{scope}.{section}: expected a mapping or $theme variant")
    fields = {}
    for key, value, node, value_node in rule_entries(
        rule.value, rule.source, rule.value_node, rule.chain
    ):
        option = replace(rule, value=value, node=node or rule.node,
                         value_node=value_node)
        if key == "colors":
            fields.update(visual_pair_colors(option, scope, colors_prefix))
        elif section == "cursor" and key == "shape":
            fields["cursor.shape"] = visual_rule("cursor.shape", option, scope)
        else:
            raise option.error(f"{scope}.{section}.{key}: unknown field")
    return fields


def visual_pair_colors(rule, scope, prefix):
    if rule.value is None:
        return {f"{prefix}.{channel}": visual_rule(f"{prefix}.{channel}", rule, scope)
                for channel in COLOR_CHANNELS}
    if not isinstance(rule.value, dict):
        raise rule.error(f"{scope}.{prefix}: expected a mapping of bg and font")
    fields = {}
    for channel, value, node, _ in rule_entries(
        rule.value, rule.source, rule.value_node, rule.chain
    ):
        field = f"{prefix}.{channel}"
        origin = replace(rule, value=value, node=node or rule.node)
        if channel not in COLOR_CHANNELS:
            raise origin.error(f"{scope}.{field}: expected bg or font")
        fields[field] = visual_rule(field, origin, scope)
    return fields


# @implements s-qp8s6k
# @implements s-jbr72v
# @implements s-lf7zp4
# @tested-by #ut-p7d3fw
# @tested-by #ut-q8d4kx
# #im-a9c8f32b
def ansi_palette_fields(rule, scope):
    if not isinstance(rule.value, dict):
        raise rule.error(f"{scope}.palette: expected a mapping of ANSI colors")
    fields = {}
    for name, value, node, value_node in rule_entries(
        rule.value, rule.source, rule.value_node, rule.chain
    ):
        entry = replace(rule, value=value, node=node or rule.node,
                        value_node=value_node)
        path = f"palette.{name}"
        if name not in ANSI_PALETTE_NAMES:
            raise entry.error(f"{scope}.{path}: expected an ANSI color name")
        if not isinstance(value, dict):
            raise entry.error(f"{scope}.{path}: expected a mapping of bg and font")
        fields.update(visual_pair_colors(entry, scope, path))
    return fields
