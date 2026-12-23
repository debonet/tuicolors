# tuicolors v3

Each supported terminal can run one detached monitor. It retains the terminal
descriptor and selects background and foreground colors from the effective
configuration and the application states. The terminal monitor can follow
changes of directory from an integrated shell.

## Configuration

Configuration is UTF-8 YAML stored in `.tuicolors`. Apply `~/.tuicolors` if it
exists, then the files from the root down to the working directory. Start a
monitor without changing terminal colors when no configuration applies.
Within a file, apply broad
directory selectors before more specific ones and use document order to break
ties. Within each directory and app body, the last matching entry wins for each
color channel. Put catchalls before exceptions. A more local file can override
a single property while inheriting the others.

```yaml
- include: default
- status(completed): $theme.darker
- status(working): $theme.lighter
- status(error):
    colors:
      bg: 0.8 * red
- state-file: .tuicolors-state
- allow-in-git: false
```

Use `directory(<pattern>)` or `dir(<pattern>)` for a directory scope and
`app(<pattern>)` for an application scope. Both can appear at the top level
or inside the other. Every enclosing selector must match. Match directory
selectors against the working directory relative to the configuration file.
`directory(.)` selects the directory containing the file, and `directory(*)`
includes descendants. A top-level app scope has directory specificity
equivalent to `directory(*)`. App and state selectors match the reported
names with shell globs.

A configuration and its scope bodies can be ordered YAML mappings
or a sequence of one-key entries. Use the sequence form to repeat a key,
such as `theme`. Directives within a scope apply to every app and directory
matched by that scope. Resolve relative state-file paths from the app's
working directory. Existing `directory-<pattern>` and `app-<pattern>`
sections are read and converted to parenthesized selectors on a config edit.

Saving configuration or writing state in a Git worktree adds
`.tuicolors-state` and `.tuicolors-state.lock` to the nearest repository
root's `.gitignore`. A write to a custom state file also ignores that
file and its lock. Config saves always ignore `.tuicolors.lock`. The
top-level `allow-in-git` in `~/.tuicolors` sets the default for project
configs and defaults to false. A project setting overrides it for that
file. Apply the preference on config saves and preserve existing ignore
entries and their order.

`status(pattern)` selects the matching states. Its `colors.bg` and
`colors.font` declarations set the background and foreground independently.
A `colors` mapping outside a status applies to every state. Both channels accept named colors, six-digit
hex, decimal RGB triples, the terminal color `default`, prefix multipliers, and repeating sequences with
optional per-color duration in milliseconds. Named colors from the bundled
catalog match case-insensitively and ignore non-alphanumeric separators. An
exact catalog name takes precedence over a modifier or comma-separated sequence.
Explicit multipliers, frame durations, and YAML lists disambiguate the
expression. Multipliers accumulate and final channels are rounded and
clamped to 0 through 255. `dark` is `0.8 *` and `light` is `1.2 *`.
`opposite_hue` adds half a turn to HSV hue, wrapping at one.
`opposite_saturation` maps HSV saturation to `1-S`.
`opposite_brightness` maps HSV value to `1-V` with hue and saturation
unchanged. Evaluate these modifiers from the color outward, applying and
clamping each adjacent group of RGB multipliers before converting to HSV.
`contrast` compares the resolved color's sRGB relative luminance with
`#808080`. It returns white below that threshold and black at or above it. The
default duration for sequence frames is 500 ms. Each channel keeps its own
frame timing. When the foreground changes, the monitor sends the color sequences
and waits 500 ms for terminal output. Writes to the terminal during that
window cancel the forced repaint. Monitor writes do not count as app output
or start another timer when the colors are identical. If no app output
arrives, the monitor briefly increases and restores the font size through
macOS Automation. The monitor restores the
terminal's default foreground when the active configuration no longer
supplies a font color.

A list entry with an ordinary name stores its YAML value. At directory scope
the value applies to all apps. Inside an app section it applies to matching
apps. Later matching definitions replace earlier ones. A color expression can
use `$name` to read a stored value or `$status(working).colors.bg` and
`$status(working).colors.font` to read another state's effective color. A stored value can contain any YAML
data. When used in a color expression it must itself be a color or sequence.
Resolve references after merging all configuration layers and expanding
themes. A rule inherited from home can refer to values and colors supplied
by a later directory layer.
Modifiers apply to each referenced frame. Sequences keep their existing
durations unless the reference supplies a duration. A missing or circular
reference reports the requested rule and its source where available.

A status rule can sequence the effective colors of named states with
`status(blocked): [$status(working), $status(completed)]`. Both channels
use the referenced states' colors after the full config cascade. A frame
can be followed by a duration in milliseconds and defaults to 500 ms if
the referenced color supplies no duration. A missing working color falls
back to completed for that channel. An unset channel uses the terminal
default. Undefined states and circular references report a configuration
error.

The Codex integration installs this blocked sequence in `~/.tuicolors`,
migrates the previous generated pair in place, and preserves custom
blocked colors.

## Themes

An installed theme is a YAML mapping or a sequence of one-key entries.
`include: name` inserts the installed theme at that position. An include can
also name a YAML file relative to the file containing the include.
`theme: name` remains a legacy spelling for an installed theme reference.
Directory and application scopes can contain color rules, named values,
state-file settings, palette definitions, theme references, and child scopes. A theme's entries
follow the rules of the scope where they expand. A theme can include other
installed themes and can be included multiple times.

A `theme` mapping can contain a human-readable `description` and defines
named variants such as `lighter` and `darker`.
Each variant can contain a `colors` mapping with `bg` and `font` entries.
`status(pattern)` accepts its own `colors` mapping or a reference to a
whole variant, such as `$theme.darker`. A single channel can reference
`$theme.darker.colors.bg` or `$theme.darker.colors.font`. A `colors` directive
outside a status applies to every status in its scope. Directory, app, and
status selectors are optional. Palette fields resolve through the same
directory and app layers as other named values and can be overridden
independently. The built-in `default` theme supplies fallback variants.
Bundled themes supply variants independently of the working and completed
assignments so the user's preference carries across theme switches.

`tuicolors theme install [--replace] <file>` stores the theme in
`$XDG_CONFIG_HOME/tuicolors/themes` or `~/.config/tuicolors/themes`. The
filename stem supplies the name, a lowercase identifier such as `sea_foam`.
`tuicolors theme list` lists installed names. `tuicolors theme uninstall
<name>` removes that theme and leaves existing references in place.

`tuicolors set theme [--dir <pattern>] [--app <pattern>] <name>` saves a
reference to the selected config. The directory pattern defaults
to `*`. With an app pattern, the command replaces that app's section for
the selected directory pattern, including equivalent app-first rules.
Without an app pattern, it removes earlier includes in equivalent directory
scopes, including unscoped includes when the pattern is `*`. The new
include is added at the bottom of the configuration. The command creates
missing sections, validates expansion before
saving, and follows the same atomic write and Git ignore policy as other
settings. The special value `random` chooses from installed themes and
saves and prints the selected name. A later reload uses the saved theme.

Invalid theme rules identify the theme and their source location where
available. Missing themes and cycles report the include chain. A monitor
watches referenced theme files, including nested themes. When an update is
invalid, it reports the error and continues displaying the last valid colors.

## Configuration inspection

`tuicolors describe themes` lists the installed themes and the bundled
default by name and description. Themes without a description display
`No description provided.`

`tuicolors describe theme` shows the effective palette for the current
context. Its name comes from the most recent applicable palette include.
Inline overrides retain that name.

`tuicolors describe theme NAME` prints the installed theme's description and
its YAML settings. A theme may declare its description at the top level or
under `theme`. `tuicolors describe` prints the combined configuration for
the current directory as YAML. It merges compatible settings and preserves
application order wherever selectors overlap.

`tuicolors describe FIELD [FIELD ...]` prints selected values. Prefix a field
with optional `dir(PATH)`, `app(PATTERN)`, and `status(PATTERN)` selectors
separated by dots. Omitted selectors use the current directory, app, and
session status. App and status globs select known app names and configured
status entries. Color fields resolve the effective expressions and retain
frame durations. Inspecting the configuration leaves terminal and app state alone.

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
and give them colors with `status(pattern)` rules. A monitor with the zsh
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

`set`, `setcolors` and its alias, `color`, `statefile`, `allow-in-git`, and `reset`
accept a trailing `in DIRECTORY`. Write the selected existing directory's
`.tuicolors` using the normal validation and Git ignore policy for that
directory. Resolve relative target paths from the command's working
directory and expand `~` to the user's home. Directory patterns in the
resulting configuration are relative to the selected file.
Where supported, `--app` and `--dir` can appear anywhere before the
`--` option terminator, including before the command and after `in DIRECTORY`.

- `tuicolors` and `tuicolors run` start the monitor and return.
- `tuicolors restart` replaces running monitors in the user's runtime
  directory with processes from the current installation. Validate that
  each process owns its terminal and lock before stopping it. Keep the
  original terminal, directory, context, and one monitor per terminal.
- `tuicolor set [--dir GLOB] [--app APP] color COLOR` writes an inline
  palette into the selected app and directory scope. It records the base
  command in the description and sets the darker and lighter backgrounds
  to `dark COLOR` and `light COLOR`. The font for each variant applies
  `contrast` to its background. Existing status assignments
  continue to select the variants.
- `tuicolor set [--dir GLOB] [--app APP] color bg|font [STATE] COLOR`
  applies the integration's channel preset when the state is omitted. With
  a state, it sets that state's rule for the channel. `tuicolor set STATE
  COLOR` sets the background. These `set` commands select Codex in a Codex
  session and zsh otherwise unless `--app` specifies an app.
- `tuicolors color [--dir GLOB] [--app GLOB] [--state GLOB] COLOR` writes
  a background rule to the selected configuration. Selectors default
  to `*`.
- `tuicolors statefile [--dir GLOB] [--app GLOB] PATH` assigns a state file
  to the matching directory and app.
- `tuicolors reset [DIRECTORY]` and `tuicolors reset in DIRECTORY` select
  a config to reset. With no directory, reset uses the current directory. A path
  that resolves to the user's home replaces `~/.tuicolors` with the bundled
  template and defaults for installed app integrations. For any other
  existing directory, it writes an empty `.tuicolors`. Reset replaces the
  file atomically and leaves hooks, themes, and state files intact.
- `tuicolors allow-in-git [true|false]` sets the selected configuration file's
  Git policy. Omitting the argument opts in.
- `tuicolors setcolors [--dir GLOB] APP COLOR` applies the named integration's
  background preset to a directory pattern. The default `*` applies to the
  selected directory and its descendants, and `.` applies to the selected directory.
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
Rules such as `status(working-telnet)` and `status(working*)` can color shell
commands without a dedicated application integration.

The Codex integration takes the session ID and working directory from hook
event JSON. SessionStart supplies the explicit blocked command.
UserPromptSubmit writes working. Stop and Interrupt write completed while
preserving blocked. SessionEnd removes the state entry.

The Codex font preset uses the supplied color for working, 80% for completed,
and alternates working and completed foregrounds for blocked. The zsh font preset
uses the supplied color for working, 80% for completed, soft red for error,
and alternates the supplied color with soft red for blocked.

Legacy flat color settings remain readable. Earlier color keys and references
are converted to structured status colors when saved. V2 runtime lists
are transient and new state writes use only the v3 state file.
