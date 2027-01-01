"""Set and display application session states using terminal colors."""

import argparse
from fnmatch import fnmatchcase
import os
from pathlib import Path
import re
import sys

import yaml

from tuicolors_apps import APP_NAMES as APPS, app_module
from tuicolors_bootstrap import ROOT
from tuicolors_colors import COLOR_CHANNELS, checked_frames, parse_pattern
from tuicolors_config import (
    GLOB_TOKENS, add_theme, clear_scoped_variable, normalize_rules, read_config,
    serialize_config, set_allow_in_git, set_colors, set_palette,
    set_scoped_variable, set_theme, split_field_path,
)
from tuicolors_describe import describe, find_themes
from tuicolors_files import VERSION, file_lock, parse_yaml, write_text
from tuicolors_install_warnings import (
    installed_theme_effects, warn_install_effects,
)
from tuicolors_monitor import restart_monitors, run_monitor, start_monitor
from tuicolors_platforms import macos_ghostty
from tuicolors_setup import configure_app, restore_app_defaults, setup
from tuicolors_state import process_app, set_state
from tuicolors_theme_history import recently_used_first
from tuicolors_themes import install_theme, installed_themes, uninstall_theme

SHELLS = ("bash", "fish", "tcsh", "zsh")
SHELL_CALLERS = {
    *SHELLS, "ash", "csh", "dash", "ksh", "mksh", "nu", "pwsh", "sh", "xonsh",
}
TERMINAL_ADAPTERS = {"ghostty": macos_ghostty}
LEGACY_TERMINAL_ADAPTER = "ghostty"
CONFIG_EDIT_COMMANDS = {
    "add": 3, "allow-in-git": 1, "clear": 2, "color": 2, "pick": 2,
    "reset": 1, "set": 3, "statefile": 2,
}
STATE_ADDRESS = re.compile(r"state\.app\(([^()]+)\)\.session\(([^()]*)\)")
COLOR_SETTINGS = {"color", "colors"}
BUILTIN_STATES = {"active", "blocked", "completed", "error", "working"}
CONFIG_TARGET_HELP = (
    "Edit the current directory's .tuicolors by default. "
    "Append 'in DIRECTORY' to edit another existing directory's .tuicolors."
)
STATE_TARGET_HELP = (
    "A state.app(APP).session(ID) address uses that app's configured state file. "
    "An empty session() uses the parent PID. 'in DIRECTORY' selects the "
    "app's working directory for state-file lookup. State writes require a "
    "nonempty reason and accept --pid PID to specify the owning process."
)


def add_command(subparsers, name, summary, **options):
    return subparsers.add_parser(
        name, help=summary, description=summary, **options
    )


def parse_args(argv):
    # @implements s-v9pr6b
    # @implements s-b29ax6
    # @implements s-b7j2fm
    # @implements s-tc0147
    # @implements s-x4r8kf
    # @implements s-ht8p5r
    # @implements s-p3fx9a
    # @implements s-q8j4vw
    # @implements s-z4th8n
    # @implements s-vx7d4m
    # @implements s-k8q3zn
    # @implements s-j6w2pb
    # @implements s-c7m4rg
    # @implements s-e6p9nv
    # @implements s-y8m3wf
    # @implements s-d4j7vc
    # @tested-by #ut-9j4cx8
    # @tested-by #ut-z8c3vx
    # #im-a1c346de
    cli = argparse.ArgumentParser(
        prog="tuicolors",
        description=(
            "Show shell and application states with terminal colors in "
            "Ghostty on macOS. With no command, start the terminal monitor."
        ),
        epilog=(
            "The tuicolor alias accepts the same commands. "
            "See 'man 1 tuicolors' for commands and "
            "'man 5 tuicolors' for configuration."
        ),
    )
    cli.add_argument("-v", "--version", action="version", version=VERSION)
    sub = cli.add_subparsers(dest="command", metavar="COMMAND")
    add_command(sub, "run", "Start the monitor in this terminal.")
    add_command(
        sub, "restart", "Restart every running monitor with this installation."
    )
    add_command(
        sub, "setup", "Initialize the home configuration and choose app integrations."
    )

    for name, summary in (
        ("color", "Set a background color rule."),
        ("statefile", "Set the file used to store session states."),
    ):
        command = add_command(sub, name, summary, epilog=CONFIG_TARGET_HELP)
        if name == "color":
            command.add_argument(
                "--state", default="*", metavar="GLOB",
                help="state name glob (default: %(default)s)",
            )
            command.add_argument(
                "color", nargs="+", metavar="COLOR",
                help="color expression or animation, such as 'blue, 500, red'",
            )
        else:
            command.add_argument(
                "path", metavar="PATH",
                help="state file relative to the app's working directory",
            )

    state = add_command(
        sub, "state", "Report or clear a session state.",
        usage="%(prog)s [--app APP] [--session ID] [--pid PID] "
              "(STATE REASON | --clear)",
    )
    state.add_argument("--app", help="application name (default: parent command)")
    state.add_argument(
        "--session", metavar="ID", help="session ID (default: parent PID)"
    )
    state.add_argument(
        "--clear", action="store_true", help="remove the session's stored state"
    )
    state.add_argument("state", nargs="?", metavar="STATE", help="state to report")
    state.add_argument("reason", nargs="?", metavar="REASON",
                       help="why the session entered the state")
    state.add_argument("--pid", type=int, metavar="PID",
                       help="PID of the process that owns the session")

    setting = add_command(
        sub, "set", "Set a color, theme, configuration value, or session state.",
        usage=(
            "%(prog)s [--pid PID] SETTING [in DIRECTORY]\n"
            "       SETTING can be any of:\n"
            "         color COLOR                  build a palette\n"
            "         color bg|font [STATE] COLOR  set a rule or channel preset\n"
            "         STATE COLOR                  set a built-in, shell, or glob state\n"
            "         theme NAME                   use a named or 'random' theme\n"
            "         FIELD VALUE                  assign a configuration field\n"
            "         state.app(APP).session(ID) STATE REASON  report a state"
        ),
        epilog=(
            "Field selectors follow dir(GLOB).app(PATTERN).state(PATTERN).FIELD. "
            "Use 'set colors' as an alias for 'set color' with a plain color. "
            "Values use YAML syntax. Example: tuicolors set "
            "'app(codex).colors' '$theme.lighter'. "
            "Scoped color fields accept nested YAML patterns with millisecond "
            "durations and 'stop'. "
            + CONFIG_TARGET_HELP + " " + STATE_TARGET_HELP
        ),
    )
    setting.add_argument("setting", help=argparse.SUPPRESS)
    setting.add_argument("parts", nargs="+", help=argparse.SUPPRESS)
    setting.add_argument("--pid", type=int, metavar="PID",
                         help="PID of the process that owns a session state")

    adding = add_command(
        sub, "add", "Append a theme to the selected scope.",
        usage="%(prog)s THEME-FIELD NAME [in DIRECTORY]",
        epilog="Use 'theme' or a scoped field such as 'app(codex).theme'. "
        + CONFIG_TARGET_HELP,
    )
    adding.add_argument("item", metavar="THEME-FIELD", help="theme scope")
    adding.add_argument("name", metavar="NAME", help="installed theme name")

    clearing = add_command(
        sub, "clear", "Remove a local configuration field or a session state.",
        usage="%(prog)s FIELD [in DIRECTORY]",
        epilog=(
            "Field selectors follow dir(GLOB).app(PATTERN).state(PATTERN).FIELD. "
            "Example: tuicolors clear 'app(codex).cursor.colors'. "
            + CONFIG_TARGET_HELP + " " + STATE_TARGET_HELP
        ),
    )
    clearing.add_argument("setting", metavar="FIELD", help="field or state address")
    clearing.set_defaults(parts=None)

    picking = add_command(
        sub, "pick", "Pick an installed theme interactively.",
        epilog="Press Enter to apply the highlighted theme or Escape or q to cancel. "
        "Use a field such as 'dir(.).app(codex).theme' to select a scope. "
        + CONFIG_TARGET_HELP,
    )
    picking.add_argument("item", metavar="THEME-FIELD", help="theme field to set")
    picking.add_argument(
        "pattern", nargs="?", metavar="PATTERN",
        help="case-sensitive shell glob (default: all installed themes)",
    )

    themes = add_command(sub, "theme", "Manage installed themes.").add_subparsers(
        dest="action", required=True
    )
    install = add_command(themes, "install", "Install a personal YAML theme or theme pack.")
    install.add_argument(
        "--replace", action="store_true", help="replace a personal theme of the same name"
    )
    install.add_argument(
        "file", type=Path, metavar="FILE|DIRECTORY",
        help="one YAML theme file or a directory containing a theme pack",
    )
    add_command(themes, "list", "List bundled and personal themes.")
    uninstall = add_command(themes, "uninstall", "Remove a personal theme.")
    uninstall.add_argument("name", metavar="NAME", help="personal theme name")

    shaders = add_command(sub, "shader", "Manage installed shaders.").add_subparsers(
        dest="action", required=True
    )
    shader_install = add_command(shaders, "install", "Install a GLSL shader extension.")
    shader_install.add_argument("file", type=Path, metavar="FILE", help="one .glsl file")
    shader_install.add_argument("--replace", action="store_true", help="replace a shader of the same name")
    add_command(shaders, "list", "List installed shaders.")
    shader_uninstall = add_command(shaders, "uninstall", "Remove an installed shader.")
    shader_uninstall.add_argument("name", metavar="NAME", help="installed shader name")

    inspection = add_command(
        sub, "describe", "Show effective settings or inspect themes.",
        usage=(
            "%(prog)s [FIELD ...]\n"
            "       %(prog)s themes\n"
            "       %(prog)s theme [NAME]"
        ),
        epilog=(
            "With no fields, show the merged settings. Use 'themes' to list "
            "themes with descriptions or 'theme [NAME]' to inspect the active "
            "palette or a named theme."
        ),
    )
    inspection.add_argument(
        "fields", nargs="*", metavar="FIELD",
        help=(
            "setting or scoped field, such as "
            "'app(codex).state(working).colors.bg'"
        ),
    )

    search = add_command(sub, "find", "Search the theme catalog.").add_subparsers(
        dest="subject", required=True
    )
    theme_search = add_command(
        search, "themes", "Search theme names, descriptions, and settings."
    )
    theme_search.add_argument(
        "pattern", metavar="PATTERN", help="case-insensitive substring or glob"
    )

    reset = add_command(
        sub, "reset", "Restore home defaults or empty a directory config.",
        usage="%(prog)s [DIRECTORY | in DIRECTORY]", epilog=CONFIG_TARGET_HELP,
    )
    reset.add_argument(
        "directory", nargs="?", type=Path, metavar="DIRECTORY",
        help="directory to reset (default: current directory)",
    )
    sharing = add_command(
        sub, "allow-in-git", "Set whether Git may track the color settings.",
        epilog=CONFIG_TARGET_HELP,
    )
    sharing.add_argument(
        "value", nargs="?", choices=("true", "false"), default="true",
        help="permit or prevent tracking (default: %(default)s)",
    )
    for name, summary in (
        ("install", "Install an application integration."),
        ("uninstall", "Remove an application integration."),
    ):
        epilog = ("If the app has a theme, ~/.tuicolors references its packaged theme "
                  "with 'include: app(APP)'." if name == "install" else None)
        integration = add_command(sub, name, summary, epilog=epilog)
        integration.add_argument(
            "app", choices=APPS, help="application integration"
        )

    arguments = sys.argv[1:] if argv is None else list(argv)
    if arguments[:1] == ["hook"]:
        hook = sub.add_parser("hook")
        hook.add_argument("app", nargs="?", default="codex", choices=APPS)
    elif arguments[:1] == ["_monitor"]:
        monitor = sub.add_parser("_monitor")
        monitor.add_argument("--adapter")
        monitor.add_argument("fd", type=int)
        monitor.add_argument("lock", type=int)
        monitor.add_argument("directory", type=Path)
        monitor.add_argument("context", type=Path)
    elif arguments[:1] == ["_supports_terminal"]:
        sub.add_parser("_supports_terminal")
    elif arguments[:1] == ["_shell-path"]:
        shell_path = sub.add_parser("_shell-path")
        shell_path.add_argument("app", choices=SHELLS)
    elif arguments[:1] == ["_shell-event"]:
        shell_event = sub.add_parser("_shell-event")
        shell_event.add_argument("app", choices=SHELLS)
        shell_event.add_argument("pid", type=int)
        shell_event.add_argument("phase", choices=("start", "before", "after", "exit"))
        shell_event.add_argument("detail", nargs="?", default="")
    target = None
    minimum = CONFIG_EDIT_COMMANDS.get(arguments[0]) if arguments else None
    if minimum is not None and len(arguments) >= minimum + 2 and arguments[-2] == "in":
        preceding = arguments[-3]
        # A value-taking option may itself have the value "in".
        if not preceding.startswith("--") or preceding == "--" or "=" in preceding:
            if not arguments[-1]:
                cli.error("'in' requires a directory")
            target = Path(arguments[-1])
            arguments = arguments[:-2]
    parsed = cli.parse_args(arguments)
    if parsed.command == "reset" and parsed.directory is not None:
        if target is not None:
            reset.error("specify the reset directory once")
        target = parsed.directory
    parsed.config_directory = target
    return parsed


def current_app():
    for app in ("codex", *(name for name in APPS if name != "codex")):
        module = app_module(app)
        detect = getattr(module, "in_session", None)
        if detect and detect():
            return app
    try:
        caller = process_app(os.getppid())
    except (OSError, ValueError):
        caller = ""
    if caller:
        return caller
    login_shell = Path(os.environ.get("SHELL", "")).name
    return login_shell or "zsh"


def configuration_app(app):
    # @implements s-y6k3jb
    # @tested-by #ut-m8r4cj
    # #im-a479d728
    login_shell = Path(os.environ.get("SHELL", "")).name
    return "*" if app in SHELL_CALLERS or app == login_shell else app


def current_terminal_adapter():
    # @implements s-g4pb2t
    # @tested-by #ut-4tk3xr
    # #im-b2d45c78
    for name, adapter in TERMINAL_ADAPTERS.items():
        if adapter.supports_current_terminal(sys.platform, os.environ):
            return name, adapter
    return None


def registered_terminal_adapter(name):
    name = name if name is not None else LEGACY_TERMINAL_ADAPTER
    adapter = TERMINAL_ADAPTERS.get(name)
    if adapter is None or not adapter.supports_platform(sys.platform):
        raise RuntimeError(f"terminal adapter {name!r} is unavailable on this platform")
    return name, adapter


def parse_color_setting(parts):
    command, *values = parts
    if command not in COLOR_SETTINGS:
        return "bg", command, " ".join(values)
    if values and values[0] in COLOR_CHANNELS:
        channel, *values = values
        if len(values) > 1:
            try:
                parse_pattern(" ".join(values))
            except (ValueError, OverflowError):
                state, *values = values
                return channel, state, " ".join(values)
        return channel, None, " ".join(values)
    return None, None, " ".join(values)


def state_shorthand(name):
    return (
        name in BUILTIN_STATES
        or name.startswith(("working-", "completed-", "error-"))
        or ("(" not in name and GLOB_TOKENS.search(name) is not None)
    )


def parse_variable_value(parts):
    # @implements s-d7wq4m
    # @implements s-f4sy8x
    # @tested-by #ut-g9d6qf
    # #im-bd5e391a
    value = " ".join(parts)
    if value.lstrip().startswith("#") or not value:
        return value
    try:
        parsed, _ = parse_yaml(value)
    except yaml.YAMLError as exc:
        raise ValueError(f"invalid YAML value: {exc}") from exc
    return parsed


def require_base_color(color):
    frames = checked_frames(color)
    if len(frames) != 1 or frames[0][1] is not None:
        raise ValueError("expected a single base color")


def set_preset(directory, pattern, app, channel, color, *, target_app):
    # @implements s-tc0141
    # @implements s-p4f6kc
    # @tested-by #ut-2g7vfm
    # #im-c564ab19
    module = app_module(app) if app in APPS else None
    preset = getattr(module, "color_preset", None)
    if preset is None:
        preset = app_module("zsh").color_preset
    require_base_color(color)
    set_colors(directory, pattern, target_app, channel, preset(color, channel=channel))


def theme_scope(selectors, field):
    if field != "theme" or "state" in selectors:
        raise ValueError("provide a theme field scoped by directory or app")
    return selectors.get("dir", "*"), selectors.get("app")


def select_theme(directory, selectors, parts):
    # @implements s-n6mp2v
    # @implements s-tc0098
    # @implements s-kr83bf
    # @implements s-d3n5lw
    # @tested-by #ut-g7r3mc
    # #im-a9806d4f
    directory_glob, app = theme_scope(selectors, "theme")
    if len(parts) != 1:
        raise ValueError("provide one theme name")
    name = set_theme(directory, directory_glob, app, parts[0])
    if parts[0] == "random":
        print(name)


def configuration_scope(selectors, field):
    app = selectors.get("app")
    root_field = field.partition(".")[0]
    if app is None and root_field not in {"theme", "include", "allow-in-git"}:
        app = configuration_app(current_app())
    return selectors.get("dir", "*"), app, selectors.get("state", "*"), field


def timeout_scope_options(selectors, field):
    if field.partition(".")[0] == "timeouts" and selectors.get("state") == "*":
        return {"state_explicit": True}
    return {}


def assign_setting(directory, setting, parts):
    # @implements s-tc0142
    # @implements s-p7mj3v
    # @implements s-f8z3bh
    # @implements s-y2x1ft
    # @implements s-v9r5az
    # @implements s-h5d9wv
    # @implements s-y6k3jb
    # @implements s-t8z4mc
    # @implements s-a9m5gt
    # @implements s-k1w7vh
    # @tested-by #ut-w4fz8v
    # @tested-by #ut-n8m6k2
    # @tested-by #ut-d2r4j8
    # #im-17ca49de
    selectors, field = split_field_path(setting)
    if not field:
        raise ValueError("provide a configuration field after the selectors")
    directory_glob = selectors.get("dir", "*")
    plain_color = not selectors and (field == "color" or state_shorthand(field))
    value = None if plain_color else parse_variable_value(parts)
    if field == "theme" and isinstance(value, str):
        select_theme(directory, selectors, parts)
        return

    if not selectors and (
        plain_color
        or field == "colors" and isinstance(value, str)
        and not value.startswith("$theme.")
    ):
        channel, state, color = parse_color_setting([field, *parts])
        app = current_app()
        target_app = configuration_app(app)
        if channel is None:
            require_base_color(color)
            set_palette(directory, directory_glob, target_app, color)
        elif state is None:
            set_preset(directory, directory_glob, app, channel, color,
                       target_app=target_app)
        else:
            set_colors(directory, directory_glob, target_app, channel, {state: color})
        return

    set_scoped_variable(
        directory, *configuration_scope(selectors, field), value,
        **timeout_scope_options(selectors, field),
    )


def clear_setting(directory, setting):
    # @implements s-f84n2p
    # @implements s-s9d1ht
    # @tested-by #ut-r3nv6q
    # @tested-by #ut-r5g3x6
    # #im-4d790a53
    selectors, field = split_field_path(setting)
    if not field:
        raise ValueError("provide a configuration field after the selectors")
    clear_scoped_variable(
        directory, *configuration_scope(selectors, field),
        **timeout_scope_options(selectors, field),
    )


def legacy_zsh_reason(args, parent):
    # @implements s-k8w4qn
    # @implements s-t7j3vm
    # @tested-by #ut-k4m6zx
    # #im-4e2197af
    if args.app != "zsh" or args.session != str(parent) or args.pid is not None:
        return None
    phase, _, command = args.state.partition("-")
    if phase not in {"working", "completed", "error"}:
        return None
    try:
        app = process_app(parent)
    except ValueError:
        return None
    if app == "zsh":
        return command[:120].strip() or "Shell command"
    return None


def report_session_state(directory, app, session, state, reason, *, pid):
    # @implements s-v9c6mx
    # @implements s-j7q2cm
    # @tested-by #ut-u6s9qk
    # @tested-by #ut-c6q2vh
    # #im-be951c3d
    if not reason or not reason.strip():
        raise ValueError("provide a nonempty reason for the state change")
    if app is None:
        app = process_app(os.getppid())
    set_state(directory, app, session, state, reason, pid=pid)


def edit_session_state(directory, address, parts, *, pid=None):
    # @implements s-f4q3bp
    # @implements s-g7xc21
    # @implements s-z9md5v
    # @implements s-d3cev8
    # @implements s-f9m2xa
    # @implements s-cj62qs
    # @implements s-w2q3nf
    # @implements s-a3r8vw
    # @tested-by #ut-k3m4zp
    # @tested-by #ut-h7r2jx
    # #im-a347ac52
    match = STATE_ADDRESS.fullmatch(address)
    if match is None or not match[1].strip():
        raise ValueError("provide a state address as state.app(APP).session(ID)")
    app, session = match.groups()
    session = session or str(os.getppid())
    if parts is None:
        set_state(directory, app, session, None)
        return
    if len(parts) > 2:
        raise ValueError("provide one state string and one reason")
    state = parts[0]
    reason = parts[1] if len(parts) == 2 else None
    report_session_state(directory, app, session, state, reason, pid=pid)


def home_defaults():
    settings = read_config(Path(__file__).with_name("tuicolors_default"),
                           persist=False)
    try:
        previous = read_config(Path.home() / ".tuicolors", persist=False)
    except (OSError, ValueError):
        previous = {}
    for app in APPS:
        settings = restore_app_defaults(settings, previous, app_module(app))
    return settings


def existing_directory(directory):
    # @implements s-tc0129
    # @tested-by #ut-7fd5r8
    # #im-d292c61a
    directory = directory.expanduser().resolve()
    if not directory.is_dir():
        raise ValueError(f"directory does not exist or is not a directory: {directory}")
    return directory


def reset_config(directory):
    # @implements s-tc0148
    # @implements s-n4vb9q
    # @implements s-tc0150
    # @implements s-tc0151
    # @tested-by #ut-v3rw8g
    # #im-f4a91ac7
    path = directory / ".tuicolors"
    with file_lock(path):
        rules = home_defaults() if directory == Path.home().resolve() else []
        write_text(path, serialize_config(rules))


def main(argv=None, *, executable=ROOT / "bin" / "tuicolors"):
    args = parse_args(argv)
    if args.command == "_supports_terminal":
        return int(current_terminal_adapter() is None)
    try:
        directory = existing_directory(args.config_directory) if args.config_directory is not None else Path.cwd().resolve()
        if args.command in (None, "run"):
            # @implements s-tc0132
            # @tested-by #ut-y6dp3k
            # #im-dc68f3b2
            adapter = current_terminal_adapter()
            if adapter is None:
                raise RuntimeError("no registered adapter supports the current terminal")
            start_monitor(executable, directory, *adapter)
        elif args.command == "restart":
            if not any(adapter.supports_platform(sys.platform) for adapter in TERMINAL_ADAPTERS.values()):
                raise RuntimeError("monitor restart is unavailable on this platform")
            restart_monitors(executable, registered_terminal_adapter)
        elif args.command == "setup":
            setup(executable, APPS)
        elif args.command == "color":
            set_colors(directory, "*", configuration_app(current_app()), "bg",
                       {args.state: " ".join(args.color)})
        elif args.command == "add":
            # @implements s-ad9v4k
            # @implements s-j6t2my
            # @implements s-y4q8vz
            # @implements s-t9e6bh
            # @tested-by #ut-w9p6ak
            # #im-cbd20f3a
            directory_glob, app = theme_scope(*split_field_path(args.item))
            add_theme(directory, directory_glob, app, args.name)
        elif args.command in ("set", "clear"):
            if args.setting.startswith("state."):
                edit_session_state(directory, args.setting, args.parts,
                                   pid=getattr(args, "pid", None))
            elif args.command == "clear":
                clear_setting(directory, args.setting)
            else:
                if args.pid is not None:
                    raise ValueError("--pid requires a session state address")
                assign_setting(directory, args.setting, args.parts)
        elif args.command == "pick":
            # @implements s-k3qy6f
            # @implements s-y5rc8m
            # @implements s-w2gv9n
            # @implements s-j9cw3m
            # @implements s-u8pb2h
            # @implements s-n5zx7f
            # @implements s-v9cn5r
            # @implements s-q8b2dx
            # @implements s-f3mn5p
            # @implements s-v6h2nd
            # @implements s-d7zh4n
            # @implements s-g5kd7x
            # @tested-by #ut-f5z7pq
            # #im-1f6b0ce7
            theme_directory, theme_app = theme_scope(*split_field_path(args.item))
            names = installed_themes()
            if args.pattern is not None:
                names = [name for name in names if fnmatchcase(name, args.pattern)]
                if not names:
                    raise ValueError(f"no installed themes match {args.pattern!r}")
            if not names:
                raise ValueError("no themes are installed")
            from tuicolors_picker import pick_theme
            name = pick_theme(recently_used_first(names), directory)
            if name is not None:
                set_theme(directory, theme_directory, theme_app, name,
                          resolve_random=False)
        elif args.command == "theme":
            if args.action == "install":
                # @implements s-p7t4j2
                # @tested-by #ut-b7q4fw
                # @tested-by #ut-gf7n4q
                # #im-dd1bc054
                names = install_theme(
                    args.file, replace=args.replace, normalize=normalize_rules,
                )
                warn_install_effects(current_terminal_adapter(),
                                     installed_theme_effects(names))
            elif args.action == "uninstall":
                uninstall_theme(args.name)
            else:
                for name in installed_themes():
                    print(name)
        elif args.command == "shader":
            # @implements s-y6h9v2
            # @tested-by #ut-x5n7px
            # #im-074e21be
            from tuicolors_shaders import shader_command
            shader_command(args)
            if args.action == "install":
                warn_install_effects(current_terminal_adapter(), ("shader",))
        elif args.command == "describe":
            print(describe(directory, args.fields, current_app()), end="")
        elif args.command == "find":
            print(find_themes(args.pattern), end="")
        elif args.command == "reset":
            reset_config(directory)
        elif args.command == "statefile":
            set_scoped_variable(directory, "*", configuration_app(current_app()),
                                "*", "state-file", args.path)
        elif args.command == "allow-in-git":
            # @implements s-tc0152
            # @tested-by #ut-m6ck7y
            # #im-c9d1a245
            set_allow_in_git(directory, args.value == "true")
        elif args.command == "state":
            # @implements s-kg7jra
            # @implements s-tc0157
            # @implements s-tc0158
            # @implements s-r7m4jp
            # @tested-by #ut-c9hw2x
            # #im-3dfac631
            if args.clear != (args.state is None):
                raise ValueError("provide a state or use --clear")
            parent = os.getppid()
            session = args.session if args.session is not None else str(parent)
            if args.clear:
                app = args.app if args.app is not None else process_app(parent)
                set_state(directory, app, session, None)
            else:
                reason, owner = args.reason, args.pid
                if reason is None and (
                    legacy_reason := legacy_zsh_reason(args, parent)
                ) is not None:
                    reason, owner = legacy_reason, parent
                report_session_state(directory, args.app, session, args.state,
                                     reason, pid=owner)
        elif args.command == "_monitor":
            _, terminal = registered_terminal_adapter(args.adapter)
            return run_monitor(args.fd, args.lock, args.directory, args.context, terminal)
        elif args.command == "_shell-path":
            from tuicolors_shell import script_path
            print(script_path(args.app))
        elif args.command == "_shell-event":
            from tuicolors_shell import shell_event
            return shell_event(args.app, args.pid, args.phase, args.detail)
        else:
            module = app_module(args.app)
            if args.command == "hook":
                handler = getattr(module, "hook", None)
                if handler is None:
                    raise ValueError(f"{args.app} uses its own lifecycle commands")
                handler()
            else:
                # @implements s-tc0160
                # @tested-by #ut-w6cj9g
                # #im-ec4612b7
                configure_app(module, executable, install=args.command == "install")
        return 0
    except (OSError, RuntimeError, ValueError, OverflowError) as exc:
        print(f"tuicolors: {exc}", file=sys.stderr)
        return 1
