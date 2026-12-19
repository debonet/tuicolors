# tuicolors v3

Each supported terminal can run one detached monitor. It retains the terminal
descriptor and selects background and foreground colors from the effective
configuration and the application states. The terminal monitor can follow
changes of directory from an integrated shell.

## Configuration

Configuration is UTF-8 YAML stored in `.tuicolors`. Apply the default
`~/.tuicolors`, then the files from the root down to the working directory.
Apply the built-in template before the user files. Within a file, apply broad
directory selectors before more specific ones and use document order to break
ties. Within each directory and app body, the last matching entry wins for each
color channel. Put catchalls before exceptions. A more local file can override
a single property while inheriting the others.

```yaml
app(*):
  bg-color-working: black
  bg-color-completed: dark dark gray
  bg-color-error: dark red
  state-file: .tuicolors-state
```

Use `directory(<pattern>)` or `dir(<pattern>)` for a directory scope and
`app(<pattern>)` for an application scope. Both can appear at the top level
or inside the other. Every enclosing selector must match. Match directory
selectors against the working directory relative to the configuration file.
`directory(.)` selects the directory containing the file, and `directory(*)`
includes descendants. A top-level app scope has directory specificity
equivalent to `directory(*)`. App and state selectors match the reported
names with shell globs.

A scope body can be an ordered YAML mapping of directives and child scopes
or a sequence of one-key entries. Use the sequence form to repeat a key,
such as `theme`. Directives within a scope apply to every app and directory
matched by that scope. Resolve relative state-file paths from the app's
working directory. Existing `directory-<pattern>` and `app-<pattern>`
sections are read and converted to parenthesized selectors on a config edit.

Saving configuration in a Git worktree adds `.tuicolors` and `.tuicolors.lock`
to the nearest repository root's `.gitignore`. Existing entries retain their
order and each rule is added once. A top-level `allow-in-git: true` exempts
only the configuration file containing that setting. The exemption is
updated on a configuration save and leaves the lock rule in effect.

`bg-color-<state-pattern>` and `font-color-<state-pattern>` select the background
and default foreground independently. `bg-color` and `font-color` match every
state. Both accept named colors, six-digit
hex, decimal RGB triples, prefix multipliers, and repeating sequences with
optional per-color duration in milliseconds. Multipliers accumulate and final channels are rounded and
clamped to 0 through 255. `dark` is `0.8 *`, `light` is `1.2 *`, and the
default duration for sequence frames is 500 ms. Each channel keeps its own
frame timing. Repainting a frame for a terminal redraw preserves its dwell
time. The monitor restores the terminal's default foreground when the active
configuration no longer supplies a font color.

A list entry with an ordinary name stores its YAML value. At directory scope
the value applies to all apps. Inside an app section it applies to matching
apps. Later matching definitions replace earlier ones. A color expression can
use `$name` to read a stored value, or `$bg-color-<state>` and `$font-color-<state>`
to read another state's effective color. A stored value can contain any YAML
data. When used in a color expression it must itself be a color or sequence.
Resolve references after merging all configuration layers and expanding
themes. A rule inherited from home can refer to values and colors supplied
by a later directory layer.
Modifiers apply to each referenced frame. Sequences keep their existing
durations unless the reference supplies a duration. A missing or circular
reference reports the requested rule and its source where available.

The Codex integration installs default blocked background and foreground
rules in `~/.tuicolors`. Each rule alternates between the effective working
and completed colors for its channel. The installer adds each missing rule
independently. If the working foreground is absent, its reference falls
back to the completed foreground. An absent completed foreground uses
the terminal's default text color.

## Themes

An installed theme is a YAML sequence of one-key entries. A `theme: name`
entry expands the sequence at its position in a directory or application list.
Directory and application scopes can contain color rules, named values,
state-file settings, theme references, and child scopes. A theme's entries
follow the rules of the scope where they expand. A theme can include other
installed themes and can be included multiple times.

`tuicolors theme install [--replace] <file>` stores the sequence in
`$XDG_CONFIG_HOME/tuicolors/themes` or `~/.config/tuicolors/themes`. The
filename stem supplies the name, a lowercase identifier such as `sea_foam`.
`tuicolors theme list` lists installed names. `tuicolors theme uninstall
<name>` removes that theme and leaves existing references in place.

`tuicolors set theme [--dir <pattern>] [--app <pattern>] <name>` saves a
reference to the current directory's config. The directory pattern defaults
to `*`. With an app pattern, the command replaces that app's section for
the selected directory pattern, including equivalent app-first rules.
Without an app pattern, it appends the theme at directory scope. The command
creates missing sections, validates expansion before
saving, and follows the same atomic write and Git ignore policy as other
settings. The special value `random` chooses from installed themes and
saves and prints the selected name. A later reload uses the saved theme.

Invalid theme rules identify the theme and their source location where
available. Missing themes and cycles report the include chain. A monitor
watches referenced theme files, including nested themes. When an update is
invalid, it reports the error and continues displaying the last valid colors.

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
and give them colors with `bg-color-` and `font-color-` patterns. A monitor with the zsh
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
- `tuicolor set [--dir GLOB] [--app APP] color [bg|font] [STATE] COLOR`
  applies the integration's preset when the state is omitted. With a state,
  it sets that state's rule. `tuicolor set STATE COLOR` sets the background.
  The default channel is `bg`. The command selects the current Codex session's
  integration when available and zsh otherwise. A preset updates one channel.
- `tuicolors color [--dir GLOB] [--app GLOB] [--state GLOB] COLOR` writes
  a background rule to the current directory's configuration. Selectors default
  to `*`.
- `tuicolors statefile [--dir GLOB] [--app GLOB] PATH` assigns a state file
  to the matching directory and app.
- `tuicolors allow-in-git [true|false]` sets the current configuration file's
  Git policy. Omitting the argument opts in.
- `tuicolors setcolors [--dir GLOB] APP COLOR` applies the named integration's
  background preset to a directory pattern. The default `*` applies to the current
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
Rules such as `bg-color-working-telnet` and `font-color-working*` can color shell
commands without a dedicated application integration.

The Codex integration takes the session ID and working directory from hook
event JSON. SessionStart supplies the explicit blocked command.
UserPromptSubmit writes working. Stop and Interrupt write completed while
preserving blocked. SessionEnd removes the state entry.

The Codex font preset uses the supplied color for working, 80% for completed,
and alternates working and completed foregrounds for blocked. The zsh font preset
uses the supplied color for working, 80% for completed, soft red for error,
and alternates the supplied color with soft red for blocked.

Legacy v2 flat color settings remain readable as Codex rules. Earlier background
keys are converted to `bg-color-` on the first configuration write. V2 runtime lists
are transient and new state writes use only the v3 state file.
