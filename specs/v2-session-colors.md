# tuicolors v2: wrapped agent session colors

Status: draft. Color precedence records the ruling on IDD question
[0857169490138f59349750d67a12add0884ff9cdcf674478b6815bc961b](https://interrogation.dev/?repo=debonet%2Ftuicolors&branch=main).
The YAML requirement records IDD thought
5f67c65686eaf89db7e24afa0fda6c352e847e4c59da6b774414c82bfe7798ea. Sequence
timing follows IDD answer
`e0ae73225798dbfa22ca88d263b2eb0ba614f2981d2607ded3548f6fefcd33bd`.
IDD answer
`a8fc3b2784a911c2c20b1c46426bd672c4782d3c48e966bdd1b70d2c99b750a5` rules
that title expressions use the actual terminal title.

## Purpose

Make the terminal background show the current state of a local coding-agent
session. `tuicolors run` launches the agent as a child process and keeps the
interactive terminal handle. Hooks and explicit CLI commands update the
directory's settings/state file; the wrapper monitors that file and writes
the corresponding background sequence to its inherited terminal. Normal
state hooks do not infer a terminal from process ancestry. When a configured
color uses a title expression, a synchronous hook asks the terminal adapter
for the current title and records it in the settings/state file.

The first adapter is Ghostty on macOS. It uses OSC 11 to set the background
and OSC 111 to restore the terminal's configured background. It does not use
AppleScript. Linux, Windows, and other terminals remain unsupported until
their adapters are implemented and verified.

## CLI behavior

- `tuicolors run codex [args...]` and `tuicolors run claude [args...]` launch
  the named harness with the supplied arguments unchanged.
- Before launching, the wrapper creates a random run ID, exports it with the
  absolute state-file path for heartbeat tracking, registers an initial
  `working` state, and starts monitoring. It passes through stdin, stdout,
  stderr, signals, and the child exit status.
- `tuicolors state working|blocked|completed` changes the state belonging to
  the current directory. It works inside or outside a wrapped run and never
  guesses the agent from a parent PID.
- `tuicolors working|blocked|completed <sequence>` sets a state's persistent
  color sequence. `tuicolors set <sequence>` applies the same sequence to all
  three states. `tuicolors clear` removes all explicit state color keys and
  restores their defaults, preserving a configured base color and live state
  entries. `tuicolors base <color>` sets that directory's persistent base;
  `tuicolors base clear` removes it.
- Sequences are comma-separated color expressions with optional durations in
  milliseconds after each color. Commas inside RGB tuples are not separators.
  Omitted durations default to 500 ms. A single color with no duration is a
  static state color.
- On child exit, the wrapper sets the shared directory state to `completed`,
  removes its heartbeat entry, and leaves the completed color visible.

## Session identity and stale entries

The wrapper creates a UUID for each local run and passes it to the harness as
an environment variable for heartbeat tracking. Lifecycle hooks do not depend
on wrapper environment variables: they read the event's `cwd` and write a
plain `state` value into that directory's `.tuicolors` file. This lets hooks
work when the harness does not preserve custom environment variables.

Each wrapper heartbeat has a lease timestamp so a monitor can detect stale
runs. Lifecycle state is a single `state` value shared by all runs in the
directory. Normal exit and handled signals set it to `completed`.

## `.tuicolors` file

Use standard UTF-8 YAML. The file separates persistent per-directory
configuration from transient run entries. A missing base color defaults to
`directory`, derived from the directory name. A saved `color` value overrides
that base. State colors default to expressions based on the base color:

```yaml
color-working: very dark directory
color-blocked:
  - dark directory
  - very dark directory
color-completed: dark directory
errorfile: .tuicolors-errors
state: working
```

Retain the v1 global configuration choice that selects where each directory's
YAML file lives. The default is an adjacent `.tuicolors` file. In centralized
mode, use `~/.tuicolors/settings-<safe-absolute-directory>-<path-hash>.yml`;
replace `/` and every character outside `[A-Za-z0-9._-]` with `-`, then append
the first eight hex digits of SHA-256 of the canonical absolute path to prevent
sanitization collisions. This remains one file per canonical directory,
including its transient run states. The global
`~/.config/tuicolors/config` controls `perDirectory`, the adjacent filename,
the centralized directory, gitignore behavior for adjacent files, and fallback
error logging.

The IDD ruling is that each file configures only its own directory; omitted
state colors derive from that directory's base. A persistent base color does
not suppress state changes. `working` uses `very dark directory`, `completed`
uses `dark directory`, and `blocked` alternates between `dark directory` and
`very dark directory`.
The `very` prefix applies a dark or bright shade a second time. Each color in a
sequence is followed optionally by its dwell time in milliseconds. An omitted
time uses 500 ms. For example,
`[red, blue, 1000, green, 3000, white]` shows red for 500 ms, blue for 1000 ms,
green for 3000 ms, and white for 500 ms, then repeats. A scalar color does not
animate. This sequence syntax applies to working, blocked, and completed.

Writers acquire a sidecar lock, update the current YAML document, write a
temporary file, and atomically replace `.tuicolors`. This preserves other
agents' states and settings during concurrent CLI and hook updates. Unknown
YAML keys are preserved. Invalid YAML, colors, or states leave the existing
file intact and are reported through `errorfile`.

Accepted colors are case-insensitive names, `#rrggbb`, and decimal RGB tuples
`(r,g,b)` with each channel from 0 through 255. Names with spaces such as
`dark red` are accepted. All forms normalize to lowercase hex before sending
them to the terminal adapter. The documented name table and dark defaults
must be shared by the CLI and monitor.

The default directory color uses the first A–Z letter of the directory name
and the existing letter-to-dark-color map. `dark directory` and `bright
directory` apply documented luminance adjustments while preserving hue.
`title`, `dark title`, and `bright title` use the actual terminal title and the
same letter map. The Ghostty adapter obtains the title using `CSI 21 t` and
parses the terminal's `OSC l` response. Ghostty requires `title-report = true`
in its configuration; it is disabled by default for security. If title
reporting is unavailable, log the error and fall back to the directory color.
Any `color-<state>` may be a YAML sequence; the entries repeat while that state
is active. A number after a color is its dwell time in milliseconds. The
default blocked sequence uses 500 ms per color.

## Hooks and state transitions

Hook commands read the event JSON, resolve the state file from `cwd`, and write
`state: working`, `state: blocked`, or `state: completed` directly. They do
not need the wrapper's run ID or state-file environment variables. The wrapper
is the only process that writes background control sequences.

| Agent event | State action |
| --- | --- |
| Session start / resume | `working` |
| User prompt submitted | `working` |
| Permission is waiting for user approval | `blocked` |
| Successful tool use after approval | `working` |
| Agent response/turn ends | `completed` |
| Harness session ends | `completed` |
| Wrapper process exits | `completed` |

Codex provides `session_id`, `cwd`, `hook_event_name`, `PermissionRequest`,
`UserPromptSubmit`, `Stop`, `Interrupt`, and `SessionEnd` hook events. Claude
Code provides the same stable session ID and has `PermissionRequest`,
`Notification` (including `permission_prompt`), `UserPromptSubmit`, `Stop`,
`Interrupt`, `StopFailure`, and `SessionEnd`. `Stop` means the agent finished
a response/turn, not that its CLI process exited. A hook cannot reliably
infer from `Stop` whether the response is a final completion or a question
for the user. The agent must explicitly run `tuicolors state blocked` before
ending a turn that is waiting for user input. This explicit block survives
tool-use, stop, and session-end hooks. The next submitted prompt clears it and
sets the state back to `working`.

Completion hooks only transition `working` to `completed`; they leave both
`blocked` and `completed` unchanged.

Codex prompt and stop hooks include `turn_id`. Store the newest submitted
turn and ignore a `Stop` event for an older turn, so a queued prompt stays
`working`. Ignore hook writes that began before a newer event but finished
later. Monitor heartbeat renewal must update only the timestamp, never rewrite
state from a stale read. Re-send the selected background at least once per
second while the harness runs to restore it after terminal UI redraws.

The installer configures lifecycle hooks for Codex and Claude Code. Codex
project hooks must be trusted in `/hooks`; Claude Code hooks must be accepted
through its workspace trust flow. Other harnesses can use the same `state`
command from their native lifecycle hooks.

## Terminal adapters

The core parses colors and selects a semantic background from file settings
and state. A terminal adapter receives the wrapper's terminal file descriptor
and a normalized RGB color, and exports operations to set and reset the
background. It must verify that the descriptor is a TTY. The macOS Ghostty
adapter sends OSC 11 for a color and OSC 111 for reset. When title expressions
are used, its synchronous hook query sends `CSI 21 t` and consumes the
terminal's `OSC l` response from `/dev/tty`. Keep OS- and terminal-specific
behavior inside adapters; do not claim support until an adapter and its
behavioral checks exist.

## Errors

The default error path is `.tuicolors-errors` beside the state file. A
relative `errorfile` path is resolved beside `.tuicolors`; an absolute path
is also accepted. Monitor, hook, and CLI errors are appended with a timestamp,
run ID when known, event when known, and original error text. Logging failure
is reported to stderr but never replaces the original failure.

## V1 compatibility

- If `.tuicolors` has no persistent `color`, read the v1 `.tuicolor` file as
  the saved directory color. A new `color` key takes precedence. Do not delete
  or rewrite `.tuicolor` automatically.
- Preserve existing `~/.config/tuicolors/config` settings, including the
  configured legacy filename, gitignore preference, and error log path.
  Document how those settings map to v2's file and `errorfile` behavior.
- With no saved color or active state, the wrapper restores the terminal's
  configured background. Title-letter coloring remains available explicitly
  through `title`, `dark title`, and `bright title` expressions.
- Upgrade installation replaces old direct-color hooks with state-writing
  hooks and installs the wrapper and terminal adapter.

## Acceptance criteria

- Lifecycle hooks write the plain `state` key without depending on wrapper
  environment variables; all wrapped terminals in one directory follow it.
- Two concurrent state/color writers do not erase each other's changes.
- Each supported color form parses to the expected RGB hex value; invalid
  input leaves files unchanged and reaches the configured error log.
- Prompt submission changes state to `working`; permission waits can change
  it to `blocked`; end-of-turn changes it to `completed`; a new prompt changes
  it back to `working`.
- Normal exit and handled signals remove the run state and restore the
  selected base/default background. Expired state is cleaned without relying
  on PID identity.
- Hooks do not infer a terminal from process ancestry or write background
  sequences. The optional, opt-in title lookup is isolated in the terminal
  adapter and consumes its response synchronously.
- Only Ghostty on macOS is reported as implemented until another adapter is
  completed and verified.
