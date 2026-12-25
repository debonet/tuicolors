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
        install -d -m 755 "$app_dir/bin" "$bin_dir" "$share_dir/themes"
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
python3 -m venv "$venv_dir"
"$venv_dir/bin/python" -m pip install --disable-pip-version-check -r "$project_dir/requirements.txt"

if [ -z "$mode" ]; then
    cp -R "$project_dir/bin/." "$app_dir/bin"
    cp "$project_dir/requirements.txt" "$app_dir/requirements.txt"
    cp "$project_dir/themes/LICENSE" "$app_dir/themes-LICENSE"
    cp "$project_dir/themes/default.yml" "$share_dir/themes/default.yml"
    rm -f "$app_dir/bin/tuicolors_default_palette.yml"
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

if [ ! -e "$HOME/.tuicolors" ] && [ ! -L "$HOME/.tuicolors" ]; then
    (set -C; cat "$app_dir/bin/tuicolors_default.yml" > "$HOME/.tuicolors")
fi

installed_themes=$("$venv_dir/bin/python" "$app_dir/bin/tuicolors" theme list)
for theme in "$project_dir"/themes/*.yml; do
    name=${theme##*/}
    name=${name%.yml}
    [ "$name" = default ] && continue
    if ! printf '%s\n' "$installed_themes" | grep -Fxq "$name"; then
        "$venv_dir/bin/python" "$app_dir/bin/tuicolors" theme install "$theme"
    fi
done

if [ -z "$mode" ]; then
    printf 'Installed tuicolors in %s and registered the bundled themes. Integrations are available through tuicolors install zsh and tuicolors install codex.\n' "$bin_dir"
fi
