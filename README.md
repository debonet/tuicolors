# tuicolors

tuicolors uses a terminal's background to show the state of the shell and
the apps running from it. The monitor runs independently of those apps.
Ghostty on macOS is the supported terminal.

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

The default `~/.tuicolors` is:

```yaml
directory-*:
- app-*:
  - color-working: black
  - color-completed: dark dark gray
  - color-error: dark red
  - state-file: .tuicolors-state
```

Any directory can have its own `.tuicolors`. Files closer to the current
directory take precedence for equally specific rules. Within a file, more
specific directory and application patterns override broad patterns. Among
matching color rules, the most specific state pattern takes precedence. Each
directory glob matches a path relative to that configuration file. Use `.` for
that directory or `*` for it and its descendants. State files are relative to
the working directory of the app.

Set individual rules from the current directory:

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
  - color-working*: black
  - color-working-telnet: green
  - color-completed-ls: dark blue
  - color-completed-df: dark green
```

An app's preset sets its working, completed, and blocked colors. The default
directory pattern is `*`, so subdirectories inherit the preset and can override
it in their own configuration. Use `--dir .` to scope it to the current
directory.

```sh
tuicolors setcolors codex blue
tuicolors setcolors zsh green
```

Codex uses 10% of the base color for working and 20% for completed. Its
blocked sequence shows working first, then completed. zsh uses 25% for
working and 50% for completed. Its blocked sequence shows completed first,
then 50% red. `setcolor` is an alias for `setcolors`.

Omitted `--dir`, `--app`, and `--state` selectors default to `*`. You can
use color names, hex, and decimal RGB tuples. Stack modifiers from the left,
such as `dark dark #ff0000` or `.4 * light 2 * #005500`. The `dark` modifier
scales RGB by 0.8 and `light` scales it by 1.2. A comma-separated sequence
repeats, with 500 ms per color unless a duration follows that color.
Quote hex colors beginning with `#` in shell commands and YAML. For example,
use `tuicolors color '#050505'` or `color-completed: '#050505'`.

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
