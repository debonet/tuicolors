#!/bin/sh
set -eu

project_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
share_dir="$HOME/.local/share/tuicolors"
app_dir="$share_dir/app"
venv_dir="$share_dir/venv"
bin_dir="$HOME/.local/bin"
man_dir="$HOME/.local/share/man"
mode=${1:-}

case "$mode" in
    "")
        install -d -m 755 "$app_dir/bin/tuicolors_apps" "$bin_dir"
        install -d -m 755 "$man_dir/man1" "$man_dir/man5"
        ;;
    --npm)
        app_dir="$project_dir"
        venv_dir="$share_dir/npm/venv"
        ;;
    *)
        printf 'Usage: %s\n' "$0" >&2
        exit 2
        ;;
esac

# @implements s-h5q8zb
# @implements s-k2b6dx
# @implements s-u4qh8p
# @implements s-pr7x2g
# @implements s-u8m4y9
# @implements s-b2n9z7
# @implements s-m9j4pz
# @implements s-p4q8mv
# @implements s-t3n7yx
# @implements s-n6d4yf
# @implements s-w7k3pc
# @tested-by #ut-t3f8rx
# @tested-by #ut-s7v4mq
# #im-eab2c463
python3 -m venv "$venv_dir"
"$venv_dir/bin/python" -m pip install --disable-pip-version-check -r "$project_dir/requirements.txt"

if [ -z "$mode" ]; then
    for source in "$project_dir"/modules/*/src; do
        target="$app_dir/${source#"$project_dir"/}"
        install -d -m 755 "$target"
        cp -R "$source/." "$target"
    done
    install -m 644 "$project_dir/bin/tuicolors_bootstrap.py" "$app_dir/bin/tuicolors_bootstrap.py"
    install -m 644 "$project_dir/bin/tuicolors_apps/zsh.zsh" "$app_dir/bin/tuicolors_apps/zsh.zsh"
    install -m 755 "$project_dir/bin/tuicolors" "$app_dir/bin/tuicolors"
    cp "$project_dir/requirements.txt" "$app_dir/requirements.txt"
    for pack in modules/default-theme-pack theme-packs/coolors-trending theme-packs/visual-styles; do
        source="$project_dir/$pack"
        target="$app_dir/$pack"
        install -d -m 755 "$target"
        for theme_source in "$source"/[a-z]*; do
            theme_name=${theme_source##*/}
            case "$theme_name" in *.*) continue ;; esac
            [ -f "$theme_source" ] || continue
            install -m 644 "$theme_source" "$target/$theme_name"
            rm -f "$target/$theme_name.yml"
        done
    done
    install -m 644 "$project_dir/modules/default-theme-pack/LICENSE" \
        "$app_dir/modules/default-theme-pack/LICENSE"

    visual_target="$app_dir/theme-packs/visual-styles"
    rm -f "$visual_target/wallpaper_blocked" "$visual_target/wallpaper_blocked.yml" \
        "$visual_target/wallpaper_error" "$visual_target/wallpaper_error.yml" \
        "$visual_target/style_alert" "$visual_target/style_alert.yml" \
        "$visual_target/wallpapers/wallpaper_blocked/blocked.png" \
        "$visual_target/wallpapers/wallpaper_error/error.png"
    rm -f "$app_dir/bin/tuicolors_default_palette.yml"
    rm -f "$app_dir/modules/cli-and-integrations/src/tuicolors_default.yml" \
        "$app_dir/modules/configuration-and-color-rules/src/tuicolors_named_colors.yml" \
        "$app_dir/modules/configuration-and-color-rules/src/tuicolors_coolors_renames.yml"
    install -m 644 "$project_dir/man/man1/tuicolors.1" "$man_dir/man1/tuicolors.1"
    install -m 644 "$project_dir/man/man5/tuicolors.5" "$man_dir/man5/tuicolors.5"

    cat > "$bin_dir/tuicolors" <<EOF
#!/bin/sh
export TUICOLORS_EXECUTABLE="$bin_dir/tuicolors"
exec "$venv_dir/bin/python" "$app_dir/bin/tuicolors" "\$@"
EOF
    chmod 755 "$bin_dir/tuicolors"
    ln -sf "$bin_dir/tuicolors" "$bin_dir/tuicolor"
fi

"$venv_dir/bin/python" - "$app_dir/bin" <<'PY'
from pathlib import Path
import sys

sys.path.insert(0, sys.argv[1])

from tuicolors_bootstrap import add_module_paths

add_module_paths()

from tuicolors_setup import initialize_home_config
from tuicolors_theme_history import merge_theme_history, migrate_theme_state
from tuicolors_themes import migrate_coolors_themes

migrate_theme_state()
merge_theme_history(migrate_coolors_themes())
initialize_home_config(Path.home())
PY

if [ -z "$mode" ]; then
    printf 'Installed tuicolors in %s. Bundled themes are available.\n' "$bin_dir"
    if [ -t 0 ] && [ -t 1 ]; then
        "$bin_dir/tuicolors" setup
    else
        printf '%s\n' 'Run tuicolors setup to choose app support.'
    fi
fi
