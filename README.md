# tuicolors

tuicolors uses a terminal's background and foreground to show the state of
the shell and the apps running from it. The monitor runs independently of
those apps. Ghostty on macOS is the supported terminal.

## Install and start

### Homebrew

Install Tuicolors and choose which detected apps to configure.

```sh
brew tap debonet/tap
brew trust --command debonet/tap/install-tuicolors
brew install-tuicolors
```

Use `brew install debonet/tap/tuicolors` for a package-only install. Run
`tuicolors setup` afterward to initialize a missing home configuration and
choose app support. Bundled themes are available as soon as the package is
installed. Upgrade with `brew upgrade tuicolors`.

### From an existing npm checkout workflow

Build and install the package from a checkout with npm and Python 3.10 or newer.

```sh
mkdir -p ./tmp
npm pack --pack-destination ./tmp
npm install --global ./tmp/tuicolors-5.0.2.tgz
tuicolors theme list
```

npm provides both `tuicolors` and `tuicolor` on its global executable path.
The first run sets up a private Python environment and creates a home
configuration if absent. Bundled themes are read from the npm package. Use
the integration commands below to register hooks for this installation.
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
Python environment, stores the bundled packs with the installation, and seeds
`~/.tuicolors` if absent. Run the same script to upgrade.
When run in a terminal, the installer also offers app setup.
Run `tuicolors restart` afterward
to load the updated code in all running Ghostty monitors.

### App integrations

Run `tuicolors setup` to check for Codex, Claude Code, zsh, tcsh, Bash, and
fish. It uses the installed commands, your login shell, and configuration
locations such as `~/.codex`, `~/.claude`, `~/.zshrc`, and `~/.tcshrc`.

```text
Install app support for [A]ll / [s]elected / [n]one
```

Choose **A** to enable every detected integration, **S** to answer
**Y** or **n** for each one, or **N** to leave app settings alone.
Unattended setup skips app support. You can also enable an integration
directly.

```sh
tuicolors install zsh
tuicolors install codex
```

The `bash`, `fish`, and `tcsh` integrations also start the monitor in new
interactive Ghostty shells and report command starts and outcomes. Open a
new shell after installation.

The zsh integration adds an entry to `$ZDOTDIR/.zshrc` or `~/.zshrc`. It starts
the monitor in each new interactive Ghostty shell and follows directory changes.
It reports `working-<command>` when a command starts, `completed-<command>`
after exit status 0, and `error-<command>` after a nonzero exit. The state
uses the command name without its path or arguments. Open a new shell or
source your startup file to enable the integration. Without the zsh
integration, run `tuicolors` or `tuicolors run` from the directory you want
the monitor to watch. The command starts one monitor per terminal and returns.

The Codex integration adds lifecycle hooks to `$CODEX_HOME/hooks.json` or
`~/.codex/hooks.json` and adds `include: app(codex)` to `~/.tuicolors`.
Review and enable the `tuicolor` entries in Codex's
`/hooks` menu. A prompt sets that conversation to `working`. Stop and
Interrupt set it to `completed` and preserve an explicit `blocked` state.
The next prompt clears the block. SessionEnd removes the state entry.

The `claude` integration registers user hooks in `~/.claude/settings.json`
or under `$CLAUDE_CONFIG_DIR`. Claude Code reports work, permission waiting,
completion, and session exit through those hooks.

Use `tuicolors uninstall APP` to remove one integration. Open a new shell
after changing shell integrations.

## Command reference

Run `tuicolors --help` to list commands, `tuicolors set --help` for syntax,
or `tuicolors theme install --help` for nested commands. The installers
provide `man 1 tuicolors` for the CLI and `man 5 tuicolors` for configuration.
If your manual search path omits `~/.local/share/man` after a checkout
install, use `man -M "$HOME/.local/share/man" 1 tuicolors`.

| Command | Effect |
| --- | --- |
| `tuicolors [run]` | Starts the monitor in the current terminal. |
| `tuicolors -v` or `tuicolors --version` | Prints the running release version. |
| `tuicolors restart` | Restarts the running monitors on their existing terminals using this installation. |
| `tuicolors set FIELD VALUE` | Writes a named value or scoped field such as `app(codex).state(working).colors.bg`. |
| `tuicolors set color COLOR` | Builds an inline palette for both channels from one base color. |
| `tuicolors set color bg\|font COLOR` | Applies the detected app or shell's preset for one channel. |
| `tuicolors set STATE COLOR` | Sets a background for a built-in state, shell command state, or state glob. |
| `tuicolors set color bg\|font STATE COLOR` | Sets one rule for the chosen channel. |
| `tuicolors color [--state GLOB] COLOR` | Sets a background rule. The state selector defaults to `*`. |
| `tuicolors statefile PATH` | Sets the relative state file. Use a scoped field path for an explicit app or directory. |
| `tuicolors set 'state.app(APP).session(ID)' STATE REASON` | Reports a state and reason for one session. Use `session()` for the parent PID. |
| `tuicolors state [--app APP] [--session ID] [--pid PID] STATE REASON` | Reports the same session state using separate selectors. |
| `tuicolors clear FIELD` | Removes a locally stored configuration field or an exact session state. |
| `tuicolors setup` | Prepares home defaults and offers to enable detected app integrations. |
| `tuicolors install APP` / `tuicolors uninstall APP` | Adds or removes an app integration. |
| `tuicolors theme list` | Lists bundled and personal themes. |
| `tuicolors theme install [--replace] FILE` | Installs one personal YAML theme under its filename stem. |
| `tuicolors theme install [--replace] DIRECTORY` | Installs a local pack into the personal theme registry. |
| `tuicolors theme uninstall NAME` | Removes a personal theme. |
| `tuicolors shader install FILE [--replace]` | Registers one named `.glsl` extension for shader settings. |
| `tuicolors shader list` | Lists the installed shader extensions. |
| `tuicolors shader uninstall NAME` | Removes an extension by name. |
| `tuicolors set THEME-FIELD NAME` | Applies a theme to `theme` or a scoped field such as `app(codex).theme`. `random` selects an installed name. |
| `tuicolors add THEME-FIELD NAME` | Appends a named theme to the selected scope's theme stack. |
| `tuicolors pick THEME-FIELD [PATTERN]` | Opens an interactive list of matching installed themes with lighter and darker previews. |
| `tuicolors describe [FIELD ...]` | Shows the combined configuration or selected effective values. |
| `tuicolors describe themes` | Lists theme names and descriptions, including the bundled default. |
| `tuicolors describe theme NAME` | Shows an installed theme's description and YAML settings. |
| `tuicolors find themes PATTERN` | Searches theme names, descriptions, and settings. |
| `tuicolors reset [DIRECTORY]` | Restores home defaults or empties the selected directory's config. Defaults to the current directory. |
| `tuicolors allow-in-git [true\|false]` | Sets whether Git can track the selected config. The default argument is `true`. |

Config edits default to the current directory. Append `in DIRECTORY` to
`set`, `add`, `clear`, `pick theme`, `color`, `statefile`, `reset`, or `allow-in-git`
to select another directory. Quote paths with spaces. Supply scope in the field
path, in `dir(pattern).app(pattern).state(pattern)` order. Directory patterns
are relative to the configuration file. Omitted directory and state patterns
are `*`. An omitted app is the calling app, or `*` when called from a shell.

```sh
tuicolors set 'app(codex).colors' '$theme.lighter'
tuicolors set 'dir(projects/*).app(*).colors.bg' blue in ~/
tuicolors set 'state(foo).colors' '$theme.lighter'
tuicolors clear 'app(codex).cursor.colors'
tuicolors set theme random in ~/
tuicolors set 'dir(.).app(codex).state(working).colors.bg' 'dark blue' in "../Other Project"
```

For configuration, `clear` uses the same scope as `set`. It removes the
field from the selected file so matching defaults can apply again. When
`cursor` or `selection` points to a theme variant, clear its `colors` field
to remove the reference as a pair.

Use `tuicolors reset in ~/` or `tuicolors reset ~/` to rebuild your home
config from the bundled template and restore defaults from installed app integrations. A reset in
another directory leaves a versioned `.tuicolors` with no rules, so it inherits its colors again.
Reset changes only the selected configuration file. Installed themes,
app hooks, and session state stay in place.

## Configuration

The installer seeds `~/.tuicolors` with a version header and ordered rules.

```yaml
version: 5.0.2
rules:
  - include: theme(default)
  - dir(*):
      app(*):
        state(completed*): $theme.darker
        state(working*): $theme.lighter
        state(error*):
          colors:
            bg: dark red
        state(*):
          state-file: .tuicolors-state
  - allow-in-git: false
```

The wildcards keep the same colors through interaction and idle states unless
a later matching rule overrides them.

Tuicolors checks the file's major version on each read. Upgrading older
configuration adds the header and renames `status(...)` rules and references
to `state(...)`. A newer major version or an unsupported migration produces
an error and leaves the file intact.
Open a fresh shell after upgrading to load hooks that report command excerpts.
Already-open zsh shells with v4 hooks report the command name as the reason.

Any directory can have its own `.tuicolors`. Settings cascade from the home
file through parent directories to the current directory. If no config file
exists, the monitor leaves the terminal's colors as they are. Use
`include: theme(default)` to load the bundled default palette explicitly. Within a file, more
specific top-level directory patterns override broad patterns. Within a scope
body, the last matching rule wins for each channel. Put catchalls before specific exceptions. Each
directory glob matches a path relative to that configuration file. Use `.` for
that directory or `*` for it and its descendants. State files are relative to
the working directory of the app.

Working colors appear only after `working` or `working-<command>` stays
active for 200 ms. Faster commands can still show their completed or error
colors.

Ghostty redraws existing text as tuicolors updates its default foreground,
including when two foreground colors alternate. Font size stays steady.
macOS may ask for permission to control Ghostty when tuicolors checks terminal focus.
On macOS 26.5.2, tuicolors uses activity on each pane's PTY to detect typing
without sending Apple Events. Ghostty title overrides are disabled on that release.

Use `dir(pattern)` at the outer level, then `app(pattern)`, then
`state(pattern)`. Use `*` at any level for a catchall. Theme definitions and
includes can sit above a state so the whole scope can use them. Existing
files with legacy nesting are still readable.

### Application launch

When a shell launches an app that has its own configuration, the monitor
applies that app's `launched` state until the app reports its state or the
shell returns to its prompt. Configure a startup color in the app's scope.

```yaml
app(codex):
  state(launched):
    colors:
      bg: dark blue
```

The default `~/.tuicolors` contains these aliases. The 5.0.2 migration adds
missing aliases before existing rules in older home configurations.

```yaml
- state(launched): $state(completed)
- state(launched*): $state(completed*)
```

You can edit or remove them after migration. The wildcard alias preserves
the suffix, so `launched-interacted` maps to `completed-interacted`.
Commands without their own app rules still use the shell's command states.

### Interaction and idle states

A keypress in the monitored terminal selects `<state>-interacted`.
Before any keypress, the reported state selects the timeout schedule, and
the idle levels use `<state>-idle`, `<state>-idle-1`, and so on. After a
keypress, `<state>-interacted` selects a separate schedule, and the idle
levels use `<state>-interacted-idle`, `<state>-interacted-idle-1`, and so on.
Thresholds are measured in milliseconds from entry into the current directory,
app, and reported state, or from the most recent keypress. A keypress while
idle returns to `-interacted` and restarts its timer.
Display rules match the display name. Use a glob to share settings across
activity states, then add exact rules for individual overrides.

```yaml
- state(blocked*): {colors: {bg: red, font: white}}
- state(blocked-interacted): {colors: {bg: blue}}
```

This displays a blue background with white text after a keypress. An exact
`state(blocked)` rule applies while the display name is `blocked`.
The same matching rule applies to timeout schedules. Use a wildcard to
share a list between the two phases.

```yaml
state(blocked*): {timeouts: {idle: [30000, 120000]}}
```

```yaml
- timeouts:
    idle: [120000, 600000, 900000]
- app(codex):
    state(blocked):
      timeouts:
        idle: [30000, 120000]
      colors: [$theme.lighter, $theme.darker]
    state(blocked-interacted):
      timeouts:
        idle: [60000, 180000]
      colors: $theme.darker.colors
      cursor:
        colors:
          bg: [red, white]
    state(blocked-idle): $state(blocked)
    state(blocked-idle-1):
      colors:
        bg: [$theme.darker.colors.bg, red]
        font: [$theme.darker.colors.font, white]
    state(blocked-interacted-idle): $state(blocked-idle)
```

The top-level list supplies idle thresholds of 2, 10, and 15 minutes. The
Codex rules replace those with 30 seconds and 2 minutes before input, and
1 and 3 minutes after input. Each schedule keeps running through its idle
levels. Put an override inside a directory, app, or state scope. Use an
empty list to disable inherited idle thresholds. The `colors` list changes
the terminal background and font.
A whole-state alias such as `$state(blocked)` also takes that state's
visual settings.

### State visuals

```yaml
dir(*):
  app(codex):
    state(blocked):
      title: 's/^/[waiting] /'
      cursor:
        shape: bar
        colors:
          bg: [amber, 400, blue, 600]
          font: white
      selection: $theme.lighter
```

Use `block`, `bar`, `underline`, or `box` for a steady cursor. Add `blinking`
before the shape for native on-and-off blinking. A `box` is a hollow block.
Ghostty can select a hollow block as its configured default, and changing to
that shape live requires a terminal adapter that supports it. `cursor.colors` and
`selection.colors` each take independent `bg` and `font` patterns. Supported
channels follow their own frame timing in the effective display state.

Use `cursor: $theme.lighter` or `selection: $theme.lighter` to take both
colors from a theme variant. Place these rules under `state(*)` to set
defaults for every state in a directory or app. Ghostty 1.4 applies cursor
fill live. Its cursor text and selection colors are controlled by Ghostty's
`cursor-text`, `selection-background`, and `selection-foreground` settings.

On macOS with Ghostty 1.4, a title rule uses the terminal's original title as
input. Enable `title-report = true` in Ghostty and allow macOS Automation for
the title override. A title rule takes one sed-style substitution with an
optional `g` flag. Use unescaped parentheses for capture groups, `&` for the
whole match, and `\1` through `\9` for captures. In the replacement, `$app`
inserts the current app and `$dir` inserts its absolute working directory.
Use `${app}` and `${dir}` to mark the end of a variable next to other text.
Escape the dollar sign to keep a variable literal.

```yaml
state(working*):
  title: 's/^(.*)$/($app) working: \1/'
state(blocked):
  title: 's/^(.*)$/BLOCKED — $dir — \1/'
```

An explicit YAML `null` clears an inherited visual field. Each field resolves
independently, so a state can inherit a cursor shape while setting its own color.
Use the existing `set` and `describe` commands to edit and inspect the values.

```sh
tuicolors set 'app(codex).state(blocked).cursor.shape' 'blinking bar'
tuicolors set 'app(codex).state(blocked).selection' '$theme.lighter'
tuicolors describe 'app(codex).state(blocked).selection.colors'
```

`wallpaper` accepts an image path relative to the file that defines it.
`shader` accepts an extension name, such as `pane_glow`. Register a file
such as `pane_glow.glsl` with `tuicolors shader install`. Extensions live in
`$XDG_CONFIG_HOME/tuicolors/shaders` or `~/.config/tuicolors/shaders`.
Ghostty loads wallpapers and shaders through its own configuration.
Installing a custom theme or shader that needs an unavailable live effect
prints a warning once per terminal kind and effect.

```yaml
dir(services/*):
  - app(*):
      state(error):
        colors:
          bg: dark red
  - app(codex):
      state(working):
        colors:
          bg: dark blue

dir(projects/*):
  app(zsh):
    state(error*):
      colors:
        font: yellow
```

Use a mapping for unique directives or a sequence of one-key entries when
repeating a directive such as `include`. Put a space after the colon before
a YAML value. Saved color rules use the structured form shown above.

Use `set color COLOR` or `set colors COLOR` to build an inline palette for both channels. It
defines the darker and lighter backgrounds as `dark COLOR` and
`light COLOR` and uses `contrast` on each background for the text.
Existing state rules select the palette variants. Specify `bg` or `font`
to apply the app's preset for one channel. Use `set color bg STATE COLOR`
for any custom state. Built-in states, shell command states, and state globs
also accept `set STATE COLOR`. The shorthand takes presets from the calling
app or shell. Its writes target the calling app, or all apps when called from
a shell. Use a scoped field path to set a value for a particular app.
`set colors` is also a shorthand for plain color arguments.

```sh
tuicolor set colors blue
tuicolor set color bg blue
tuicolor set color font white
tuicolor set working dark blue
tuicolor set color bg completed black
tuicolor set color font working yellow
```

Use a field path to target a background rule or a state file in a specific scope.

```sh
tuicolors set 'app(codex).state(blocked).colors.bg' 'dark red, 800, dark dark gray'
tuicolors set 'dir(services/*).app(zsh).state(error).colors.bg' '#550011'
tuicolors set 'app(codex).state(*).state-file' .codex-colors-state
```

zsh can color ordinary commands through its own state rules. For example,
`working*` covers other commands when `working-telnet` has a specific rule.

```yaml
dir(*):
  app(zsh):
    state(working*): {colors: {bg: black}}
    state(working-telnet): {colors: {bg: green}}
    state(completed-ls): {colors: {bg: dark blue}}
    state(completed-df): {colors: {bg: dark green}}
    state(error*): {colors: {font: '#ff6b6b'}}
```

An app's preset sets its working, completed, and blocked colors. The default
directory pattern is `*`, so subdirectories inherit the preset and can override
it in their own configuration. Use `dir(.)` in a field path to limit a rule to
the current directory.

For backgrounds, Codex uses 10% of the base color for working and 20% for
completed. Its blocked sequence shows working first, then completed. zsh uses
25% for working and 50% for completed. Its blocked sequence shows completed
first, then 50% red.

For fonts, both apps use the base color while working and 80% of it after
completion. Codex alternates its working and completed colors when blocked. zsh uses
soft red for errors and alternates the base color with soft red when blocked.

You can use [color names](modules/configuration-and-color-rules/src/tuicolors_named_colors), hex, and decimal
RGB tuples. Names ignore case and separators. For example, `Long Distance`,
`long-distance`, `long_distance`, `long.distance`, and `longdistance` all
resolve to `#6f456e`. Exact names take priority over modifiers, so
`dark red` is `#8b0000`. Use `0.8 * red` to scale red.

Prefix colors with modifiers, as in `dark dark #ff0000` or
`.4 * light 2 * #005500`. The `dark`
modifier scales RGB by 0.8 and `light` scales it by 1.2. The HSV modifiers
`opposite_hue`, `opposite_saturation`, and `opposite_brightness` rotate hue
by 180 degrees, invert saturation, and invert value, respectively.
`contrast` returns white for colors darker than mid-gray (`#808080`)
and black for colors at or above it, using relative luminance.
Modifiers closest to the color apply first, so `opposite_brightness 0.8 * blue`
darkens blue before inverting its value. A comma-separated sequence or
YAML list repeats. A color in a sequence defaults to 500 ms. A number after
a color, nested list, or reference gives that item a total playback time in
milliseconds. Inside that time, a compound pattern follows its own timing,
repeats as needed, and is cut off at the end of the window.

```yaml
colors:
  bg: [['#ff0000', '#00ff00'], 2000, '#0000ff', 1000]
  font: [[white, yellow, stop], 2000, white, stop]
```

The background alternates red and green for two seconds, then displays
blue for one second before repeating. `stop` gives its preceding item an
unlimited duration. The font example shows white for 500 ms and yellow
for 1500 ms, then holds white. The enclosing 2000 ms window cuts off the
inner `stop`. A single unsequenced color stays steady. Presets take one
base color. Use a YAML list if a comma-separated expression also matches a
color name.
Quote hex colors beginning with `#` in shell commands and YAML. For example,
use `tuicolor set completed '#050505'` or
`state(completed): {colors: {bg: '#050505'}}`.

Use `set FIELD VALUE` to write a named value or edit a dot-separated field.
Values use YAML syntax. Quote hex colors and YAML collections for the shell.
For example, `state(foo).colors` is short for
`dir(*).app(<calling-app>).state(foo).colors`. Use `app(*)` to set a value
for all apps explicitly. A theme field assignment preserves the other theme
fields and sits above state rules.

```sh
tuicolors set accent '#884444'
tuicolors set theme.lighter.colors.bg '#123456'
tuicolors set 'app(codex).theme.lighter.colors.font' white
```

Define a value with a key such as `red` and use `$red` to read it. A local
directory or app can override the value just like a color rule. Here, Codex
uses a darkened version of `#884444` for every state in `bar`.

```yaml
dir(*):
  app(*):
    state(*):
      red: '#ff0000'

dir(bar):
  app(codex):
    state(*):
      red: '#884444'
      colors:
        bg: dark $red
```

Use `$state(working).colors.bg` or `$state(working).colors.font` to reuse a color from the same
app. References use the final matching values after theme and directory
overrides. A reference in a sequence plays one pass at its own timing by
default. A duration after the reference bounds playback while preserving
the original frame times. Quote references on the command line so the shell
leaves them intact.

## Themes

The installation provides 21 stock palettes, 192 Coolors palettes, and a
visual styles pack with cursor shapes, title formats, and combined themes.
Each color theme includes cursor and ANSI palette colors in its lighter and
darker variants.
[Stock theme catalog](modules/default-theme-pack/README.md) · [Coolors theme pack](theme-packs/coolors-trending/README.md) · [Visual styles pack](theme-packs/visual-styles/README.md)

Search themes by name, description, or setting. Matches ignore case and
include settings from constituent themes. Quote a shell glob to pass it to
tuicolors. Results show matching names and descriptions.

```sh
tuicolors find themes block
tuicolors find themes palette
tuicolors find themes '*denim'
```

Open the picker to compare the lighter and darker previews beside the theme
list. Lighter fills the top half of the terminal, and darker fills the bottom
half. Narrow windows show the selected theme name within the preview. Each
ANSI role has a swatch 5 rows high and 30 columns wide in its background
color, with its name centered in the matching font color. At least two cells
of panel background separate the swatches. Left and right arrows page
through the swatches when the window has limited room. Unset palette slots
use the terminal's ANSI colors. Recent choices from `pick theme`, `set theme`,
and `add theme` appear first, followed by unused themes alphabetically. Use
the up and down arrows to move, Enter to apply, and Escape or `q` to cancel.
Pass a quoted shell glob to filter the list by theme name. The pattern is
case-sensitive.

```sh
tuicolors pick theme
tuicolors pick 'app(codex).theme' '*denim'
tuicolors pick 'dir(.).app(codex).theme'
tuicolors pick 'dir(projects/*).app(zsh).theme' in ~/
```

Theme history is shared across directories. It lives in
`$XDG_STATE_HOME/tuicolors/theme-history` or
`~/.local/state/tuicolors/theme-history`.

To apply a theme directly, specify its name or use `random`.

```sh
tuicolors set 'app(codex).theme' one_half_dark
tuicolors set 'app(codex).theme' style_focus
tuicolors set 'app(codex).theme' random
```

An app-scoped theme assignment replaces the selected app section with just the
theme reference. For example, selecting `one_half_dark` for Codex with the
default directory selector saves this section in `.tuicolors`.

```yaml
dir(*):
- app(codex):
  - include: theme(one_half_dark)
```

To customize the theme afterward, add rules below its include. Remove that
`include:` entry to stop applying the theme. A directory-scoped theme assignment
replaces earlier includes for the selected directory scope and adds the
new include at the end of the file.

Use `add theme` to layer an installed theme over your existing rules. The new
include goes last in the selected scope. For example, this keeps the palette
and title rules from `style_focus` and uses the block cursor.

```sh
tuicolors set theme style_focus
tuicolors add theme cursor_block
```

Use `tuicolors add 'dir(.).app(codex).theme' cursor_block` to apply the
overlay to Codex in the current directory only.

`tuicolors install codex` adds this include to `~/.tuicolors` and installs the
Codex hooks. It points to `tuicolors_apps/codex/theme` in the installation.
The include goes before existing rules so personal settings can override it.

```yaml
- include: app(codex)
```

The app theme uses the selected palette's darker variant for completed and
lighter variant for working. Blocked alternates the two variants. A keypress
while blocked selects the lighter variant and alternates the cursor fill
between red and white. After one minute of inactivity, the blocked color
animation resumes.

### Choose which state is brighter

The bundled themes provide `lighter` and `darker` color pairs. The default
rules use the lighter pair while working. To make working darker for every
app, use these directives in `~/.tuicolors`. Keep your other settings.

```yaml
- include: theme(default)
- dir(*):
    app(*):
      state(working*): $theme.darker
      state(completed*): $theme.lighter
```

A theme selected in a project supplies the pair values. Both channels
follow your home mapping when you switch themes. If your home config has
literal working or completed colors, replace those directives with the
references above. Explicit app or state colors still follow the usual
rule order.

### Write a theme

A theme is a reusable YAML mapping or list. Save this palette as `sea_foam`,
using the theme name as the filename.
Use a filename stem that starts with a lowercase letter and contains lowercase
letters, digits, and underscores.

```yaml
theme:
  description: A calm teal palette with white text and a deeper shade for focus.
  lighter:
    colors:
      bg: teal
      font: white
  darker:
    colors:
      bg: dark teal
      font: white
```

Use `$theme.lighter` in a state to select the whole variant. To reuse one
channel in a color expression, reference a field such as
`$theme.lighter.colors.font`. Use `font: default` for the terminal's
foreground fallback.

```sh
tuicolors theme install sea_foam
tuicolors theme list
tuicolors set 'dir(.).app(codex).theme' sea_foam
tuicolors set theme random
```

Use `random` to pick an installed theme. The command prints the name and
saves it in `.tuicolors`.

With no directory selector, the theme also applies to descendants. With no
app selector in the theme field, it expands at directory scope.
Use `include: theme(sea_foam)` for a named theme or
`include: ./sea_foam` for a file relative to the including file.
An include inserts the file's rules at that position. An installed theme
also sets `theme.name` in the same scope. If a named theme includes other
themes, its own name is the final name for that include. Inspect the name
with `tuicolors describe theme.name`.

A variant can have `colors`, `palette`, `cursor`, `selection`, `title`,
`wallpaper`, and `shader` fields. Set a state to the whole variant to use all
its fields.
Separate includes can supply different fields of the same variant.

### Functional themes

Use `include: function(NAME)` to generate configuration from the current
directory, app, and state. Put this in `~/.tuicolors` after your palette
includes to use the bundled directory theme across projects, or put it in a
project's `.tuicolors` to apply it there and in its descendants.

```yaml
- include: function(directory)
```

The bundled `directory` function uses color words and semantic associations
in the directory basename. `ocean-notes` suggests blue, `forest_lab` suggests
green, and `LavenderNotes` suggests purple. Unfamiliar names get a stable hue
from their normalized spelling. The palette depends only on the basename.
Its `lighter` and `darker` variants each supply
terminal colors and foreground and background colors for all eight ANSI
roles. Each pair, and each ANSI foreground against the terminal background,
has at least 4.5:1 contrast.

The default home rules already assign the variants to working and completed
states. This standalone configuration assigns them explicitly.

```yaml
version: 5.0.2
rules:
  - include: function(directory)
  - state(completed*): $theme.darker
  - state(working*): $theme.lighter
```

An include runs only in matching directory and app scopes. Generated rules
take the include's place in the cascade and set `theme.name` to the function
name. Place overrides after the include. This example applies the generated
theme only to Codex in the directory containing the file and sets a font
override for the exact `working` state.

```yaml
version: 5.0.2
rules:
  - dir(.):
      app(codex):
        - include: function(directory)
        - state(working*): $theme.lighter
        - state(working):
            colors:
              font: white
```

#### Write and install a theme function

Name the executable with a lowercase ASCII letter followed by lowercase
ASCII letters, digits, underscores, or hyphens. Tuicolors runs the executable
directly with three positional arguments in the following order.

| Argument | Value |
| --- | --- |
| 1 | Absolute, resolved working directory |
| 2 | App name, such as `codex` or `zsh` |
| 3 | Effective state, such as `working`, `working-curl`, or `blocked-interacted` |

Write UTF-8 YAML to stdout and exit with status zero within two seconds.
Return a mapping or an ordered sequence of one-key rule mappings, using the
same rule keys as in `.tuicolors`. Return the contents of the `rules:`
block directly. A `theme:` mapping supplies reusable values
such as `$theme.lighter`. Direct `colors:` or `state(...):` rules set display
values at the include's scope. Quote hexadecimal colors so YAML preserves
the leading `#`. Keep nested includes, named-theme shorthand, and
`state-file` settings in the calling configuration. Standard input reads from
`/dev/null`. Tuicolors reuses the result for the same directory, app, and state
until it reloads the configuration.

This example installs a function that selects a background based on whether
the state begins with `working`.

```sh
registry="${XDG_CONFIG_HOME:-$HOME/.config}/tuicolors/functions"
mkdir -p "$registry"
cat > "$registry/project_palette" <<'SH'
#!/bin/sh
case "$3" in
  working*) background='#122d38' ;;
  *)        background='#0a1820' ;;
esac
printf 'colors:\n  bg: "%s"\n  font: "#eaf7ff"\n' "$background"
SH
chmod +x "$registry/project_palette"
"$registry/project_palette" "$(pwd -P)" codex working
```

Enable it with `include: function(project_palette)`. Reference only
executables you trust. Tuicolors uses the first executable it finds in the
following locations.

1. `$XDG_CONFIG_HOME/tuicolors/functions`, or
   `~/.config/tuicolors/functions` when `XDG_CONFIG_HOME` is unset, empty, or relative.
2. `share/tuicolors/functions` under the Homebrew prefix. Tuicolors checks the
   absolute prefix in `TUICOLORS_HOMEBREW_PREFIX` (set by its Homebrew
   launcher) or `HOMEBREW_PREFIX`, then `/opt/homebrew` and `/usr/local`.
3. Bundled functions such as `directory`.

A separate Homebrew formula can register an executable in its `install` method
with `(share/"tuicolors/functions").install "project_palette"`. Homebrew links
that file into the shared prefix. To remove a function, delete its executable
from your personal registry or uninstall its formula. Update any configuration
that references the removed name.

#### Inspect or troubleshoot a functional theme

```sh
tuicolors describe
tuicolors describe 'app(codex).state(working).theme.lighter'
tuicolors describe 'app(codex).state(working).colors'
tuicolors describe 'dir(services/api).app(codex).state(completed).theme.name'
```

Bare `describe` shows the deferred include in order. A field query
evaluates the function with the requested context, using the current context
for omitted selectors. A state glob evaluates matching known concrete states,
or the current state if it matches and there are no known matches. Use an
explicit state to inspect one that has yet to occur. The theme picker, theme
search, and named `describe theme NAME` look up YAML themes. Use a field query
such as `tuicolors describe theme` to inspect the active generated theme.

The monitor reloads when it sees a referenced function installed, edited,
replaced, or removed. If generation fails, it keeps the last valid display
and logs the function name and include location when available. Check
`$XDG_RUNTIME_DIR/tuicolors/errors.log` or `~/.cache/tuicolors/errors.log`.
For a missing function, check the filename, registry, and executable bit.
For a failed function, run it with the same three arguments and check its
exit status, runtime, and YAML output.

### ANSI palettes and variant animation

Under a theme variant or a state, `palette` accepts `black`, `red`, `green`,
`yellow`, `blue`, `purple`, `cyan`, and `white`. Each entry can define `bg`
and `font` using the same color expressions as terminal colors.

```yaml
theme:
  description: Shades of blue with a muted red accent.
  lighter:
    colors: $theme.lighter.palette.black
    palette:
      black: {bg: '#202954', font: '#e4e8fc'}
      red: {bg: '#54293c', font: '#ff9aa6'}
  darker:
    palette:
      black: {bg: '#101838', font: '#ccd7fc'}
      red: {bg: '#402035', font: '#ed8494'}
    colors: $theme.darker.palette.black
```

The `colors` reference copies both channels. Use
`$theme.lighter.palette.red.font` to reference just one channel. References
can point to a field declared later and use the final merged settings.
Ghostty shares each ANSI index between foreground and background. Tuicolors
sets that index with `font` when supplied and falls back to `bg`.

```sh
tuicolors set 'dir(*).app(codex).state(working).palette.red.font' '#ff9aa6'
```

```yaml
- include: theme(shades_of_blue)
- app(codex):
    state(completed): $theme.lighter
    state(working): $theme.darker
    state(blocked): [$theme.darker, 600, $theme.lighter, 400]
```

The sequence animates matching terminal, palette, cursor, and selection
colors with shared frame durations. Each non-color field uses its first
defined value. Inspect the resulting palette or one leaf with
`tuicolors describe 'app(codex).state(blocked).palette.red.font'`.

Save the following as `sea_foam_alert` to extend the installed
`sea_foam` theme.

```yaml
- include: theme(sea_foam)
- state(blocked):
    colors:
      font: [white, 600, yellow, 400]
```

```yaml
dir(.):
- include: theme(sea_foam)
- app(*):
    state(*): {colors: {font: red}}
- app(codex):
    state(blocked):
      colors: {font: yellow}
```

The red rule overrides the theme's text colors. The last rule gives only
blocked Codex sessions yellow text.

Tuicolors reads bundled themes from its installation. Upgrading that installation
updates the themes for everyone who uses it. The picker, list, and search show
bundled and personal themes together.

Personal themes live in `$XDG_CONFIG_HOME/tuicolors/themes`, or
`~/.config/tuicolors/themes` by default. `theme(NAME)` uses the bundled definition
when both locations have that name. Existing bare-name includes still prefer
the personal copy. Legacy app includes such as `include: app_codex` use the packaged
app theme when available. Reinstalling the integration updates the spelling in
your home config in place.

Use `tuicolors theme install --replace sea_foam` to replace a personal theme and
`tuicolors theme uninstall sea_foam` to remove it. Remove or replace any
references to a theme you uninstall.

A theme pack is a directory of YAML themes. Each file keeps its own
name, so the same `include: theme(NAME)` works whether the theme came from a pack
or an individual file.
For a portable wallpaper, put the image at `wallpapers/NAME/IMAGE.png` next
to the theme file and use that relative path in its `wallpaper` rule.
The installer copies the referenced image with the theme.

```sh
tuicolors theme install ./coastal-themes
tuicolors theme install --replace ./coastal-themes
```

Use your normal installation upgrade to refresh the bundled packs.

A running monitor reloads changes to
referenced themes, including nested ones. If a reload fails, it keeps its
last valid colors and logs the error to
`$XDG_RUNTIME_DIR/tuicolors/errors.log` or `~/.cache/tuicolors/errors.log`.

## Inspect your settings

```sh
tuicolors describe
tuicolors describe themes
tuicolors describe theme
tuicolors describe theme one_half_dark
tuicolors describe colors.bg colors.font
tuicolors describe 'app(codex).state(*).colors.bg'
tuicolors describe 'dir(services/api).app(zsh).state(error).colors'
```

With no arguments, `describe` shows the combined YAML for the current
directory. It merges compatible settings and retains the order of
overlapping rules. To inspect a field, prefix it with any of `dir(PATH)`,
`app(PATTERN)`, or `state(PATTERN)`. Omitted selectors use the current
directory, app, and session state.

A state glob selects known state names and configured state patterns.
Color fields show resolved colors. Sequence entries retain their durations
in milliseconds. `tuicolors describe theme` shows the active palette and
its name, derived from the theme include. You can also inspect individual
fields such as `theme.name` or `theme.darker.colors.bg`.

## Application state

Report a nonempty state and reason with `tuicolors set` and a
`state.app(APP).session(ID)` path. Use the same app and session ID throughout
the session. App integrations use a prefix of up to 120 characters from the
command or prompt when reporting working and completed.

```sh
tuicolors set 'state.app(editor).session(window-2)' indexing 'Indexing the workspace'
tuicolors set 'state.app(editor).session(window-2)' completed 'Indexing the workspace'
tuicolors clear 'state.app(editor).session(window-2)'
```

Use `session()` to key the entry by the parent process's PID. A supplied ID
matches exactly. Use double quotes around the path to expand a shell variable.
Tuicolors reuses a live owner for the session or looks for a matching app in
the caller's process ancestry. Use `--pid PID` to report from outside that app.
`in DIRECTORY` looks up the state file from that directory.
The default state file is `.tuicolors-state` in the app's working directory.
Use `tuicolors statefile` or the `state-file` directive to set a different
relative path. Each record stores the owner process, the UTC time of the
state change, and the reason.

```yaml
version: 5.0.2
states:
  app(editor):
    state(window-2):
      state: indexing
      pid: 4021
      timestamp: '2027-01-01T12:00:00Z'
      reason: Indexing the workspace
```

The monitor clears stale records when it first reads a state file or sees it
change. A record is stale when its owner exits, the PID belongs to another
app, or the current process at that PID started after the state was recorded.
The upgrade from version 4 resets state files that lack ownership information.
Version 5 files with bare session IDs are updated in place to `state(SESSION_ID)`
keys, preserving the records.

When available, the monitor uses the app running in the foreground of the
shell. For shared state, blocked and error states take precedence, followed
by custom states, app working, shell working, and completed. A zsh state
without a command-specific match falls back to its plain working, completed,
or error color.

Tuicolors adds `.tuicolors-state` and `.tuicolors-state.lock` to the
repository root's `.gitignore` on config saves and state writes. A state
write also ignores its custom state path and lock when configured.

Set `allow-in-git: true` in `~/.tuicolors` to allow project configs in Git
by default. The bundled default is `false`. Change it with
`tuicolors allow-in-git true in ~/`. A project can override the home setting
with `tuicolors allow-in-git true` or `tuicolors allow-in-git false` in that
directory. Tuicolors updates the Git rules for that file when saving it
and always ignores `.tuicolors.lock`.

A v2 flat color configuration is read as Codex-specific rules and converted
on the first configuration edit.

## Extend app support

### Report states from an app or wrapper

Any app can report its session state. For example, add these rules to
`.tuicolors` for a tool that reports `building` and `completed`.

```yaml
dir(*):
  app(builder):
    state(building): {colors: {bg: dark blue}}
    state(completed): {colors: {bg: dark green}}
```

Have the tool or its wrapper run the following commands at the corresponding
lifecycle events. Use a stable, unique ID for each concurrent instance and
run the commands from that app's working directory.

```sh
tuicolors set 'state.app(builder).session(build-42)' building 'Building the package'
tuicolors set 'state.app(builder).session(build-42)' completed 'Building the package'
tuicolors clear 'state.app(builder).session(build-42)'
```

For ordinary shell commands, the zsh integration already reports
command-specific states. Add rules such as `state(working-telnet)` under
`app(zsh)` to color commands that have no lifecycle hooks of their own.

### Add an installable integration

1. Add a package such as `modules/cli-and-integrations/src/tuicolors_apps/builder/`.
   Put the implementation in `install.py` and export its integration functions from
   `__init__.py`. The CLI discovers it by package name. Built-in shell integrations
   keep their startup scripts alongside the installer, such as `bash/setup.bash`.
2. Implement `configure(executable, *, install)`. When `install` is true,
   register the lifecycle actions the app needs. Otherwise remove the entries
   your module owns. Preserve the app's other config and make repeated
   installation safe. Use the `TUICOLORS_EXECUTABLE` environment variable
   when present to point hooks at the installed wrapper, with `executable`
   as the fallback.
3. Register commands that set and clear a session path, or implement a `hook()`
   function and register `tuicolors hook builder`. The CLI passes the
   app's hook input through standard input. A Python hook can use
   `set_state(directory, app, session, state, reason)` from `tuicolors_state`.
   Supply a nonempty reason when reporting a state. Pass `pid=PID` when the
   session owner cannot be inferred. To clear the session on exit, call
   `set_state(directory, app, session, None)`.
4. Define `detected(home, environ)` to suggest the integration during setup.
   Return true when the app has an installation or a user configuration.
5. Optionally define `color_preset(color, *, channel="bg")` to return a mapping
   from state patterns to color expressions for the requested channel.
   Define `in_session()` if the CLI should select your integration for
   `tuicolors set` when no app selector is present.
6. To supply theme defaults, put a YAML file named `theme` beside
   `install.py`. The app installer adds `include: app(builder)` to
   `~/.tuicolors`, which reads the file in the app package. Define `is_installed()` if a home
   reset should restore the include based on the app's installed hooks.

Use the [zsh installer](modules/cli-and-integrations/src/tuicolors_apps/zsh/install.py) as an example of managing
a startup entry and the [Codex installer](modules/cli-and-integrations/src/tuicolors_apps/codex/install.py) as an
example of installing app hooks, reading their input, and defining a preset.
Run the installer again to copy the new module. Then use `tuicolors install
builder` to enable it and `tuicolors uninstall builder` to remove its hooks.

## Extend terminal support

Add a Python module in `modules/ghostty-support/src/tuicolors_platforms/` and register it under a stable
name in `TERMINAL_ADAPTERS` in [the CLI](modules/cli-and-integrations/src/tuicolors_cli.py). Startup selects the first
adapter that recognizes the platform and environment. The monitor records the
name so `tuicolors restart` can select the same adapter from another terminal.

- Implement `supports_platform(platform)` and
  `supports_current_terminal(platform, env)` to report compatibility.
- Implement `open_current_terminal()` to return an open TTY descriptor and
  `terminal_path(name)` and `open_terminal(device)` so restart can reopen the
  same device from the basename of its TTY path.
- Implement `set_background(fd, color)` and `set_foreground(fd, color)`.
  A `None` color restores the terminal default. Implement `get_title(fd)` to
  read the title when available. Optionally implement `start_repaint(fd, lock)`
  when the adapter needs a separate repaint after a foreground update.
- Implement the optional setters `set_cursor_shape(fd, shape)`,
  `set_cursor_color(fd, color)` for the fill, `set_cursor_font(fd, color)`,
  `set_selection_background(fd, color)`, `set_selection_foreground(fd, color)`,
  `set_wallpaper(fd, path)`, or `set_shader(fd, name)` when the terminal can
  apply them to one live pane.
  An adapter with limited cursor shapes can implement
  `supports_cursor_shape(shape)`.
  Accept `None` to restore the adapter default. A title adapter can implement
  `set_title(fd, value, previous)` to update its override only when it still
  owns the previous value and return whether the change applied.
- Implement `set_palette_color(fd, index, color)` to apply colors to the
  eight base ANSI slots. A `None` color restores just that slot's default.
- Optionally implement `watch_input(fd)` to return a callable that reports
  new input activity on that terminal. The callable must leave input available
  to the foreground application. It can provide `close()` to release any
  resources it holds.

The [Ghostty adapter](modules/ghostty-support/src/tuicolors_platforms/macos_ghostty.py) shows the full
interface. The monitor owns the directory and state watches, color timing,
and repaint delay.

## Tests

```sh
python3 -m venv ./tmp/tuicolors-test
./tmp/tuicolors-test/bin/python -m pip install -r requirements.txt
./tmp/tuicolors-test/bin/python -B -m unittest discover -s test -v
```

For Concord coverage, install the development dependencies in the same
environment and put its Python on `PATH`. The coverage command checks the
Default Theme Pack before running the Tuicolors Python and Bash suites.
Put Bash 5.1 or newer on `PATH` to measure the modern Bash prompt path.
The Bash suite also exercises the macOS system Bash when it is available.

```sh
./tmp/tuicolors-test/bin/python -m pip install -r requirements-dev.txt
PATH="$PWD/tmp/tuicolors-test/bin:$PATH" npm test
PATH="$PWD/tmp/tuicolors-test/bin:$PATH" npm run spec-coverage
PATH="$PWD/tmp/tuicolors-test/bin:$PATH" npm run validate
```

Use `npm run test:full` for a fresh Concord test run, or
`npm run test:unittest` to run the Python suites directly.

### Prepare the Homebrew tap

After publishing a tagged GitHub release, refresh the formula and installer
command in the tap checkout. The preparation command downloads the tag's
source archive and records its SHA-256 in the formula.

```sh
homebrew/prepare-tap v3.1.0 path/to/homebrew-tap
```

The Default Theme Pack has its own Git repository and Concord contract. The
Tuicolors checkout carries a snapshot at `modules/default-theme-pack`. Make
palette changes in the pack repository, validate them there, and import the
pack's committed files to update the snapshot. [Theme pack contract](modules/default-theme-pack/contract/specs/default-theme-pack.md)
