# tuicolors v3

Each supported terminal can run one detached monitor. It retains the terminal
descriptor and selects backgrounds from the effective configuration and the
application states. The terminal monitor can follow changes of directory
from an integrated shell.

## Configuration

Configuration is UTF-8 YAML stored in `.tuicolors`. Apply the default
`~/.tuicolors`, then the files from the root down to the working directory.
Use the built-in template when the home file is absent. Within each layer,
apply broad directory and app selectors before specific ones and use document
order to break ties. A more local file may override a single property while
inheriting the others. Among matching state selectors, exact names win over
globs and globs with more literal characters win over broader globs. Directory,
application, and document precedence break state-specificity ties.

```yaml
directory-*:
- app-*:
  - color-working: black
  - color-completed: dark dark gray
  - color-error: dark red
  - state-file: .tuicolors-state
```

Match the canonical working directory relative to the file. `directory-.`
means the directory containing the file, and `directory-*` includes
descendants. App and state selectors match the reported names with shell
globs. Resolve relative state-file paths from the app's working directory.

Saving configuration in a Git worktree adds `.tuicolors` and `.tuicolors.lock`
to the nearest repository root's `.gitignore`. Existing entries retain their
order and each rule is added once. A top-level `allow-in-git: true` exempts
only the configuration file containing that setting. The exemption is
updated on a configuration save and leaves the lock rule in effect.

Color definitions accept named colors, six-digit hex, decimal RGB triples,
prefix multipliers, and repeating sequences with optional per-color duration
in milliseconds. Multipliers accumulate and final channels are rounded and
clamped to 0 through 255. `dark` is `0.8 *`, `light` is `1.2 *`, and the
default duration for sequence frames is 500 ms. Repainting a frame for a
terminal redraw preserves its dwell time.

## Session state

State lives separately from configuration. Writers serialize read-modify-write
updates using a lock and replace the YAML atomically.

```yaml
states:
- zsh:
  - '4021': working-telnet
- codex:
  - example-session: working
```

Each entry records an app name, a session ID, and a state string. Session IDs
only need to be unique within an app's file. Apps can report custom states
and give them colors with `colordef` patterns. A monitor with the zsh
integration has access to its shell PID and the foreground command name.
It uses the foreground app's reported state when available and the current
shell's own zsh state. When a shell wrapper obscures the foreground app,
the monitor follows the app it observed reporting activity until the shell
starts another command or returns to its prompt. Across applicable candidates,
priority is blocked, error, custom states, app working, shell working, then
completed. The most recently updated session takes precedence within the same
priority. With no entries, the monitor displays completed. A command-specific
zsh state with no matching rule uses the corresponding plain state color.

## Commands and integrations

- `tuicolors` and `tuicolors run` start the monitor and return.
- `tuicolors color [--dir GLOB] [--app GLOB] [--state GLOB] COLOR` writes
  a color rule to the current directory's configuration. Selectors default
  to `*`.
- `tuicolors statefile [--dir GLOB] [--app GLOB] PATH` assigns a state file
  to the matching directory and app.
- `tuicolors allow-in-git [true|false]` sets the current configuration file's
  Git policy. Omitting the argument opts in.
- `tuicolors setcolors [--dir GLOB] APP COLOR` applies the named integration's
  preset to a directory pattern. The default `*` applies to the current
  directory and its descendants, and `.` applies to the current directory.
  A preset writes all of its state colors in one update. `setcolor` is an
  alias. Codex uses 10% of the base color for working and 20% for completed.
  Its blocked sequence is working then completed. zsh uses 25% for working
  and 50% for completed. Its blocked sequence is completed then half red.
- `tuicolors state [--app APP] [--session ID] STATE` sets a session state.
  The app and ID default to the parent process's command name and PID.
  `--clear` removes the session's entry.
- `tuicolors install APP` and `tuicolors uninstall APP` manage only that
  app's integration. Base installation prepares the CLI and initializes the
  home template when absent.

The zsh integration starts the terminal monitor from interactive shell
startup. It publishes working directory changes and reports `working-<command>`
before a command, `completed-<command>` on zero exit, and `error-<command>` on
nonzero exit. These states take the command name from zsh's execution event.
Rules such as `color-working-telnet` and `color-working*` can color shell
commands without a dedicated application integration.

The Codex integration takes the session ID and working directory from hook
event JSON. SessionStart supplies the explicit blocked command.
UserPromptSubmit writes working. Stop and Interrupt write completed while
preserving blocked. SessionEnd removes the state entry.

Legacy v2 flat color settings remain readable as Codex rules. On the first
configuration write they are converted to v3 configuration. V2 runtime lists
are transient and new state writes use only the v3 state file.
