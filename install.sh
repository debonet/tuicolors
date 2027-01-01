#!/bin/sh
set -eu

project_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
stock_dir="$project_dir/modules/default-theme-pack"
visual_dir="$project_dir/theme-packs/visual-styles"
share_dir="$HOME/.local/share/tuicolors"
app_dir="$share_dir/app"
venv_dir="$share_dir/venv"
bin_dir="$HOME/.local/bin"
man_dir="$HOME/.local/share/man"
mode=${1:-}

case "$mode" in
    "")
        install -d -m 755 "$app_dir/bin/tuicolors_apps" "$bin_dir" "$share_dir/themes"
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
# @implements s-q8m3v6
# @implements s-z7n5x4
# @implements s-n6d4yf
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
    cp "$stock_dir/LICENSE" "$app_dir/themes-LICENSE"
    cp "$stock_dir/default" "$share_dir/themes/default"
    rm -f "$share_dir/themes/default.yml"
    visual_target="$app_dir/theme-packs/visual-styles"
    install -d -m 755 "$visual_target"
    for theme_source in "$visual_dir"/[a-z]*; do
        theme_name=${theme_source##*/}
        case "$theme_name" in *.*) continue ;; esac
        [ -f "$theme_source" ] || continue
        install -m 644 "$theme_source" "$visual_target/$theme_name"
        rm -f "$visual_target/$theme_name.yml"
    done
    rm -f "$visual_target/wallpaper_blocked.yml" \
        "$visual_target/wallpaper_error.yml" "$visual_target/style_alert.yml" \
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

"$venv_dir/bin/python" - "$app_dir/bin" "$stock_dir" \
    "$project_dir/theme-packs/coolors-trending" "$visual_dir" <<'PY'
from pathlib import Path
import sys

sys.path.insert(0, sys.argv[1])

from tuicolors_bootstrap import add_module_paths

add_module_paths()

from tuicolors_setup import register_bundled_theme_pack
from tuicolors_theme_history import merge_theme_history, migrate_theme_state
from tuicolors_themes import migrate_coolors_themes

stock, coolors, visual = map(Path, sys.argv[2:])
migrate_theme_state()
register_bundled_theme_pack(stock)
merge_theme_history(migrate_coolors_themes())
for source in (coolors, visual):
    register_bundled_theme_pack(source)
PY

if [ ! -e "$HOME/.tuicolors" ] && [ ! -L "$HOME/.tuicolors" ]; then
    (set -C; cat "$app_dir/modules/cli-and-integrations/src/tuicolors_default" > "$HOME/.tuicolors")
fi

if [ -z "$mode" ]; then
    printf 'Installed tuicolors in %s and registered the bundled themes.\n' "$bin_dir"
    if [ -t 0 ] && [ -t 1 ]; then
        "$bin_dir/tuicolors" setup
    else
        printf '%s\n' 'Run tuicolors setup to choose app support.'
    fi
fi
