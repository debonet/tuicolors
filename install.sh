#!/bin/sh
set -eu

project_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
share_dir="$HOME/.local/share/tuicolors"
app_dir="$share_dir/app"
venv_dir="$share_dir/venv"
bin_dir="$HOME/.local/bin"
codex_home=${CODEX_HOME:-"$HOME/.codex"}
claude_home="$HOME/.claude"
config_dir="${XDG_CONFIG_HOME:-$HOME/.config}/tuicolors"

install -d -m 755 "$app_dir/bin" "$bin_dir" "$codex_home" "$claude_home" "$config_dir"
python3 -m venv "$venv_dir"
"$venv_dir/bin/python" -m pip install --disable-pip-version-check -r "$project_dir/requirements.txt"
cp -R "$project_dir/bin/." "$app_dir/bin"
cp "$project_dir/requirements.txt" "$app_dir/requirements.txt"

cat > "$bin_dir/tuicolors" <<EOF
#!/bin/sh
exec "$venv_dir/bin/python" "$app_dir/bin/tuicolors" "\$@"
EOF
chmod 755 "$bin_dir/tuicolors"
ln -sf "$bin_dir/tuicolors" "$bin_dir/tuicolor"
rm -f "$bin_dir/codex-tuicolors-hook" "$bin_dir/codex-ghostty-title-color-hook" "$bin_dir/set-bg-color-like-title"

python3 - "$codex_home/hooks.json" "$claude_home/settings.json" "$bin_dir/tuicolors" "$config_dir/config" <<'PY'
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

codex_path, claude_path, binary, settings_path = map(Path, sys.argv[1:])
command = shlex.join((str(binary), "hook"))
events = ("SessionStart", "UserPromptSubmit", "Stop", "Interrupt", "SessionEnd")

settings = json.loads(settings_path.read_text()) if settings_path.exists() else {}
if not isinstance(settings, dict):
    raise SystemExit(f"{settings_path} must contain a JSON object")
defaults = {
    "perDirectory": True,
    "filename": ".tuicolors",
    "centralizedDirectory": str(Path.home() / ".tuicolors"),
    "addToGitignore": True,
}
for key, value in defaults.items():
    settings.setdefault(key, value)
settings_path.parent.mkdir(parents=True, exist_ok=True)
temp_settings = settings_path.with_name(settings_path.name + f".tmp.{os.getpid()}")
temp_settings.write_text(json.dumps(settings, indent=2) + "\n")
os.replace(temp_settings, settings_path)

def read(path):
    if not path.exists():
        return {}
    data = json.loads(path.read_text())
    if not isinstance(data, dict):
        raise SystemExit(f"{path} must contain a JSON object")
    return data

def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp.{os.getpid()}")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    os.replace(tmp, path)

def install_hooks(path, claude=False):
    data = read(path)
    hooks = data.setdefault("hooks", {})
    supported_events = events if not claude or supports_claude_interrupt() else tuple(
        event for event in events if event != "Interrupt"
    )
    for event in (*events, "PermissionRequest", "PostToolUse", "Notification"):
        if event in hooks:
            groups = []
            for group in hooks[event]:
                entries = group["hooks"]
                kept = [entry for entry in entries if not is_tuicolors_command(entry.get("command", ""))]
                if kept or kept == entries:
                    groups.append({**group, "hooks": kept})
            if groups:
                hooks[event] = groups
            else:
                del hooks[event]
        if event in supported_events:
            timeout = 3 if not claude and event in {"Interrupt", "SessionEnd"} else 5
            action = {"type": "command", "command": command, "timeout": timeout, "statusMessage": "tuicolor"}
            hooks.setdefault(event, []).append({"hooks": [action]})
    write(path, data)

def is_tuicolors_command(value):
    try:
        parts = shlex.split(value)
    except ValueError:
        return False
    if not parts:
        return False
    executable = Path(parts[0]).name
    if executable in {"codex-tuicolors-hook", "codex-ghostty-title-color-hook", "set-bg-color-like-title"}:
        return True
    return executable in {"tuicolors", "tuicolor"} and parts[1:2] == ["hook"]


def supports_claude_interrupt():
    try:
        result = subprocess.run(["claude", "--version"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return True
    version = re.match(r"(\d+)\.(\d+)\.(\d+)", result.stdout.strip())
    return version is None or tuple(map(int, version.groups())) >= (2, 1, 335)

install_hooks(codex_path)
install_hooks(claude_path, claude=True)
PY

printf 'Installed tuicolors. Ensure %s is on PATH.\n' "$bin_dir"
printf 'Review and trust the hooks in Codex /hooks and Claude Code project settings.\n'
