"""Set and display application session states using terminal colors."""

import argparse
from fnmatch import fnmatchcase
import os
from pathlib import Path
import sys

import yaml

from tuicolors_apps import APP_NAMES as APPS, app_module
from tuicolors_bootstrap import ROOT
from tuicolors_colors import COLOR_CHANNELS, checked_frames, parse_pattern
from tuicolors_config import (
    GLOB_TOKENS, normalize_rules, set_allow_in_git, set_colors, set_options,
    set_palette, set_theme, set_variable,
)
from tuicolors_describe import describe
from tuicolors_files import file_lock, parse_yaml, write_text
from tuicolors_monitor import restart_monitors, run_monitor, start_monitor
from tuicolors_platforms import macos_ghostty
from tuicolors_setup import setup
from tuicolors_state import process_app, set_state
from tuicolors_theme_history import recently_used_first
from tuicolors_themes import install_theme, installed_themes, uninstall_theme

SHELLS = ("bash", "fish", "tcsh", "zsh")
TERMINAL_ADAPTERS = {"ghostty": macos_ghostty}
LEGACY_TERMINAL_ADAPTER = "ghostty"
CONFIG_EDIT_COMMANDS = {"allow-in-git", "color", "pick", "reset", "set", "statefile"}
COLOR_SETTINGS = {"color", "colors"}
BUILTIN_STATES = {"active", "blocked", "completed", "error", "working"}
CONFIG_TARGET_HELP = (
    "Edit the current directory's .tuicolors by default. "
    "Append 'in DIRECTORY' to edit another existing directory's .tuicolors."
)
DIRECTORY_PATTERN_HELP = (
    "directory glob relative to the configuration file (default: %(default)s)"
)


def add_command(subparsers, name, summary, **options):
    return subparsers.add_parser(
        name, help=summary, description=summary, **options
    )


def parse_args(argv):
    # @implements s-v9pr6b
    # @implements s-tc0131
    # @implements s-tc0147
    # @implements s-j9br3v
    # @implements s-ht8p5r
    # @implements s-p3fx9a
    # @implements s-z4th8n
    # @implements s-vx7d4m
    # @implements s-k8q3zn
    # @implements s-j6w2pb
    # @implements s-c7m4rg
    # @tested-by #ut-9j4cx8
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
    sub = cli.add_subparsers(dest="command", metavar="COMMAND")
    add_command(sub, "run", "Start the monitor in this terminal.")
    add_command(
        sub, "restart", "Restart every running monitor with this installation."
    )
    add_command(
        sub, "setup", "Set up bundled themes and choose app integrations."
    )

    for name, summary in (
        ("color", "Set a background color rule."),
        ("statefile", "Set the file used to store session states."),
    ):
        command = add_command(sub, name, summary, epilog=CONFIG_TARGET_HELP)
        command.add_argument(
            "--dir", default="*", metavar="GLOB", help=DIRECTORY_PATTERN_HELP
        )
        command.add_argument(
            "--app", default="*", metavar="GLOB",
            help="application name glob (default: %(default)s)",
        )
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
        usage="%(prog)s [--app APP] [--session ID] (STATE | --clear)",
    )
    state.add_argument("--app", help="application name (default: parent command)")
    state.add_argument(
        "--session", metavar="ID", help="session ID (default: parent PID)"
    )
    state.add_argument(
        "--clear", action="store_true", help="remove the session's stored state"
    )
    state.add_argument("state", nargs="?", metavar="STATE", help="state to report")

    setting = add_command(
        sub, "set", "Set a color, theme, or configuration value.",
        usage=(
            "%(prog)s [--app APP] [--dir GLOB] SETTING [in DIRECTORY]\n"
            "       SETTING can be any of:\n"
            "         color COLOR                  build a palette\n"
            "         color bg|font [STATE] COLOR  set a rule or channel preset\n"
            "         STATE COLOR                  set a built-in, shell, or glob state\n"
            "         theme NAME                   use a named or 'random' theme\n"
            "         VAR VALUE                    assign a named or dot-separated field"
        ),
        epilog=(
            "Use 'set colors' as an alias for 'set color'. Values use YAML "
            "syntax. For example, tuicolors set theme.lighter.colors.bg '#123456'. "
            + CONFIG_TARGET_HELP
        ),
    )
    setting.add_argument(
        "--app",
        help=(
            "application name or glob. By default, colors use the detected "
            "app or shell. Themes and values use directory scope."
        ),
    )
    setting.add_argument(
        "--dir", default="*", metavar="GLOB", help=DIRECTORY_PATTERN_HELP
    )
    setting.add_argument("setting", help=argparse.SUPPRESS)
    setting.add_argument("parts", nargs="+", help=argparse.SUPPRESS)

    picking = add_command(
        sub, "pick", "Pick an installed theme interactively.",
        epilog="Press Enter to apply the highlighted theme or Escape to cancel. "
        + CONFIG_TARGET_HELP,
    )
    picking.add_argument(
        "--app", metavar="GLOB",
        help="application name or glob (default: directory scope)",
    )
    picking.add_argument(
        "--dir", default="*", metavar="GLOB", help=DIRECTORY_PATTERN_HELP
    )
    picking.add_argument("item", choices=("theme",), help="settings to pick")
    picking.add_argument(
        "pattern", nargs="?", metavar="PATTERN",
        help="case-sensitive shell glob (default: all installed themes)",
    )

    themes = add_command(sub, "theme", "Manage installed themes.").add_subparsers(
        dest="action", required=True
    )
    install = add_command(themes, "install", "Install a YAML theme or a theme pack.")
    install.add_argument(
        "--replace", action="store_true", help="replace a theme of the same name"
    )
    install.add_argument(
        "file", type=Path, metavar="FILE|DIRECTORY",
        help="one YAML theme file or a directory containing a theme pack",
    )
    add_command(themes, "list", "List installed themes.")
    uninstall = add_command(themes, "uninstall", "Remove an installed theme.")
    uninstall.add_argument("name", metavar="NAME", help="installed theme name")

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
            "'app(codex).status(working).colors.bg'"
        ),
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
        integration = add_command(sub, name, summary)
        integration.add_argument(
            "app", choices=APPS, help="application integration"
        )

    arguments = sys.argv[1:] if argv is None else list(argv)
    # Pull out scope options before parsing a multiword color or target directory.
    selectors = argparse.ArgumentParser(prog=cli.prog, usage=argparse.SUPPRESS, add_help=False)
    selectors.add_argument("--app")
    selectors.add_argument("--dir")
    selection, arguments = selectors.parse_known_args(arguments)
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
    if len(arguments) >= 3 and arguments[0] in CONFIG_EDIT_COMMANDS and arguments[-2] == "in":
        preceding = arguments[-3]
        # A value-taking option may itself have the value "in".
        if not preceding.startswith("--") or preceding == "--" or "=" in preceding:
            if not arguments[-1]:
                cli.error("'in' requires a directory")
            target = Path(arguments[-1])
            arguments = arguments[:-2]
    arguments[1:1] = [f"--{name}={value}" for name, value in vars(selection).items() if value is not None]
    parsed = cli.parse_args(arguments)
    if parsed.command == "reset" and parsed.directory is not None:
        if target is not None:
            reset.error("specify the reset directory once")
        target = parsed.directory
    parsed.config_directory = target
    return parsed


def current_app(explicit_app=None):
    # @implements s-p7t2wj
    # @tested-by #ut-m8r4cj
    # #im-a479d728
    if explicit_app is not None:
        return explicit_app
    for app in APPS:
        module = app_module(app)
        detect = getattr(module, "in_session", None)
        if detect and detect():
            return app
    try:
        parent_shell = process_app(os.getppid())
    except (OSError, ValueError):
        parent_shell = ""
    if parent_shell in SHELLS:
        return parent_shell
    login_shell = Path(os.environ.get("SHELL", "")).name
    return login_shell if login_shell in SHELLS else "zsh"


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


def set_preset(directory, pattern, app, channel, color):
    # @implements s-tc0141
    # @tested-by #ut-2g7vfm
    # #im-c564ab19
    module = app_module(app) if app in APPS else None
    preset = getattr(module, "color_preset", None)
    if preset is None:
        raise ValueError(f"{app} has no color preset; specify a state")
    require_base_color(color)
    set_colors(directory, pattern, app, channel, preset(color, channel=channel))


def home_defaults():
    text = Path(__file__).with_name("tuicolors_default.yml").read_text(encoding="utf-8")
    base, _ = parse_yaml(text)
    settings = base
    for app in APPS:
        module = app_module(app)
        restore = getattr(module, "restore_defaults", None)
        if restore is not None:
            settings = restore(settings)
    return text if settings == base else yaml.safe_dump(settings, sort_keys=False, allow_unicode=True)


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
    # @implements s-tc0149
    # @implements s-tc0150
    # @implements s-tc0151
    # @tested-by #ut-v3rw8g
    # #im-f4a91ac7
    path = directory / ".tuicolors"
    with file_lock(path):
        content = home_defaults() if directory == Path.home().resolve() else ""
        write_text(path, content)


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
            set_colors(directory, args.dir, args.app, "bg", {args.state: " ".join(args.color)})
        elif args.command == "set" and args.setting == "theme":
            # @implements s-n6mp2v
            # @implements s-tc0098
            # @tested-by #ut-g7r3mc
            # #im-a9806d4f
            if len(args.parts) != 1:
                raise ValueError("provide one theme name")
            name = set_theme(directory, args.dir, args.app, args.parts[0])
            if args.parts[0] == "random":
                print(name)
        elif args.command == "set" and (
            args.setting in COLOR_SETTINGS or state_shorthand(args.setting)
        ):
            # @implements s-tc0142
            # @implements s-p7mj3v
            # @implements s-w9fz4d
            # @tested-by #ut-w4fz8v
            # #im-17ca49de
            channel, state, color = parse_color_setting([args.setting, *args.parts])
            app = current_app(args.app)
            if channel is None:
                require_base_color(color)
                set_palette(directory, args.dir, app, color)
            elif state is None:
                set_preset(directory, args.dir, app, channel, color)
            else:
                set_colors(directory, args.dir, app, channel, {state: color})
        elif args.command == "set":
            set_variable(directory, args.dir, args.app, args.setting,
                         parse_variable_value(args.parts))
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
            # @implements s-d7zh4n
            # @implements s-g5kd7x
            # @tested-by #ut-f5z7pq
            # #im-1f6b0ce7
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
                set_theme(directory, args.dir, args.app, name, resolve_random=False)
        elif args.command == "theme":
            if args.action == "install":
                install_theme(args.file, replace=args.replace, normalize=normalize_rules)
            elif args.action == "uninstall":
                uninstall_theme(args.name)
            else:
                for name in installed_themes():
                    print(name)
        elif args.command == "describe":
            print(describe(directory, args.fields, current_app()), end="")
        elif args.command == "reset":
            reset_config(directory)
        elif args.command == "statefile":
            set_options(directory, args.dir, args.app, {"state-file": args.path})
        elif args.command == "allow-in-git":
            # @implements s-tc0152
            # @tested-by #ut-m6ck7y
            # #im-c9d1a245
            set_allow_in_git(directory, args.value == "true")
        elif args.command == "state":
            # @implements s-tc0157
            # @implements s-tc0158
            # @tested-by #ut-c9hw2x
            # #im-3dfac631
            if args.clear != (args.state is None):
                raise ValueError("provide a state or use --clear")
            pid = os.getppid()
            app = args.app if args.app is not None else process_app(pid)
            session = args.session if args.session is not None else str(pid)
            set_state(directory, app, session, args.state)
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
                module.configure(executable, install=args.command == "install")
        return 0
    except (OSError, RuntimeError, ValueError, OverflowError) as exc:
        print(f"tuicolors: {exc}", file=sys.stderr)
        return 1
