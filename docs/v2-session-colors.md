# tuicolors v2: per-terminal state monitors

Historical specification. See [the v3 specification](../specs/v3-shell-colors.md) for the current configuration, state files, and app integrations.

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

Change the background of each terminal window to show aggregate agent activity
for the directory whose `.tuicolors` file it monitors. The file stores shared
color settings and two runtime lists: session IDs in `working` and `blocked`.
Each window runs an independent monitor that retains its own TTY and polls the
file. The monitor never launches or wraps the harness. Hooks and explicit CLI
commands update the lists; only monitors write terminal color sequences.

The first adapter is Ghostty on macOS. It uses OSC 11 to set the background
and OSC 111 to restore the configured background. It does not use AppleScript.
Linux, Windows, and other terminals remain unsupported until their adapters
are implemented and verified.

## CLI behavior

- `tuicolors run` opens the current terminal, starts a detached monitor bound
to that TTY and the current directory's state file, then returns. It takes no
harness command and does not wrap a process. One monitor runs in each terminal
window that should change color. Starting it twice for the same TTY and state
file is idempotent.
- `tuicolors blocked <session-id>` adds an ID to the blocked list. A UUID is
recognized as a session ID; `tuicolors blocked <color-sequence>` continues to
set the persistent blocked color.
- `tuicolors state working|blocked|completed [session-id]` updates a session
list. Without an explicit ID, it uses `CODEX_SESSION_ID`. Working adds the ID
to `working` and removes it from `blocked`; blocked adds it to `blocked`;
completed removes it from `working` but preserves `blocked`.
- `tuicolors set <color>` derives state colors: completed uses the dark color,
working scales RGB by 0.5, and blocked alternates between those colors.
`directory` and `title` remain dynamic expressions. A sequence passed to `set`
applies unchanged to all states. `clear` removes explicit state colors and
restores defaults. `base` sets or clears the directory base color.
- Color sequences are comma-separated expressions with optional durations in
milliseconds. Commas inside RGB tuples are not separators; omitted durations
use 500 ms.

The monitor selects one aggregate state from the two lists: any blocked ID
selects `blocked`; otherwise any working ID selects `working`; when both lists
are empty it selects `completed`. This is shared by all windows monitoring the
same file, even when several harness sessions are active concurrently.

## Session identity and stale entries

Use the harness event's `session_id` (or `CODEX_SESSION_ID` for an explicit
shell command) as the list value. A prompt submission adds the ID to
`working` and removes it from `blocked`. A done/interrupt hook removes it from
`working` only. Thus an explicitly blocked session remains blocked after its
turn ends. The next prompt clears its blocked entry. A session-end hook removes
the ID from both lists.

Do not pass a run ID through a Codex `--config` override. Codex excludes such
launches from shared app-server use, which can create competing owners for a
resumed conversation. The `run` command only starts the terminal monitor.
Codex hooks update the file from event JSON and do not need a run ID, TTY
lookup, or process ancestry.

## `.tuicolors` file

Use standard UTF-8 YAML. The file separates persistent per-directory
configuration from transient state lists. A missing base color defaults to
`directory`, derived from the directory name. A saved `color` value overrides
that base. State colors default to expressions based on the base color:

```yaml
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

Retain the v1 global configuration choice that selects where each directory's
YAML file lives. The default is an adjacent `.tuicolors` file. In centralized
mode, use `~/.tuicolors/settings-<safe-absolute-directory>-<path-hash>.yml`;
replace `/` and every character outside `[A-Za-z0-9._-]` with `-`, then append
the first eight hex digits of SHA-256 of the canonical absolute path to prevent
sanitization collisions. This remains one file per canonical directory,
including its transient state lists. The global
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

Hook commands read the event JSON and resolve the state file from its `cwd`.
They update only the session identified by the event `session_id`:

| Agent event | List action |
| --- | --- |
| `UserPromptSubmit` | Add ID to `working`; remove it from `blocked` |
| `Stop` or `Interrupt` | Remove ID from `working` only |
| `SessionEnd` | Remove ID from both lists |
| `SessionStart` | Inject instructions for explicit blocked state; do not mutate lists |

Permission requests do not implicitly mark the whole directory blocked. The
agent explicitly runs `tuicolors blocked "$CODEX_SESSION_ID"` before ending a
turn while waiting for user input. The done hook leaves that ID in `blocked`.
A later prompt clears it and adds the ID to `working`.

Codex hooks are installed for `SessionStart`, `UserPromptSubmit`, `Stop`,
`Interrupt`, and `SessionEnd`. Claude Code uses the matching lifecycle events
it supports. Remove this integration's old `PermissionRequest` and
`PostToolUse` hooks so they do not add extra state transitions. Hooks never
start a daemon or write terminal output.

Concurrent list writes use a sidecar lock and atomic file replacement. List
updates are idempotent and preserve other sessions' IDs. Color configuration
commands touch only `color-*` and `color` keys. Each terminal monitor reads the
lists independently and reasserts its chosen background at least once per
second after TUI redraws.

## Terminal adapters

The core parses colors and selects a semantic background from file settings
and the aggregate lists. `tuicolors run` opens the current terminal and passes
its TTY file descriptor to a detached monitor. The monitor verifies and retains
that descriptor; it does not discover harness terminals through process
ancestry. The macOS Ghostty adapter sends OSC 11 for a color and OSC 111 for
reset. When title expressions are used, the monitor queries its own terminal
for the title. Keep OS- and terminal-specific behavior inside adapters; do
not claim support until an adapter and its behavioral checks exist.

## Errors

The default error path is `.tuicolors-errors` beside the settings file. A
relative `errorfile` path is resolved beside `.tuicolors`; an absolute path
is also accepted. Monitor, hook, and CLI errors are appended with a timestamp,
session ID when known, event when known, and original error text. Logging failure
is reported to stderr but never replaces the original failure.

## V1 compatibility

- If `.tuicolors` has no persistent `color`, read the v1 `.tuicolor` file as
  the saved directory color. A new `color` key takes precedence. Do not delete
  or rewrite `.tuicolor` automatically.
- Preserve existing `~/.config/tuicolors/config` settings, including the
  configured legacy filename, gitignore preference, and error log path.
  Document how those settings map to v2's file and `errorfile` behavior.
- With no active IDs, the monitor displays the completed color. Title-letter
  coloring remains available explicitly through `title`, `dark title`, and
  `bright title` expressions.
- Upgrade installation replaces old runtime hooks with list-writing hooks and
  installs the terminal monitor and adapter.

## Acceptance criteria

- `tuicolors run` starts a daemon in the current TTY and does not launch a
  harness or pass arguments to Codex.
- Prompt submission adds its event session ID to `working` and removes it from
  `blocked`; done hooks remove only `working`; session-end hooks remove from
  both lists.
- `tuicolors blocked <session-id>` updates the same list used by hooks.
- Any blocked session selects blocked colors; otherwise any working session
  selects working colors; empty lists select completed colors.
- Concurrent state and color writers do not erase each other's changes.
- Each supported color form parses to the expected RGB value; invalid input
  leaves files unchanged and reaches the configured error log.
- Multiple monitors in separate terminal windows can read the same file and
  apply the same aggregate state to their own TTYs.
- Only Ghostty on macOS is reported as implemented until another adapter is
  completed and verified.
