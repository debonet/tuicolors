# tuicolors

`tuicolors` lets a coding agent's terminal background show whether the agent is
working, waiting for permission, or has finished a turn. Launch the agent with
`tuicolors run`; the wrapper keeps the terminal handle, passes the agent's
arguments through, watches that directory's YAML settings/state file, and
sends background changes from the wrapper process. Hooks update state without
inferring a TTY from process ancestry; when title colors are configured, a
synchronous hook asks the active terminal adapter for its title.

## Support

- Implemented: Ghostty on macOS, using OSC 11 to set the background and OSC
  111 to restore it.
- Not implemented: Linux, Windows, and other macOS terminals. Their adapter
  stubs report a clear error.
- Hooks update the directory state for supported agents. The terminal
  background is applied while the agent is launched through `tuicolors run`.

## Install

Requirements: macOS with Ghostty, Python 3.10 or newer, and Codex CLI or Claude
Code if you want their hooks installed. The installer creates a virtual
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

Launch an agent from the project directory:

```sh
tuicolors run codex --full-auto
tuicolors run claude --model sonnet
```

The command and its arguments are passed to the child process. The wrapper
forwards terminal input/output and signals, tracks the run, and restores the
configured directory background when the process exits. `tuicolors run
<command> [args...]` works with another local harness too; configure that
harness's lifecycle hooks as described below.

Set the same color sequence for every agent state, or customize states one at
a time:

```sh
tuicolor working blue
tuicolor blocked "bright directory, 1000ms, dark directory, 500ms, #00ff00, (12,34,56)"
tuicolor completed '#203050'
tuicolor set red
tuicolor clear
```

`tuicolor` is an alias for `tuicolors`. State commands accept comma-separated
colors; commas inside `(r,g,b)` tuples stay part of that color. A duration after
a color sets how long it is displayed; omitted durations use 500 ms. `set`
applies the same sequence to `working`, `blocked`, and `completed`. `clear`
removes all three explicit state color settings, so their defaults take over.
It preserves the directory's base color. Use `tuicolor base blue` to set that
base, `tuicolor base random` to choose a random dark base, and
`tuicolor base clear` to remove it.

Quote a sequence when it contains `#rrggbb` or RGB tuples so the shell passes
those characters to the command unchanged.

Colors accept names from the palette in `bin/tuicolors_colors.py`,
`#rrggbb`, decimal RGB tuples, or `random` (which generates and saves a dark
color). Named palette colors are dark shades. Color expressions also include
`directory`, `dark directory`, `bright directory`, `title`, `dark title`, and
`bright title`. Prefix a dark or bright expression with `very` to apply that
shade a second time, as in `very dark directory`. Title expressions derive a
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

To set the directory state from an agent, use `tuicolors state working`,
`tuicolors state blocked`, or `tuicolors state completed`. These commands also
work when the agent was not launched through the wrapper.

## Settings and file format

Each canonical directory has its own standard YAML settings/state file. The
global JSON config at `~/.config/tuicolors/config` chooses where those files
live:

```json
{
  "perDirectory": true,
  "filename": ".tuicolors",
  "centralizedDirectory": "~/.tuicolors",
  "addToGitignore": true,
  "errorLogFile": "~/.local/state/tuicolors/errors.log"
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

The file stores both persistent settings and transient session state. For
example:

```yaml
color: '#503020'
color-working: very dark directory
color-blocked:
  - dark directory
  - very dark directory
color-completed: dark directory
errorfile: .tuicolors-errors
state: working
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

An `errorfile` path in YAML is relative to the settings/state file; an absolute
path is also accepted. Errors from the wrapper, hooks, and CLI are appended as
JSON lines. If that setting is absent, the global `errorLogFile` is used; the
default is `~/.local/state/tuicolors/errors.log`. Logging failures are printed
without hiding the original error.

## Agent hooks

The installer adds global lifecycle hooks for Codex and Claude Code. Hooks
read the harness event JSON, use its `cwd` to locate `.tuicolors`, and write a
plain `state: working`, `state: blocked`, or `state: completed` value. They do
not need wrapper environment variables, infer identity from a parent process,
or write terminal sequences.

Codex hooks are merged into `${CODEX_HOME:-~/.codex}/hooks.json`. Open `/hooks`
in Codex and trust the named `tuicolor` entries. Claude Code hooks are merged
into `~/.claude/settings.json`; accept the hook trust prompt and inspect them
with `/hooks`. Existing unrelated hooks are retained. Hooks update the state
file whether or not the harness was launched with `tuicolors run`. To apply
background changes to the terminal, launch the harness through the wrapper as
shown in [Use](#use).

The built-in event mapping sets `working` on session start, prompt submission,
and successful tool use; `blocked` on permission requests; and `completed` at
the end of a turn. Claude Code's `permission_prompt` notification also sets
`blocked`. Codex turn IDs prevent an older `Stop` event from marking a newer,
queued prompt as completed. `Stop` reports that a response ended, not that the
process exited, so explicit user-input waits need `tuicolors state blocked`
before the agent ends its turn. That explicit block survives tool-use, stop,
and session-end hooks. A new prompt clears it and sets the directory state to
`working`. When a configured color
uses a title expression, synchronous hooks query and save the current title for
the wrapper. Wrapped terminals in one directory follow the same state. The
wrapper re-sends the selected background every second while the harness runs.

Codex supports `SessionStart`, `UserPromptSubmit`, `PermissionRequest`,
`PostToolUse`, and `Stop` hooks. Claude Code supports those lifecycle points
and a `Notification` matcher for `permission_prompt`. Hook behavior varies by
harness version; review the installed event names against the harness's hook
reference. Another local harness can run `tuicolors hook` with a compatible
JSON event on stdin or invoke `tuicolors state <status>` from a native hook.

Add a short rule to Codex's global `AGENTS.md` and Claude Code's global
`CLAUDE.md`. Add this compact instruction so the agent knows how to use it:

```text
For tuicolors colors, run `tuicolors <working|blocked|completed> <color sequence>` from the target directory; use `tuicolors set <sequence>` for all states, `tuicolors clear` for defaults, and `tuicolors base <color>` for the directory base. Before ending a turn that needs user input or approval, run `tuicolors state blocked`. That block survives stop hooks; the next prompt sets working.
```

## Adapters and compatibility

Terminal selection and output live in `bin/tuicolors_platforms`. The wrapper
currently selects only the macOS Ghostty OSC adapter. To add a terminal, add an
adapter implementing `set_background(fd, color)`, using the inherited TTY file
descriptor and the terminal's supported control interface. Add an OS selection
path in `terminal_adapter.py` when necessary. For Linux or Windows, implement
and verify descriptor handling, signal behavior, and terminal protocol before
claiming support. The existing `linux.py` and `windows.py` are explicit
unsupported stubs.

V2 reads the v1 `.tuicolor` value as the saved base when the new YAML `color`
key is absent. It does not delete or migrate the old file automatically. The
v1 global config remains at `~/.config/tuicolors/config`; its
`perDirectory`, `filename`, `centralizedDirectory`, `addToGitignore`, and
`errorLogFile` choices continue to control where the new YAML file lives and
where errors are logged. V2 uses directory-derived defaults and wrapped
session-state colors, with optional actual-title expressions for state colors.

## Tests

Install the Python dependency into a temporary project environment, then run
the suite:

```sh
python3 -m venv ./tmp/tuicolors-test
./tmp/tuicolors-test/bin/python -m pip install -r requirements.txt
./tmp/tuicolors-test/bin/python -B -m unittest discover -s test -v
```
