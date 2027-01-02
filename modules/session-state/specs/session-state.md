# Session State

Statement ids: complete

## State file

* {#s-tc0116 <arch} The state file is separate from configuration.
* {#s-tc0117 <arch} State writers use a lock to serialize read-modify-write updates.
* {#s-tc0118 <arch} State writers replace the state file atomically.
* {#s-v5q8kn <m-r5j8vk,m-k7v4cm} The state file contains a `states` mapping keyed by `app(APP)`, each of whose values maps `state(SESSION_ID)` to records with `state`, `pid`, `timestamp`, and `reason` fields.
* {#s-r3h7w8 <m-r5j8vk,arch} Each session record's `timestamp` represents the time of the update in UTC.
* {#s-tc0120 <arch} Session IDs are unique within an app's entries, allowing different apps to use the same session ID.
* {#s-v2f9gt <m-r5j8vk,arch} Session state writes use the app's configured state file.
* {#s-a5v8ph <arch} A state update rejects a state file containing malformed YAML and leaves the file unchanged.
* {#s-w2v9f3 <m-r5j8vk} Each state-file write includes a top-level `version` field containing the running tuicolors version.

```yaml
version: 5.0.0
states:
  app(zsh):
    state(4021):
      state: working-telnet
      pid: 4021
      timestamp: '2027-01-01T12:30:00Z'
      reason: telnet example.net
  app(codex):
    state(example-session):
      state: blocked
      pid: 8131
      timestamp: '2027-01-01T12:30:30Z'
      reason: Waiting for the project path
```

## State-file migration

* {#s-h9r5dw <m-r5j8vk,arch} Every read of an existing state file checks its version against the running major version.
* {#s-x4v6jp <m-r5j8vk,arch} When the running major version differs, each registered migration advances the document to its own target version until the document reaches the running major version.
* {#s-c9v4fk <m-r5j8vk} The migration to version 5 replaces the unversioned or version 4 state stack with an empty `states` mapping.
* {#s-w8m4kj <m-k7v4cm,arch} Reading a version 5 state file with bare session keys wraps those keys in `state(...)` under the writer lock and preserves their record values.
* {#s-b6j8qp <m-k7v4cm,s-tc0120,arch} If the same session is present in bare and wrapped form within an app, state operations report the duplicate and preserve the file.
* {#s-g6f2ra <m-r5j8vk,arch} A successful state-file migration atomically persists the new document using the same lock as state writers.
* {#s-d7qw4r <m-r5j8vk,arch} A state file with a malformed version or without a complete migration path raises an error and is preserved.
* {#s-h7w8jk <m-r5j8vk,arch} Reading an absent state file returns empty session state without creating the file.

## Session state API

* {#s-q4fx6v <m-r5j8vk,arch} `read_state_file(path, *, prune=False)` returns session records indexed first by app name and then by session ID.
* {#s-cz72k8 <m-r5j8vk,arch} A pruning read atomically removes a record when its PID has exited or now belongs to a different app.
* {#s-k6r9d3 <m-r5j8vk,arch} A pruning read also removes a record when its PID belongs to a process whose start time is later than the record's timestamp.
* {#s-jd38hw <m-r5j8vk,arch} A pruning read preserves a record when process ownership cannot be determined.
* {#s-c9f5zd <m-r5j8vk} `set_state(directory, app, session, state, reason=None, *, pid=None, keep_blocked=False)` requires a nonempty reason when setting a state.
* {#s-b8w3px <m-r5j8vk,arch} Setting a state requires a positive integer PID for the app that owns the session.
* {#s-j5h9ar <m-r5j8vk,arch} When a state write omits the PID, it uses the current record's verified owner or the nearest caller ancestor that matches the app name.
* {#s-x8c3kb <m-r5j8vk,s-tc0181} When `keep_blocked` is enabled, an existing `blocked` record is preserved in full.
* {#s-n7h2kv <m-r5j8vk,arch} Passing `None` as the state clears the addressed record using the app and session ID alone.

## Effective app state

* {#s-w3r9xs <m-r5j8vk,arch} Apps can report custom state names, and `state(...)` selectors can assign them colors.
* {#s-j4f9qx <arch,m-v4r7xz} The monitor uses the foreground application's reported state when available and the current supported interactive shell's own state.
* {#s-m8d7pk <m-j4t8rw,arch} When the shell names an individually configured foreground application and that launch has no current report from the application, state selection returns the application in the `launched` state.
* {#s-v4r8tm <m-j4t8rw,arch} When a foreground launch time is available, state selection ignores foreground reports that predate that launch.
* {#s-tc0124 <arch} Applicable states are ordered by priority from blocked to error, custom, app working, shell working, and completed.
* {#s-tc0125 <arch} The most recently updated session wins ties within the same priority.
* {#s-m4v7hw <s-tc0125,m-r5j8vk} State selection uses the individual record timestamps to compare session recency.
* {#s-tc0126 <arch} With no entries, the monitor displays completed.

## Session commands

* {#s-tc0159 <arch} `tuicolors state --clear` removes the selected session's entry.
