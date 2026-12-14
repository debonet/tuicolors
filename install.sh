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

install -d -m 755 "$app_dir" "$bin_dir" "$codex_home" "$claude_home" "$config_dir"
rm -rf "$app_dir/bin"
cp -R "$project_dir/bin" "$app_dir/bin"
cp "$project_dir/requirements.txt" "$app_dir/requirements.txt"
python3 -m venv "$venv_dir"
"$venv_dir/bin/python" -m pip install --disable-pip-version-check -r "$app_dir/requirements.txt"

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
import sys
from pathlib import Path

codex_path, claude_path, binary, settings_path = map(Path, sys.argv[1:])
command = f'"{binary}" hook'
events = {
    "SessionStart": "tuicolor",
    "UserPromptSubmit": "tuicolor",
    "PermissionRequest": "tuicolor",
    "PostToolUse": "tuicolor",
    "Stop": "tuicolor",
    "SessionEnd": "tuicolor",
}

settings = json.loads(settings_path.read_text()) if settings_path.exists() else {}
if not isinstance(settings, dict):
    raise SystemExit(f"{settings_path} must contain a JSON object")
defaults = {
    "perDirectory": True,
    "filename": ".tuicolors",
    "centralizedDirectory": str(Path.home() / ".tuicolors"),
    "addToGitignore": True,
    "errorLogFile": str(Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "tuicolors" / "errors.log"),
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
    for event, name in events.items():
        groups = hooks.setdefault(event, [])
        # Replace only this installer's command, retaining unrelated hooks.
        for group in groups:
            if isinstance(group, dict) and isinstance(group.get("hooks"), list):
                group["hooks"] = [h for h in group["hooks"] if not (isinstance(h, dict) and is_tuicolors_command(h.get("command", "")))]
        groups[:] = [g for g in groups if not isinstance(g, dict) or g.get("hooks")]
        entry = {"type": "command", "command": command, "timeout": 5, "statusMessage": name}
        if claude:
            groups.append({"hooks": [entry]})
        else:
            groups.append({"hooks": [entry]})
    if claude:
        groups = hooks.setdefault("Notification", [])
        for group in groups:
            if isinstance(group, dict) and isinstance(group.get("hooks"), list):
                group["hooks"] = [h for h in group["hooks"] if not (isinstance(h, dict) and is_tuicolors_command(h.get("command", "")))]
        groups[:] = [g for g in groups if not isinstance(g, dict) or g.get("hooks")]
        groups.append({"matcher": "permission_prompt", "hooks": [{"type": "command", "command": command, "timeout": 5}]})
    write(path, data)

def is_tuicolors_command(value):
    return any(name in value for name in ("tuicolors\" hook", "codex-tuicolors-hook", "codex-ghostty-title-color-hook", "set-bg-color-like-title"))

install_hooks(codex_path)
install_hooks(claude_path, claude=True)
PY

printf 'Installed tuicolors. Ensure %s is on PATH.\n' "$bin_dir"
printf 'Review and trust the hooks in Codex /hooks and Claude Code project settings.\n'
