#!/bin/sh
set -eu

project_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
share_dir="$HOME/.local/share/tuicolors"
app_dir="$share_dir/app"
venv_dir="$share_dir/venv"
bin_dir="$HOME/.local/bin"

install -d -m 755 "$app_dir/bin" "$bin_dir"
python3 -m venv "$venv_dir"
"$venv_dir/bin/python" -m pip install --disable-pip-version-check -r "$project_dir/requirements.txt"
cp -R "$project_dir/bin/." "$app_dir/bin"
cp "$project_dir/requirements.txt" "$app_dir/requirements.txt"

cat > "$bin_dir/tuicolors" <<EOF
#!/bin/sh
export TUICOLORS_EXECUTABLE="$bin_dir/tuicolors"
exec "$venv_dir/bin/python" "$app_dir/bin/tuicolors" "\$@"
EOF
chmod 755 "$bin_dir/tuicolors"
ln -sf "$bin_dir/tuicolors" "$bin_dir/tuicolor"
if [ ! -e "$HOME/.tuicolors" ] && [ ! -L "$HOME/.tuicolors" ]; then
    (set -C; cat "$app_dir/bin/tuicolors_default.yml" > "$HOME/.tuicolors")
fi

cp "$project_dir/themes/LICENSE" "$app_dir/themes-LICENSE"
installed_themes=$("$bin_dir/tuicolors" theme list)
for theme in "$project_dir"/themes/*.yml; do
    name=${theme##*/}
    name=${name%.yml}
    if ! printf '%s\n' "$installed_themes" | grep -Fxq "$name"; then
        "$bin_dir/tuicolors" theme install "$theme"
    fi
done

printf 'Installed tuicolors in %s and registered the bundled themes. Integrations are available through tuicolors install zsh and tuicolors install codex.\n' "$bin_dir"
