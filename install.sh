#!/bin/sh
set -eu

project_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
bin_dir="$HOME/.local/bin"
platform_dir="$bin_dir/tuicolors_platforms"
config_dir="${XDG_CONFIG_HOME:-"$HOME/.config"}/tuicolors"
codex_home=${CODEX_HOME:-"$HOME/.codex"}
hooks_file="$codex_home/hooks.json"
project_hooks_file="$project_dir/.codex/hooks.json"
hook_command="$bin_dir/codex-tuicolors-hook"
project_hook_command='${HOME}/.local/bin/codex-tuicolors-hook'
legacy_hook_command="$bin_dir/codex-ghostty-title-color-hook"

install -d -m 755 "$bin_dir" "$platform_dir" "$codex_home" "$config_dir"
install -m 755 "$project_dir/bin/tuicolors" "$bin_dir/tuicolors"
install -m 755 "$project_dir/bin/set-bg-color-like-title" "$bin_dir/set-bg-color-like-title"
install -m 755 "$project_dir/bin/codex-tuicolors-hook" "$hook_command"
install -m 644 "$project_dir/bin/tuicolors_logging.py" "$bin_dir/tuicolors_logging.py"
install -m 644 "$project_dir"/bin/tuicolors_platforms/*.py "$platform_dir/"

python3 - "$hooks_file" "$project_hooks_file" "$hook_command" "$project_hook_command" "$legacy_hook_command" "$config_dir/config" <<'PY'
import json
import os
import sys
from pathlib import Path

hooks_file = Path(sys.argv[1])
project_hooks_file = Path(sys.argv[2])
command = sys.argv[3]
project_command = sys.argv[4]
legacy_command = sys.argv[5]
settings_file = Path(sys.argv[6])
state_dir = Path(os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state"))
default_error_log = str(state_dir / "tuicolors" / "errors.log")

settings = json.loads(settings_file.read_text()) if settings_file.exists() else {}
if not isinstance(settings, dict):
    raise SystemExit(f"{settings_file} must contain a JSON object")
settings_changed = False
for key, value in {
    "perDirectory": True,
    "filename": ".tuicolor",
    "addToGitignore": True,
    "errorLogFile": default_error_log,
}.items():
    if key not in settings:
        settings[key] = value
        settings_changed = True
if settings_changed or not settings_file.exists():
    temporary = settings_file.with_name(f"{settings_file.name}.tmp.{os.getpid()}")
    temporary.write_text(json.dumps(settings, indent=2) + "\n")
    os.replace(temporary, settings_file)

def load_config(path):
    config = json.loads(path.read_text()) if path.exists() else {}
    if not isinstance(config, dict):
        raise SystemExit(f"{path} must contain a JSON object")
    hooks = config.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        raise SystemExit(f"{path}: 'hooks' must be a JSON object")
    return config, hooks


def save_config(path, config):
    temporary = path.with_name(f"{path.name}.tmp.{os.getpid()}")
    temporary.write_text(json.dumps(config, indent=2) + "\n")
    os.replace(temporary, path)


def remove_command(hooks, commands, events=None):
    for event, groups in list(hooks.items()):
        if events is not None and event not in events:
            continue
        if not isinstance(groups, list):
            continue
        for group in groups:
            if isinstance(group, dict) and isinstance(group.get("hooks"), list):
                group["hooks"] = [
                    item
                    for item in group["hooks"]
                    if not isinstance(item, dict) or item.get("command") not in commands
                ]
        hooks[event] = [
            group for group in groups
            if not isinstance(group, dict) or group.get("hooks")
        ]
        if not hooks[event]:
            del hooks[event]


def add_hook(hooks, event, command, status_message):
    groups = hooks.setdefault(event, [])
    if not isinstance(groups, list):
        raise SystemExit(f"hooks.{event} must be an array")
    group = next(
        (item for item in groups if isinstance(item, dict) and not item.get("matcher") and isinstance(item.get("hooks"), list)),
        None,
    )
    if group is None:
        group = {"hooks": []}
        groups.append(group)
    group["hooks"] = [
        item for item in group["hooks"]
        if not isinstance(item, dict) or item.get("command") != command
    ]
    group["hooks"].append(
        {
            "type": "command",
            "command": command,
            "timeout": 5,
            "statusMessage": status_message,
        }
    )


# Keep personal hooks, but move both tuicolors events out of the global config.
global_config, global_hooks = load_config(hooks_file)
remove_command(global_hooks, {command, legacy_command})
save_config(hooks_file, global_config)

# Replace the old IDD start/prompt hooks with the named tuicolors hooks while
# preserving IDD's stop and session-end hooks.
project_config, project_hooks = load_config(project_hooks_file)
remove_command(
    project_hooks,
    {"npm exec -- idd status-hook start", legacy_command},
    events={"SessionStart", "UserPromptSubmit"},
)
add_hook(project_hooks, "SessionStart", project_command, "tuicolor")
add_hook(project_hooks, "UserPromptSubmit", project_command, "tuicolor")
add_hook(project_hooks, "Stop", project_command, "tuicolor")
save_config(project_hooks_file, project_config)
Path(legacy_command).unlink(missing_ok=True)
PY

printf 'Installed tuicolors and Codex hooks.\n'
printf 'Open /hooks in Codex to review and trust the hook.\n'
