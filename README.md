# tuicolors

tuicolors uses a terminal's background and foreground to show the state of
the shell and the apps running from it. The monitor runs independently of
those apps. Ghostty on macOS is the supported terminal.

## Install

Run `./install.sh` with Python 3.10 or newer and put `~/.local/bin` on your
`PATH`. The installer seeds `~/.tuicolors` when that path is available and
creates a private virtual environment for PyYAML.

```sh
tuicolors install zsh
tuicolors install codex
```

Install either integration independently. The zsh integration starts the
monitor in each new interactive Ghostty shell and follows changes of directory.
It reports `working-<command>` when a command starts, `completed-<command>`
after exit status 0, and `error-<command>` after a nonzero exit. The state
uses the command name without its path or arguments. Reload your zsh startup
file to enable it in an open shell. You can also start the monitor manually
with `tuicolors` or `tuicolors run` in the directory you want it to watch.

The Codex integration adds lifecycle hooks. Review the `tuicolor` entries in
Codex's `/hooks` menu. A prompt sets that conversation to `working`. Stop
and Interrupt set it to `completed` and preserve an explicit `blocked` state.
The next prompt clears the block. SessionEnd removes the conversation.

Use `tuicolors uninstall zsh` or `tuicolors uninstall codex` to remove that
integration.

## Configuration

The installer seeds `~/.tuicolors` with these background rules.

```yaml
directory-*:
- app-*:
  - bg-color-working: black
  - bg-color-completed: dark dark gray
  - bg-color-error: dark red
  - state-file: .tuicolors-state
- app-codex:
  - bg-color-blocked: [$bg-color-working, $bg-color-completed]
```

Any directory can have its own `.tuicolors`. Settings cascade from the home
file through parent directories to the current directory. Within a file, more
specific directory patterns override broad patterns. `bg-color-` sets the
background and `font-color-` sets the default text color. Use `bg-color` and
`font-color` to match every state. Within a list, the last
matching rule wins for each channel. Put catchalls before specific exceptions. Each
directory glob matches a path relative to that configuration file. Use `.` for
that directory or `*` for it and its descendants. State files are relative to
the working directory of the app.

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
directory-*:
- app-zsh:
  - bg-color-working*: black
  - bg-color-working-telnet: green
  - bg-color-completed-ls: dark blue
  - bg-color-completed-df: dark green
  - font-color-error*: '#ff6b6b'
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
completion. Codex alternates the base color with yellow when blocked. zsh uses
soft red for errors and alternates the base color with soft red when blocked.

The `color` command defaults omitted `--dir`, `--app`, and `--state` selectors
to `*`. You can use color names, hex, and decimal RGB tuples. Stack modifiers from the left,
such as `dark dark #ff0000` or `.4 * light 2 * #005500`. The `dark` modifier
scales RGB by 0.8 and `light` scales it by 1.2. A comma-separated sequence
repeats, with 500 ms per color unless a duration follows that color.
Quote hex colors beginning with `#` in shell commands and YAML. For example,
use `tuicolor set completed '#050505'` or `bg-color-completed: '#050505'`.
Older color keys are migrated to `bg-color-` and `font-color-` when the configuration is saved.

Define a value with a key such as `red` and use `$red` to read it. A local
directory or app can override the value just like a color rule. Here, Codex
uses a darkened version of `#884444` for every state in `bar`.

```yaml
directory-*:
- app-*:
  - red: '#ff0000'

directory-bar:
- app-*:
  - red: '#884444'
- app-codex:
  - bg-color: dark $red
```

Use `$bg-color-<state>` or `$font-color-<state>` to reuse a color from the same app.
The default Codex blocked rule above uses the final working and completed
colors, including overrides from the current directory or its themes.
Quote references passed on the command line so the shell leaves them intact.

## Themes

The [theme catalog](themes/README.md) includes 20 installable themes derived
from iTerm2 palettes.

A theme is a reusable YAML list. Save a list like this as `sea_foam.yml`.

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
Themes can reference other installed themes and can contain app sections
when used at directory scope.

```yaml
directory-.:
- theme: sea_foam
- font-color-*: red
- app-codex:
  - font-color-blocked: yellow
```

The red rule overrides the theme's text colors. The last rule gives only
blocked Codex sessions yellow text.

Installed themes live in `$XDG_CONFIG_HOME/tuicolors/themes`, which defaults
to `~/.config/tuicolors/themes` when `XDG_CONFIG_HOME` is unset.
Use `tuicolors theme install --replace sea_foam.yml` to replace a theme and
`tuicolors theme uninstall sea_foam` to remove it. References in configuration
files are preserved. A running monitor reloads changes to referenced themes.
If a reload fails, it keeps its last valid colors and records the error in
its runtime `errors.log`.

## Application state

Apps can report any state string:

```sh
tuicolors state --app editor --session window-2 indexing
tuicolors state --app editor --session window-2 --clear
```

With no `--app` or `--session`, the command uses the parent process's name
and ID. A separate state file keeps the state of every app and session:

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

## Tests

```sh
python3 -m venv ./tmp/tuicolors-test
./tmp/tuicolors-test/bin/python -m pip install -r requirements.txt
./tmp/tuicolors-test/bin/python -B -m unittest discover -s test -v
```
