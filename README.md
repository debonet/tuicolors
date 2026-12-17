# tuicolors

`tuicolors` changes a terminal's background to show whether any coding-agent
session in the current directory is working, blocked, or finished. Hooks keep
session IDs in the directory's `.tuicolors` file. Run `tuicolor run` once in
each terminal window to start a monitor there; it watches the file and paints
that terminal without launching or wrapping the harness.

## Support

- Implemented: Ghostty on macOS, using OSC 11 to set the background and OSC
  111 to restore it.
- Codex and Claude hooks update shared `working` and `blocked` session lists.
  Each terminal monitor selects a color from those lists and writes only to
  its own Ghostty terminal.

## Install

Requirements: macOS with Ghostty, Python 3.10 or newer, and Codex CLI or Claude
Code if you want their hooks installed. Run `tuicolor run` in each Ghostty
window whose background should change. The installer creates a virtual
environment and installs the Python dependency for you. Other terminals and
operating systems are not implemented yet.

Clone the repository and run the installer:

```sh
git clone https://github.com/debonet/tuicolors.git
cd tuicolors
./install.sh
```

The installer copies the app into `~/.local/share/tuicolors`, creates a private
Python 3.10+ virtual environment with the YAML dependency, installs
`~/.local/bin/tuicolors` and its `tuicolor` alias, and configures Codex and
Claude Code lifecycle hooks.
It preserves unrelated hooks and global tuicolors settings. Ensure
`~/.local/bin` is on `PATH`. For the current shell, run:

```sh
export PATH="$HOME/.local/bin:$PATH"
```

To add it to zsh for future shells, add that line to `~/.zshrc`, then open a
new shell or run `source ~/.zshrc`. Verify the installation with:

```sh
command -v tuicolors
tuicolors --help
```

In Codex, open `/hooks` and review/trust the named `tuicolor` entries. In
Claude Code, accept the hook trust prompt and verify the hooks with `/hooks`.
Rerun `./install.sh` after an update.

## Use

Start the monitor once in each terminal window, from the project directory:

```sh
tuicolor run
```

Then launch Codex or Claude Code normally in that terminal. `tuicolor run`
does not launch or wrap the harness. It starts a detached monitor that keeps
running in the window's TTY and watches that directory's `.tuicolors` file.
Run it again in each other terminal window that should change color.

Configure colors for the states:

```sh
tuicolor working blue
tuicolor blocked "bright directory, 1000ms, dark directory, 500ms, #00ff00, (12,34,56)"
tuicolor completed '#203050'
tuicolor set red
tuicolor clear
```

When a turn is blocked on user input, the agent runs
`tuicolor blocked "$CODEX_SESSION_ID"`. The prompt-submit hook clears that
session's blocked entry and marks it working again.

`tuicolor` is an alias for `tuicolors`. State commands accept comma-separated
colors; commas inside `(r,g,b)` tuples stay part of that color. A duration after
a color sets how long it is displayed; omitted durations use 500 ms. `set`
derives working, blocked, and completed colors from one input. For a color
word such as `red`, the named dark color is `completed`; `working` scales each
RGB channel by 0.5, and `blocked` alternates between those shades. For
`directory` and `title`, `completed` uses the corresponding dark expression
and `working` scales it by 0.5 while keeping it dynamic. For a hex or RGB input,
completed uses the input exactly and working scales each RGB channel by 0.5;
blocked alternates between those values. Passing a sequence to `set` applies
that same sequence to all three states. `clear` removes all three explicit
state color settings, so their defaults take over.
It preserves the directory's base color. Use `tuicolor base blue` to set that
base, `tuicolor base random` to choose a random dark base, and
`tuicolor base clear` to remove it.

Quote a sequence when it contains `#rrggbb` or RGB tuples so the shell passes
those characters to the command unchanged.

Colors accept names from the palette in `bin/tuicolors_colors.py`,
`#rrggbb`, decimal RGB tuples, or `random` (which generates and saves a dark
color). Named palette colors are dark shades. Color expressions also include
`directory`, `dark directory`, `bright directory`, `title`, `dark title`, and
`bright title`. Dark expressions multiply HSL lightness by 0.55, and bright
expressions multiply it by 1.8 while preserving hue. Prefix an expression
with `very` to apply its shade a second time. Title expressions derive a
color from the first letter in the actual terminal title, using the same letter
map as directory colors.

Ghostty title lookup uses `CSI 21 t`, which Ghostty disables by default. To
enable title expressions, add `title-report = true` to Ghostty's config and
reload it ([Ghostty setting reference](https://ghostty.org/docs/config/reference#title-report)).
Ghostty warns that title reporting can expose title contents to a running
program; enable it only if you trust programs in that terminal. If the
terminal does not return a title, tuicolors logs the error and falls back to
the directory-derived color. Other terminals need to implement their own title
query in the platform adapter.

For explicit state changes, `tuicolor blocked <session-id>` adds the ID to the
blocked list. `tuicolor state working|blocked|completed [session-id]` is also
available; with no ID it uses `CODEX_SESSION_ID`. The `blocked <session-id>`
form coexists with `tuicolor blocked <color-sequence>` for setting the blocked
color.

## Settings and file format

Each canonical directory has its own standard YAML settings file. The
global JSON config at `~/.config/tuicolors/config` chooses where those files
live:

```json
{
  "perDirectory": true,
  "filename": ".tuicolors",
  "centralizedDirectory": "~/.tuicolors",
  "addToGitignore": true
}
```

With `perDirectory: true` (the default), the file is beside the project and
uses `filename`. With `perDirectory: false`, one YAML file per directory is
stored under `centralizedDirectory`, named
`settings-<safe-absolute-directory>-<path-hash>.yml`; `/` and non-safe filename
characters become `-`, and an eight-character SHA-256 suffix prevents filename
collisions. This carries forward v1's directory-versus-centralized storage
choice. `addToGitignore` applies to adjacent state files and their lock files.
Centralized files are outside the project and need no gitignore entry.

The file stores shared colors and two lists of session IDs. Each window's
monitor reads both lists and applies the same selected state in that window.
For example:

```yaml
color: '#503020'
color-working: very dark directory
color-blocked:
  - dark directory
  - very dark directory
color-completed: dark directory
errorfile: .tuicolors-errors
working:
  - 01a25b56-3e73-7871-8174-a30bf37895d0
blocked: []
```

The color is optional. Without it, the directory name's first A–Z letter
selects a dark base using the established letter-to-color map. `working`
defaults to `very dark directory`; `completed` uses `dark directory`; `blocked`
alternates between `dark directory` and `very dark directory`. The `very`
prefix applies the same darkening a second time. Each sequence color lasts 500
ms by default. Add a duration in milliseconds after a color to change
that frame's dwell time:

```yaml
color-working: [red, blue, 1000, green, 3000, white]
```

This shows red for 500 ms, blue for 1000 ms, green for 3000 ms, and white for
500 ms, then repeats. Timing applies to all three states; a single color
expression does not animate. Color expressions may also be literal colors.
Unknown YAML keys are preserved. Writers lock a sidecar file and atomically
replace the YAML document.

An `errorfile` path in YAML is relative to the settings file. Absolute paths
also work. Errors from the monitor, hooks, and CLI are appended as JSON lines.
Without a per-directory setting, the fallback is the global `errorLogFile` if
configured, or `.tuicolors-errors` beside the YAML file. An existing global
`errorLogFile: false` disables that fallback. Logging failures are reported
on stderr alongside the original error.

## Agent hooks

The installer configures these lifecycle hooks for Codex and Claude Code:

- `UserPromptSubmit` adds the session ID to `working` and removes it from
  `blocked`.
- `Stop` and `Interrupt` remove the session ID from `working` only. A blocked
  ID stays blocked until the next prompt or session end. Claude Code supports
  `Interrupt` starting with version 2.1.335.
- `SessionEnd` removes the ID from both lists.
- `SessionStart` injects the explicit blocked-state command with the harness
  session ID for the agent to run before ending a turn that needs user input.

The daemon does not infer session ownership or inspect the process tree. Each
monitor has the TTY it inherited when `tuicolor run` started it. It polls the
shared `.tuicolors` file and chooses `blocked` if the blocked list is nonempty,
`working` if the working list is nonempty, and `completed` otherwise. This
means several sessions in a directory share color settings and contribute to
the same aggregate state.

The `blocked` CLI accepts either a session ID or a color sequence:

```sh
tuicolor blocked "$CODEX_SESSION_ID"  # add this session to blocked
tuicolor blocked "dark directory, very dark directory"  # set blocked colors
```

`tuicolor state working|blocked|completed [session-id]` is also available.
Without an explicit ID it reads `CODEX_SESSION_ID`. The done hook never clears
`blocked`; `UserPromptSubmit` clears that session's blocked entry and adds it
to `working`. `SessionEnd` clears both lists for that ID.

Codex hooks are merged into `${CODEX_HOME:-~/.codex}/hooks.json`. Open
`/hooks` in Codex and trust the named `tuicolor` entries. Claude Code hooks
are merged into `~/.claude/settings.json`; accept the hook trust prompt and
inspect them with `/hooks`. Existing unrelated hooks are retained. The
installer removes this integration's obsolete `PermissionRequest` and
`PostToolUse` entries.

## Adapters and compatibility

The macOS Ghostty adapter lives in `bin/tuicolors_platforms/macos_ghostty.py`.
`tuicolor run` uses it to open the current terminal and pass that handle to the
monitor. The monitor sends Ghostty's control sequences through that handle.

V2 reads the v1 `.tuicolor` value as the saved base when the YAML `color`
key is absent. The legacy file stays intact. A global `filename` of `.tuicolor`
continues to identify that legacy value, and the adjacent YAML file uses
`.tuicolors`. A custom adjacent filename stays in use. If it holds a v1 hex
value, the first update saves that value as `color` in the YAML. The other
global settings stay in `~/.config/tuicolors/config`.

## Tests

Install the Python dependency into a temporary project environment, then run
the suite:

```sh
python3 -m venv ./tmp/tuicolors-test
./tmp/tuicolors-test/bin/python -m pip install -r requirements.txt
./tmp/tuicolors-test/bin/python -B -m unittest discover -s test -v
```
