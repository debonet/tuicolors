# tuicolors

tuicolors uses a terminal's background and foreground to show the state of
the shell and the apps running from it. The monitor runs independently of
those apps. Ghostty on macOS is the supported terminal.

## Install and start

### From an npm tarball

Build and install the package from a checkout with npm and Python 3.10 or newer.

```sh
mkdir -p ./tmp
npm pack --pack-destination ./tmp
npm install --global ./tmp/tuicolors-3.0.0.tgz
tuicolors theme list
```

npm provides both `tuicolors` and `tuicolor` on its global executable path.
The first run sets up a private Python environment and registers the bundled
themes. Use the integration commands below to register hooks for this installation.
To remove the npm installation, uninstall the integrations you enabled and
run `npm uninstall --global tuicolors`.

### From a checkout

Run the installer from a tuicolors checkout with Python 3.10 or newer.

```sh
./install.sh
export PATH="$HOME/.local/bin:$PATH"
tuicolors theme list
```

Add the PATH line to your shell startup file if needed. The installer adds
`tuicolors` and its `tuicolor` alias to `~/.local/bin`, creates a private
Python environment, seeds `~/.tuicolors` if absent, and registers the bundled
themes. Run the same script to upgrade. It preserves existing config and
installed themes. Open a new Ghostty terminal to start the updated monitor.

### App integrations

Enable whichever of the built-in integrations you use.

```sh
tuicolors install zsh
tuicolors install codex
```

The zsh integration adds an entry to `$ZDOTDIR/.zshrc` or `~/.zshrc`. It starts
the monitor in each new interactive Ghostty shell and follows directory changes.
It reports `working-<command>` when a command starts, `completed-<command>`
after exit status 0, and `error-<command>` after a nonzero exit. The state
uses the command name without its path or arguments. Open a new shell or
source your startup file to enable the integration. Without the zsh
integration, run `tuicolors` or `tuicolors run` from the directory you want
the monitor to watch. The command starts one monitor per terminal and returns.

The Codex integration adds lifecycle hooks to `$CODEX_HOME/hooks.json` or
`~/.codex/hooks.json` and sets default blocked color rules in
`~/.tuicolors`. Review and enable the `tuicolor` entries in Codex's
`/hooks` menu. A prompt sets that conversation to `working`. Stop and
Interrupt set it to `completed` and preserve an explicit `blocked` state.
The next prompt clears the block. SessionEnd removes the state entry.

Use `tuicolors uninstall zsh` or `tuicolors uninstall codex` to remove that
integration. Open a new shell after uninstalling the zsh startup entry.

## Command reference

| Command | Effect |
| --- | --- |
| `tuicolors [run]` | Starts the monitor in the current terminal. |
| `tuicolors set [--dir GLOB] [--app APP] color [bg\|font] COLOR` | Applies an app's preset for one channel. |
| `tuicolors set [--dir GLOB] [--app APP] STATE COLOR` | Sets one background rule. |
| `tuicolors set [--dir GLOB] [--app APP] color bg\|font STATE COLOR` | Sets one rule for the chosen channel. |
| `tuicolors setcolors [--dir GLOB] APP COLOR` | Applies a named app's background preset. `setcolor` is an alias. |
| `tuicolors color [--dir GLOB] [--app GLOB] [--state GLOB] COLOR` | Sets a background rule. All selectors default to `*`. |
| `tuicolors statefile [--dir GLOB] [--app GLOB] PATH` | Sets the relative state file for matching apps and directories. Both selectors default to `*`. |
| `tuicolors state [--app APP] [--session ID] STATE` | Reports a state for one session. Replace `STATE` with `--clear` to remove it. |
| `tuicolors install APP` / `tuicolors uninstall APP` | Adds or removes an app integration. |
| `tuicolors theme list` | Lists installed themes. |
| `tuicolors theme install [--replace] FILE` | Registers a theme under its filename stem. |
| `tuicolors theme uninstall NAME` | Removes an installed theme. |
| `tuicolors set theme [--dir GLOB] [--app GLOB] NAME` | Replaces the selected app section with a theme reference when `--app` is present. Otherwise appends the theme at directory scope. `random` selects an installed name. |
| `tuicolors allow-in-git [true\|false]` | Sets whether Git can track the current directory's config. The default argument is `true`. |

Run config commands from the directory whose `.tuicolors` you want to edit.
Run `tuicolors COMMAND --help` for command options.

## Configuration

The installer seeds `~/.tuicolors` with these background rules.

```yaml
app(*):
  bg-color-working: black
  bg-color-completed: dark dark gray
  bg-color-error: dark red
  state-file: .tuicolors-state
```

Any directory can have its own `.tuicolors`. Settings cascade from the home
file through parent directories to the current directory. Within a file, more
specific top-level directory patterns override broad patterns. `bg-color-` sets the
background and `font-color-` sets the default text color. Use `bg-color` and
`font-color` to match every state. Within a scope body, the last matching rule
wins for each channel. Put catchalls before specific exceptions. Each
directory glob matches a path relative to that configuration file. Use `.` for
that directory or `*` for it and its descendants. State files are relative to
the working directory of the app.

Use `directory(pattern)` or `dir(pattern)` to scope rules by directory, and
`app(pattern)` to scope them by app. Either scope can contain directives and
sections for the other scope. Every enclosing selector must match.

```yaml
dir(services/*):
  app(codex):
    bg-color-working: dark blue
  bg-color-error: dark red

app(zsh):
  dir(projects/*):
    font-color-error*: yellow
```

Use a mapping for unique directives or a sequence of one-key entries when
repeating a directive such as `theme`. In YAML, put a space after the colon
before a value. Config edits convert older
`directory-*` and `app-*` keys to the parenthesized form.

Use `set` to apply an app preset or set one state color. Omitting the channel
selects the background. The command selects Codex in a Codex session and zsh
in the shell. Use `--app` to choose explicitly.

```sh
tuicolor set color blue
tuicolor set color bg blue
tuicolor set color font white
tuicolor set working dark blue
tuicolor set color bg completed black
tuicolor set color font working yellow
```

The `color` and `setcolors` commands also write background rules.

```sh
tuicolors color --app codex --state blocked 'dark red, 800, dark dark gray'
tuicolors color --dir 'services/*' --app zsh --state error '#550011'
tuicolors statefile --app codex .codex-colors-state
```

zsh can color ordinary commands through its own state rules. For example,
`working*` covers other commands when `working-telnet` has a specific rule.

```yaml
app(zsh):
  bg-color-working*: black
  bg-color-working-telnet: green
  bg-color-completed-ls: dark blue
  bg-color-completed-df: dark green
  font-color-error*: '#ff6b6b'
```

An app's preset sets its working, completed, and blocked colors. The default
directory pattern is `*`, so subdirectories inherit the preset and can override
it in their own configuration. Use `--dir .` to scope it to the current
directory.

```sh
tuicolors setcolors codex blue
tuicolors setcolors zsh green
```

For backgrounds, Codex uses 10% of the base color for working and 20% for
completed. Its blocked sequence shows working first, then completed. zsh uses
25% for working and 50% for completed. Its blocked sequence shows completed
first, then 50% red. `setcolor` is an alias for `setcolors`.

For fonts, both apps use the base color while working and 80% of it after
completion. Codex alternates its working and completed colors when blocked. zsh uses
soft red for errors and alternates the base color with soft red when blocked.

You can use color names, hex, and decimal RGB tuples. Stack modifiers from
the left, such as `dark dark #ff0000` or `.4 * light 2 * #005500`. The `dark`
modifier scales RGB by 0.8 and `light` scales it by 1.2. A comma-separated
sequence or YAML list repeats, with 500 ms per frame unless a duration in
milliseconds follows the color. For example, `[blue, 1000, white, 250]`
shows blue for one second and white for a quarter second. A single color
stays steady. Presets take one base color.
Quote hex colors beginning with `#` in shell commands and YAML. For example,
use `tuicolor set completed '#050505'` or `bg-color-completed: '#050505'`.
Older color keys are migrated to `bg-color-` and `font-color-` when the configuration is saved.

Define a value with a key such as `red` and use `$red` to read it. A local
directory or app can override the value just like a color rule. Here, Codex
uses a darkened version of `#884444` for every state in `bar`.

```yaml
app(*):
  red: '#ff0000'

directory(bar):
  red: '#884444'
  app(codex):
    bg-color: dark $red
```

Use `$bg-color-<state>` or `$font-color-<state>` to reuse a color from the same
app. References use the final matching values after theme and directory
overrides. A reference to a sequence keeps its timing unless you supply a
duration after the reference. Quote references on the command line so the
shell leaves them intact.

## Themes

The [theme catalog](themes/README.md) includes 20 installable themes derived
from iTerm2 palettes. Choose a bundled theme by name or let tuicolors pick one.

```sh
tuicolors set theme --app codex one_half_dark
tuicolors set theme --app codex random
```

With `--app`, `set theme` replaces the selected app section with just the
theme reference. For example, selecting `one_half_dark` for Codex with the
default directory selector saves this section in `.tuicolors`.

```yaml
directory(*):
- app(codex):
  - theme: one_half_dark
```

To customize the theme afterward, add rules below its reference. To stop
applying the theme, remove its `theme:` entry. With no `--app`, the command
appends the theme at directory scope, so several themes can be layered.

`tuicolors install codex` adds each missing default below to `~/.tuicolors`.
The references use the active theme's working and completed colors. If no
foreground is set for either state, blocked keeps the terminal's default
text color.

```yaml
app(codex):
- bg-color-blocked:
  - $bg-color-working
  - $bg-color-completed
- font-color-blocked:
  - $font-color-working
  - $font-color-completed
```

### Write a theme

A theme is a reusable YAML list. Save a list like this as `sea_foam.yml`.
Use a filename stem that starts with a lowercase letter and contains only
lowercase letters, digits, and underscores.

```yaml
- bg-color-working: dark teal
- bg-color-completed: teal
- font-color-working: white
- font-color-blocked: yellow
```

```sh
tuicolors theme install sea_foam.yml
tuicolors theme list
tuicolors set theme --dir . --app codex sea_foam
tuicolors set theme random
```

Use `random` to pick an installed theme. The command prints the name and
saves it in `.tuicolors`.

With no `--dir`, the theme also applies to descendants. With no `--app`, it
expands at directory scope, where direct color rules apply to all apps.
Themes can reference other installed themes and can contain child
directory or app scopes that are valid at the point of inclusion. Save the
following as `sea_foam_alert.yml` to extend the installed `sea_foam` theme.

```yaml
- theme: sea_foam
- font-color-blocked: [white, 600, yellow, 400]
```

```yaml
directory(.):
- theme: sea_foam
- font-color-*: red
- app(codex):
  - font-color-blocked: yellow
```

The red rule overrides the theme's text colors. The last rule gives only
blocked Codex sessions yellow text.

Installed themes live in `$XDG_CONFIG_HOME/tuicolors/themes`, which defaults
to `~/.config/tuicolors/themes` when `XDG_CONFIG_HOME` is unset.
Use `tuicolors theme install --replace sea_foam.yml` to replace a theme and
`tuicolors theme uninstall sea_foam` to remove it. Remove or replace any
references to a theme you uninstall. A running monitor reloads changes to
referenced themes, including nested ones. If a reload fails, it keeps its
last valid colors and logs the error to
`$XDG_RUNTIME_DIR/tuicolors/errors.log` or `~/.cache/tuicolors/errors.log`.

## Application state

Report any nonempty state string with `tuicolors state`. Use the same app and
session ID throughout the session.

```sh
tuicolors state --app editor --session window-2 indexing
tuicolors state --app editor --session window-2 completed
tuicolors state --app editor --session window-2 --clear
```

Omit `--app` to use the parent process's name or `--session` to use its PID.
The default state file is `.tuicolors-state` in the app's working directory.
Use `tuicolors statefile` or the `state-file` directive to set a different
relative path. The file records each app's sessions.

```yaml
states:
- editor:
  - window-2: indexing
- zsh:
  - '4021': working-telnet
```

When available, the monitor uses the app running in the foreground of the
shell. For shared state, blocked and error states take precedence, followed
by custom states, app working, shell working, and completed. A zsh state
without a command-specific match falls back to its plain working, completed,
or error color.

When tuicolors saves configuration inside a Git worktree, it adds `.tuicolors`
and `.tuicolors.lock` to the repository root's `.gitignore`. To share one
configuration, run `tuicolors allow-in-git` in its directory. This sets
`allow-in-git: true` at the top level of the file and adds a Git exception for
that file. Use `tuicolors allow-in-git false` to restore the default. The lock
remains ignored. A v2 flat color configuration is read as Codex-specific rules
and converted on the first configuration edit.

## Extend app support

### Report states from an app or wrapper

Any app can use the state command. For example, add these rules to
`.tuicolors` for a tool that reports `building` and `completed`.

```yaml
app(builder):
  bg-color-building: dark blue
  bg-color-completed: dark green
```

Have the tool or its wrapper run the following commands at the corresponding
lifecycle events. Use a stable, unique ID for each concurrent instance and
run the commands from that app's working directory.

```sh
tuicolors state --app builder --session build-42 building
tuicolors state --app builder --session build-42 completed
tuicolors state --app builder --session build-42 --clear
```

For ordinary shell commands, the zsh integration already reports
command-specific states. Add rules such as `bg-color-working-telnet` under
`app(zsh)` to color commands that have no lifecycle hooks of their own.

### Add an installable integration

1. Add an importable Python module such as `bin/tuicolors_apps/builder.py`.
   The CLI discovers modules in that package by filename.
2. Implement `configure(executable, *, install)`. When `install` is true,
   register the lifecycle actions the app needs. Otherwise remove the entries
   your module owns. Preserve the app's other config and make repeated
   installation safe. Use the `TUICOLORS_EXECUTABLE` environment variable
   when present to point hooks at the installed wrapper, with `executable`
   as the fallback.
3. Register commands that call `tuicolors state`, or implement a `hook()`
   function and register `tuicolors hook builder`. The CLI passes the
   app's hook input through standard input. A Python hook can use
   `set_state(directory, app, session, state)` from `tuicolors_state`.
   Pass `None` for the state on session exit to clear it.
4. Optionally define `color_preset(color, *, channel="bg")` to return a mapping
   from state patterns to color expressions for the requested channel.
   Define `in_session()` if the CLI should select your integration for
   `tuicolors set` when `--app` is omitted.

Use the [zsh module](bin/tuicolors_apps/zsh.py) as an example of managing
a startup entry and the [Codex module](bin/tuicolors_apps/codex.py) as an
example of installing app hooks, reading their input, and defining a preset.
Run the installer again to copy the new module. Then use `tuicolors install
builder` to enable it and `tuicolors uninstall builder` to remove its hooks.

## Tests

```sh
python3 -m venv ./tmp/tuicolors-test
./tmp/tuicolors-test/bin/python -m pip install -r requirements.txt
./tmp/tuicolors-test/bin/python -B -m unittest discover -s test -v
```
