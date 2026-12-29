# Session State

Statement ids: complete

## State file

* {#s-tc0116 <arch} The state file is separate from configuration.
* {#s-tc0117 <arch} State writers use a lock to serialize read-modify-write updates.
* {#s-tc0118 <arch} State writers replace the state file atomically.
* {#s-tc0119 <arch} State entries associate an app name and a session ID with a state string.
* {#s-tc0120 <arch} Session IDs are unique within an app's entries, allowing different apps to use the same session ID.
* {#s-tc0194 <arch} Session state writes use only the separate v3 state file.
* {#s-a5v8ph <arch} A state update rejects a state file containing malformed YAML and leaves the file unchanged.

```yaml
states:
- zsh:
  - '4021': working-telnet
- codex:
  - example-session: working
```

## Effective app state

* {#s-tc0121 <arch} Apps can report custom state names, and status selectors can assign them colors.
* {#s-j4f9qx <arch,m-v4r7xz} The monitor uses the foreground application's reported state when available and the current supported interactive shell's own state.
* {#s-tc0124 <arch} Applicable states are ordered by priority from blocked to error, custom, app working, shell working, and completed.
* {#s-tc0125 <arch} The most recently updated session wins ties within the same priority.
* {#s-tc0126 <arch} With no entries, the monitor displays completed.

## Session commands

* {#s-tc0156 <arch} `tuicolors state [--app APP] [--session ID] STATE` sets the selected session's state.
* {#s-tc0159 <arch} `tuicolors state --clear` removes the selected session's entry.
