# CLI and Integrations

Statement ids: complete

## Starting the terminal monitor

* {#s-g4pb2t <arch,m-m7nj2b} The CLI selects a registered adapter for the current terminal when starting a monitor.
* {#s-tc0132 <arch} `tuicolors` and `tuicolors run` start the monitor and return.

## Theme picker

* {#s-k3qy6f <m-r4h8zk} `tuicolors pick theme` opens an interactive list of installed themes.
* {#s-y5rc8m <m-r4h8zk} The picker lists previously used themes in descending order of last use, followed by unused themes.
* {#s-w2gv9n <m-r4h8zk} The picker orders unused themes and themes tied for last use alphabetically.
* {#s-j9cw3m <m-rw7g2h} `tuicolors pick theme [PATTERN]` filters installed theme names by a case-sensitive shell glob when a pattern is supplied.
* {#s-u8pb2h <arch,m-rw7g2h} The picker uses all installed themes when the optional pattern is omitted.
* {#s-n5zx7f <arch,m-rw7g2h} The picker lists matching themes in the normal recent-use and alphabetical order.
* {#s-v9cn5r <arch,m-rw7g2h} A picker pattern with no matches reports a no-match error before opening the picker.
* {#s-q8b2dx <arch,m-rw7g2h} A picker pattern with no matches leaves configuration and theme history unchanged.
* {#s-p8kc5r <m-r4h8zk} The up and down arrow keys move the highlight to the adjacent theme when one exists.
* {#s-c4tb8w <m-r4h8zk} The right column has separate lighter and darker previews showing the highlighted theme's foreground and background colors.
* {#s-s7c5nk <m-y6w3kn} Each variant preview with a palette shows swatches for all eight ANSI roles using their foreground and background colors.
* {#s-pd3k8n <m-y6w3kn,arch} Palette preview colors resolve theme references and use the first frame of any color pattern.
* {#s-xp4f8r <m-y6w3kn,arch} Palette previews use abbreviated role labels when the available space cannot fit full labels for both variants.
* {#s-k5r9vz <m-y6w3kn,arch} Palette previews use the terminal's ANSI colors for slots the selected theme leaves unset.
* {#s-b6xq7m <arch,m-r4h8zk} When the terminal is too narrow for both columns, the picker places the previews below the list.
* {#s-f3mn5p <m-r4h8zk} Enter applies the highlighted theme using the same configuration edit as `tuicolors set theme`.
* {#s-v6h2nd <m-y3k9fd,m-r4h8zk} The picker accepts a theme field prefixed with `dir(...)`, `app(...)`, or both in canonical order to target the same scope as the corresponding `set` command.
* {#s-x4r8kf <m-r4h8zk,arch} The theme picker accepts a trailing `in DIRECTORY` to select an existing directory's configuration.
* {#s-d7zh4n <m-r4h8zk} Escape exits the picker with configuration and theme history unchanged.
* {#s-x8tw4k <arch,m-r4h8zk} The picker restores the terminal display and input mode on exit.
* {#s-m8b5yr <arch,m-r4h8zk} If standard input or standard output is not connected to a terminal, the picker reports that a terminal is required and leaves the display unchanged.
* {#s-n6mp2v <arch,m-r4h8zk} A successful named or random `tuicolors set theme` records the applied theme's last-use time.
* {#s-g5kd7x <arch,m-r4h8zk} A successful picker selection records the applied theme's last-use time.

## Finding themes

* {#s-p4c9mv <m-p6t4jw,s-tc0103} `tuicolors find themes PATTERN` searches the installed themes and bundled default independently of the active configuration.
* {#s-a8n3qw <m-p6t4jw} A theme matches when its name, description, or a setting key or value matches the pattern.
* {#s-r7h2zx <m-p6t4jw,s-tc0074} A composed theme is searchable by settings from its resolvable constituent themes.
* {#s-m5e8bt <m-p6t4jw,arch} Theme search matches plain patterns as substrings and shell glob patterns as globs, both case-insensitively.
* {#s-k6y3dg <m-p6t4jw,s-tc0103} The command prints one YAML entry per matching theme, keyed by name in alphabetical order and valued with its description.
* {#s-w9u4pc <m-p6t4jw,arch} A search with no matches succeeds and prints an empty YAML mapping.
* {#s-v2x8mj <m-p6t4jw,arch} An unreadable theme or constituent leaves the rest of the catalog searchable, including readable settings from the containing theme.
* {#s-c7q5zr <m-p6t4jw,s-tc0115} Finding themes leaves the theme registry, configuration, session state, and theme history unchanged.

## Configuration inspection

* {#s-r3v5g8 <m-y3k9fd,arch} An ordinary value under a specific status is available for inspection in that status.
* {#s-tc0103 <arch} `tuicolors describe themes` lists installed themes and the bundled default by name and description.
* {#s-tc0104 <arch} A theme with no description displays `No description provided.`
* {#s-tc0105 <arch} `tuicolors describe theme` displays the effective palette for the current context.
* {#s-tc0106 <arch} The effective palette name comes from the latest applicable palette include and is retained by inline overrides.
* {#s-tc0107 <arch} `tuicolors describe theme NAME` displays the named installed theme's description and YAML settings.
* {#s-tc0108 <arch} A theme description may be supplied at the top level or under `theme`.
* {#s-tc0109 <arch} `tuicolors describe` prints the combined configuration for the current directory as YAML.
* {#s-tc0110 <arch} Describing the combined configuration merges compatible settings and preserves rule order where selectors overlap.
* {#s-u2v7c9 <m-v7q9jm} `tuicolors describe` exposes the included theme name as `theme.name` in its configuration scope.
* {#s-b5x8n2 <m-v7q9jm} `tuicolors describe theme.name` prints the effective theme name for the current context.
* {#s-q9p3dw <m-y3k9fd,arch} `tuicolors describe FIELD [FIELD ...]` prints the requested fields with optional dot-separated `dir(PATH)`, `app(PATTERN)`, and `status(PATTERN)` selectors in that order.
* {#s-g8v5dm <m-h6m4vs,m-n8c4yp,m-p9q6jf,arch} A scoped describe query shows the effective visual settings with independent `colors.bg` and `colors.font` members under `cursor` and `selection`.
* {#s-q5a4x8 <m-p7k2za} A scoped describe query for `palette` shows the effective ANSI palette as a mapping from color names to `bg` and `font` fields.
* {#s-k7b9x2 <m-p7k2za} A scoped describe query for an individual palette color field such as `palette.red.font` shows that field's effective color expression and frame durations.
* {#s-f5n8yk <m-v6w4np,s-q9p3dw} Describing `timeouts.idle` for an explicit base status, such as `status(blocked).timeouts.idle`, prints that status's effective idle thresholds as a YAML sequence in milliseconds.
* {#s-r6v8hj <m-h6m4vs,arch} `tuicolors shader install FILE [--replace]` stores one nonempty UTF-8 `.glsl` extension under its filename's lowercase identifier in `$XDG_CONFIG_HOME/tuicolors/shaders`, with `~/.config` as the fallback for the config home.
* {#s-f3w5pn <m-h6m4vs,arch} Installing a shader with an existing name requires `--replace`.
* {#s-q9d5vf <m-h6m4vs,arch} `tuicolors shader list` prints the installed shader names in alphabetical order.
* {#s-a7z4mt <m-h6m4vs,arch} `tuicolors shader uninstall NAME` removes only the named shader extension and leaves status rules that reference it in place.
* {#s-tc0112 <arch} A field description uses the current directory, app, and session status for omitted selectors.
* {#s-tc0113 <arch} App and status globs in field descriptions select known apps and configured status entries.
* {#s-tc0114 <arch} Describing color fields resolves the effective expressions and preserves frame durations.
* {#s-n7g3qk <m-k6r4yp,s-tc0114} A color field description represents a bounded compound pattern as a nested YAML sequence followed by its total duration in milliseconds.
* {#s-u4w9fc <m-k6r4yp,s-tc0114} A color field description writes an indefinite hold inside a sequence as `stop` after the held color or pattern.
* {#s-tc0115 <arch} Inspecting configuration leaves terminal and app state unchanged.

## Configuration commands

* {#s-v9pr6b <arch,m-m7cs8w} `set`, `color`, `statefile`, `allow-in-git`, and `reset` accept a trailing `in DIRECTORY` to select an existing directory's configuration.
* {#s-tc0129 <arch} A directory edit target expands `~` to the user's home and resolves relative paths from the command's working directory.
* {#s-b7j2fm <m-y3k9fd} Commands reject `--app` and `--dir` as configuration scope options.
* {#s-zt65cr <m-y3k9fd} `tuicolors set FIELD VALUE` accepts optional `dir(GLOB)`, `app(PATTERN)`, and `status(PATTERN)` field selectors in that order.
* {#s-e3x7qn <m-y3k9fd,arch} An omitted directory or status selector in a scoped assignment selects `*` for that scope.
* {#s-h5d9wv <m-y3k9fd} An omitted app selector in a scoped assignment selects the currently detected application when the caller is in an application session.
* {#s-y6k3jb <m-y3k9fd} An omitted app selector in a scoped assignment selects `*` when the caller is in a shell.
* {#s-t8z4mc <m-y3k9fd,arch} An explicit field selector takes precedence over the default for that scope.
* {#s-a9m5gt <m-y3k9fd,arch} `tuicolors set` treats fields with explicit selectors as configuration assignments regardless of any similarly named shorthand.
* {#s-kr83bf <m-y3k9fd,arch} `tuicolors set theme NAME` applies the theme across applications in the selected directory scope, with optional `dir(...)` and `app(...)` prefixes on `theme` to target a narrower scope.
* {#s-mq84dy <m-y3k9fd,arch} Theme selection accepts directory and app selectors without a status selector.
* {#s-ad9v4k <m-c8r5kp} `tuicolors add theme NAME` appends the named theme to the selected scope's theme stack.
* {#s-j7m2fq <m-c8r5kp,s-kr83bf,s-mq84dy} `tuicolors add` accepts the same theme field selectors and scope defaults as `tuicolors set theme`.
* {#s-y4q8vz <m-c8r5kp,s-v9pr6b} `tuicolors add theme NAME in DIRECTORY` selects an existing directory's configuration using the same target resolution as `tuicolors set`.
* {#s-t9e6bh <m-c8r5kp,s-n6mp2v} A successful `tuicolors add theme` records the applied theme's last-use time.
* {#s-tc0141 <arch} `tuicolor set color bg|font COLOR` applies the selected app's preset for that channel.
* {#s-tc0142 <arch} `tuicolor set color bg|font STATE COLOR` sets the selected state's rule for that channel.
* {#s-p7mj3v <arch,m-y4dt5c} `tuicolors set STATE COLOR` sets the background rule for a built-in state name, a shell command state, or a state glob.
* {#s-p4f6kc <m-y3k9fd,m-v4r7xz,arch} Color presets select their rules using the detected supported app or shell, with zsh as the fallback, and use the assignment's app scope as the write target.
* {#s-f8z3bh <m-y3k9fd,m-s8zp4q} `tuicolors set colors` aliases color shorthand when given a plain color request and assigns the `colors` field when given a YAML mapping or theme-variant reference.
* {#s-f84n2p <m-s6j3cx} `tuicolors clear FIELD` removes the addressed local configuration field using the same selector order and scope defaults as a `set` field assignment.
* {#s-b29ax6 <m-s6j3cx,s-v9pr6b} `tuicolors clear FIELD in DIRECTORY` selects an existing directory in the same way as `set`.
* {#s-d8z7qh <m-v6w4np,s-zt65cr} `tuicolors set` accepts a status-scoped `timeouts.idle` assignment such as `tuicolors set 'app(codex).status(blocked).timeouts.idle' '[30000]'`.
* {#s-u7p3xa <m-v6w4np,s-f84n2p} `tuicolors clear` removes a status-scoped `timeouts.idle` assignment so inherited thresholds apply again.
* {#s-tc0147 <arch} `tuicolors reset [DIRECTORY]` and `tuicolors reset in DIRECTORY` reset the selected configuration, defaulting to the current directory when omitted.
* {#s-tc0148 <arch} A reset targeting the user's home restores the bundled home configuration and the defaults for installed app integrations.
* {#s-tc0149 <arch} A reset targeting any other existing directory writes an empty `.tuicolors`.
* {#s-tc0150 <arch} Reset replaces the configuration atomically.
* {#s-tc0151 <arch} Reset preserves hooks, themes, and state files.
* {#s-tc0152 <arch} `tuicolors allow-in-git [true|false]` sets the selected configuration's Git policy, with an omitted argument opting in.
* {#s-ht8p5r <m-m7cs8w} The CLI rejects the top-level commands `setcolor` and `setcolors`.

## Session commands

* {#s-d9s4ra <m-s6j3cx} `tuicolors set state.app(APP).session(ID) STATE` stores the supplied state string for the addressed app and session.
* {#s-g7xc21 <m-s6j3cx} `tuicolors clear state.app(APP).session(ID)` removes the addressed session entry.
* {#s-z9md5v <m-s6j3cx} An empty `session()` selector in a state address uses the parent process ID.
* {#s-d3cev8 <m-s6j3cx} A nonempty session selector in a state address is used as the exact session ID.
* {#s-r9vp6q <m-s6j3cx,s-tc0194} `set` and `clear` use the addressed app's configured state file for state addresses, with any `in DIRECTORY` argument selecting the app's working directory for state-file resolution.
* {#s-cj62qs <m-s6j3cx,arch} A `set` or `clear` path beginning with `state.` must have the complete `state.app(APP).session(ID)` form with a nonempty app and no trailing field, or the command reports an error without making a change.
* {#s-tc0157 <arch} The state command defaults the app to the parent process's command name.
* {#s-tc0158 <arch} The state command defaults the session ID to the parent process's PID.
* {#s-r7m4jp <m-y3k9fd,arch} `tuicolors state --app APP` identifies the app whose session is being reported.

## Installation

* {#s-tc0160 <arch} `tuicolors install APP` and `tuicolors uninstall APP` manage only the selected app's integration.
* {#s-q6k3rv <arch} The CLI discovers application integrations by module name in the installed application package, including independently supplied modules, and dispatches each app command to its matching module.
* {#s-f7z3wk <m-y4c8nk} Direct app installation and interactive setup automatically register the app package's bundled `theme` or `theme.yml` under `app_<app>` and add one top-level include to the home configuration.
* {#s-j6t8ra <m-y4c8nk,arch} App installation leaves the home theme configuration alone when the selected app ships no theme.
* {#s-p3n8kr <m-y4c8nk,arch} Home reset restores a bundled theme for an app that reports its integration installed or, when the app has no installation check, has a top-level app theme include in the previous home configuration.
* {#s-k9r4dw <arch,m-v4r7xz} The checkout installer and `tuicolors setup` create the bundled home configuration when `~/.tuicolors` is absent.
* {#s-tc0162 <arch} The bundled home configuration includes the default palette and assigns its darker variant to completed and lighter variant to working.
* {#s-tc0163 <arch} The bundled home configuration uses 80% red for the error background.
* {#s-tc0164 <arch} The bundled home configuration uses the directory-local `.tuicolors-state` file.

## Terminal capability warnings

* {#s-p7t4j2 <m-p7k2za,arch} A successful theme installation warns on standard error for each unsupported wallpaper or shader effect specified by an installed theme, including effects in resolvable constituent themes and themes installed from a pack.
* {#s-y6h9v2 <m-p7k2za,arch} A successful shader installation warns on standard error when Tuicolors cannot apply shaders in the current terminal.
* {#s-t5y4c8 <m-p7k2za,arch} Each warning identifies the current terminal and the unsupported feature.
* {#s-r6j4x9 <m-p7k2za,arch} Installation suppresses repeat warnings for the same terminal kind and feature across invocations, using the user state under `$XDG_STATE_HOME/tuicolors` or `~/.local/state/tuicolors` when `XDG_STATE_HOME` is unset.
* {#s-m9n4x7 <m-p7k2za,arch} Installation issues no capability warning when the current terminal kind cannot be determined or its selected adapter can apply the installed effect.

## Integration setup

* {#s-e8r4nk <m-v4r7xz} `tuicolors setup` offers app support for `[A]ll / [s]elected / [n]one` when it detects at least one supported app.
* {#s-a9f3dp <m-v4r7xz} Setup detects Codex, Claude Code, zsh, tcsh, Bash, and fish using their normal user configuration locations or available executables.
* {#s-o6j8wr <m-v4r7xz} The `all` choice installs each detected integration.
* {#s-b9p6dv <m-v4r7xz} The `selected` choice asks `[Y]es/[n]o` individually for each detected integration and installs only those accepted.
* {#s-f5x9rv <arch,m-v4r7xz} Setup accepts menu shortcuts case-insensitively and defaults to yes at an individual prompt.
* {#s-k8v2zr <arch,m-v4r7xz} Setup leaves app startup files and hooks untouched when all integrations are declined, no supported apps are detected, or a terminal is unavailable.
* {#s-h3f6wb <arch,m-v4r7xz} Each integration's install and uninstall commands preserve unrelated shell startup statements and application hooks.
* {#s-z9x7c2 <m-v4r7xz,m-p7k2za,arch} Setup preserves an existing home configuration.
* {#s-y8z5g4 <m-v4r7xz,m-v7q9jm,arch} Setup registers missing bundled themes, including the themes in the Visual Styles Theme Pack.
* {#s-q8m3v6 <m-p7k2za,arch} When a previously installed theme's parsed content equals a current bundled theme with only its ANSI palettes omitted, setup updates it to the current bundled theme.
* {#s-z7n5x4 <m-p7k2za,m-v4r7xz,arch} Automatic theme registration preserves an installed theme if the corresponding bundled theme has additional differences beyond the ANSI palette additions, or if the corresponding theme is absent from the bundle.

## Additional shell integrations

* {#s-d9v4ny <arch,m-v4r7xz} Bash, fish, and tcsh integrations start the monitor at interactive startup in a supported terminal and publish their working directory.
* {#s-w7r2vn <arch,m-v4r7xz} Bash, fish, and tcsh integrations report working when a command starts and completed or error according to its exit status.
* {#s-z8m6yk <m-e5c7az} The shell startup entry resolves the setup script from the corresponding shell integration package through the installed CLI.

## Claude Code integration

* {#s-x8c6jm <arch,m-v4r7xz} The Claude Code integration uses the hook's session ID and working directory to report working on prompt submission, completed on stop, and clear the session on session end.
* {#s-x4y9cw <arch,m-v4r7xz} The Claude Code integration reports blocked on a permission request and working when a tool completes or fails.
* {#s-v7q3fp <arch,m-v4r7xz} Claude Code hook commands write no instructions or decisions to the agent.

## Command documentation

* {#s-p3fx9a <m-h2r9kv} `tuicolors --help` lists the public commands with short descriptions.
* {#s-z4th8n <m-h2r9kv} The top-level help synopsis and command list exclude private entry points.
* {#s-vx7d4m <m-h2r9kv} Each public command and nested subcommand accepts `--help` and displays its supported invocation forms and options.
* {#s-k8q3zn <arch,m-h2r9kv} A valid help request exits successfully without executing the selected command.
* {#s-j6w2pb <m-h2r9kv} Help for a command that accepts a configuration edit target describes the `in DIRECTORY` form.
* {#s-c7m4rg <arch,m-h2r9kv} Top-level help identifies the `tuicolor` alias and the installed manual pages.
* {#s-yr5j82 <m-h2r9kv} The section 1 `tuicolors` manual page documents the public command syntax, option defaults, and examples.
* {#s-w3kt8n <m-h2r9kv} The section 5 `tuicolors` manual page documents configuration locations, precedence, rule syntax, color expressions, and the state file format.
* {#s-k2j8vr <m-k6r4yp,s-w3kt8n} The section 5 `tuicolors` manual page documents how a total duration bounds a nested color pattern or reference while preserving its internal frame timing.
* {#s-j7m4qh <m-k6r4yp,s-w3kt8n} The section 5 `tuicolors` manual page documents `stop` and illustrates a bounded nested hold followed by an indefinite hold.
* {#s-a9b3wn <m-k6r4yp,s-yr5j82} The section 1 `tuicolors` manual page shows how to pass a nested color pattern with a duration and `stop` as one quoted configuration value.
* {#s-e6p9nv <m-k6r4yp,s-vx7d4m} The help for `tuicolors set` mentions that scoped color fields accept nested YAML patterns with millisecond durations and `stop`.
* {#s-n4g6zt <m-y3k9fd} The section 5 `tuicolors` manual page describes the canonical `dir(...)`, `app(...)`, and `status(...)` configuration hierarchy.
* {#s-zw6c8n <m-y3k9fd} The section 5 `tuicolors` manual page describes the recognized configuration variables, including terminal colors, cursor, selection, title, wallpaper, shader, state file, theme, include, and Git policy.
* {#s-d7r9k3 <m-p7k2za} The section 5 `tuicolors` manual page documents named ANSI palette entries, their `bg` and `font` fields, and how they map to the terminal's shared indexed colors.
* {#s-u6c4x2 <m-p7k2za} The section 5 `tuicolors` manual page documents whole-variant status animation and references to paired palette values.
* {#s-c8m3va <m-w4c8qp,s-w3kt8n} The section 5 `tuicolors` manual page explains how to configure `status(blocked-interacted)` for terminal input during the blocked state.
* {#s-q7m4vf <m-n5w8fz,s-w3kt8n} The section 5 `tuicolors` manual page explains that activity display rules match the displayed name, so `status(blocked)` does not match `blocked-interacted`.
* {#s-n6j8rx <m-n5w8fz,s-w3kt8n} The section 5 `tuicolors` manual page illustrates sharing colors through `status(blocked*)` and overriding an individual field with a later rule for `status(blocked-interacted)`.
* {#s-b6v9fk <m-w4c8qp,m-y8r5jw,s-w3kt8n} The section 5 `tuicolors` manual page documents the idle display status suffixes `-idle`, `-idle-1`, and subsequent numbered suffixes before the first observed keypress.
* {#s-r5k3bw <m-y8r5jw,s-w3kt8n} The section 5 `tuicolors` manual page documents the idle display status suffixes `-interacted-idle`, `-interacted-idle-1`, and subsequent numbered suffixes after a keypress in the current reported status.
* {#s-c4m9kx <m-h4z8pk,s-w3kt8n} The section 5 `tuicolors` manual page explains that before terminal input, the timeout schedule uses rules matching the reported status throughout its idle levels.
* {#s-v7r2nj <m-h4z8pk,s-w3kt8n} The section 5 `tuicolors` manual page explains that after terminal input, the timeout schedule uses rules matching the reported status with `-interacted` appended throughout its idle levels.
* {#s-q6k2nm <m-w4c8qp,m-v6w4np,s-w3kt8n} The section 5 `tuicolors` manual page shows how to configure the `timeouts.idle` list as a global or scoped setting, including a timeout for a specific base status.
* {#s-h3p8wz <m-h4z8pk,s-w3kt8n} The section 5 `tuicolors` manual page illustrates setting `timeouts.idle` independently under `status(blocked)` and `status(blocked-interacted)`.
* {#s-f6t2nr <m-w8j3hz,s-w3kt8n} The section 5 `tuicolors` manual page illustrates using `status(blocked*): {timeouts: {idle: [1, 2, 3, 4]}}` to share an idle schedule before and after input.
* {#s-r4v8bc <m-v6w4np,s-w3kt8n} The section 5 `tuicolors` manual page explains that an explicit empty status timeout list disables inherited idle thresholds for the matching status.
* {#s-h6v3qf <m-w4c8qp,s-w3kt8n} The section 5 `tuicolors` manual page explains that each idle timeout is measured in milliseconds from entry into the base state in the current directory and app, or from the most recent observed terminal input in that context.
* {#s-y9d2sr <m-w4c8qp,s-w3kt8n} The section 5 `tuicolors` manual page illustrates reusing a status's settings with a rule such as `status(blocked-idle): $status(blocked)`.
* {#s-k3r8mz <m-w4c8qp,s-w3kt8n} The section 5 `tuicolors` manual page illustrates sequencing both terminal color channels through a `colors` list of theme variant references.
* {#s-j2n8v6 <m-p7k2za} The section 1 `tuicolors` manual page documents installation warnings for wallpaper and shaders on unsupported terminals.
* {#s-a9dp4w <arch,m-h2r9kv} Each manual page cross-references the other by name and section.

## zsh integration

* {#s-tc0165 <arch} The zsh integration starts the monitor during interactive shell startup.
* {#s-a6gn8x <arch,m-m7nj2b} The zsh integration uses the CLI's registered terminal support to decide whether to start a monitor.
* {#s-tc0166 <arch} The zsh integration publishes working directory changes to the monitor.
* {#s-tc0167 <m-u3h7a5} Before executing a command, the zsh integration reports `working-<command>` with the name from zsh's execution event.
* {#s-tc0168 <arch} A command that exits zero reports `completed-<command>`.
* {#s-tc0169 <arch} A command that exits nonzero reports `error-<command>`.
* {#s-tc0171 <arch} The zsh background preset uses 25% of the base color while working.
* {#s-tc0172 <arch} The zsh background preset uses 50% of the base color when completed.
* {#s-tc0173 <arch} The zsh background preset alternates completed and 50% red when blocked.
* {#s-tc0174 <arch} The zsh foreground preset uses the supplied color while working.
* {#s-tc0175 <arch} The zsh foreground preset uses 80% of the supplied color when completed.
* {#s-tc0176 <arch} The zsh foreground preset uses soft red on errors.
* {#s-tc0177 <arch} The zsh foreground preset alternates the supplied color and soft red when blocked.

## Codex integration

* {#s-tc0178 <arch} The Codex integration reads the session ID and working directory from hook event JSON.
* {#s-tc0179 <arch} The SessionStart hook supplies the command for explicitly setting blocked state.
* {#s-tc0180 <arch} The UserPromptSubmit hook writes working state.
* {#s-tc0181 <arch} The Stop and Interrupt hooks write completed while preserving explicit blocked state.
* {#s-tc0182 <arch} The SessionEnd hook removes the session entry.
* {#s-v5j7nq <m-c4p8vy} Installing the Codex integration makes the bundled `app_codex` theme available in the user theme registry before referencing it in the home configuration.
* {#s-b4r9kh <m-c4p8vy,arch} Codex integration installation preserves an existing installed `app_codex` theme.
* {#s-t6z3pc <m-c4p8vy} Codex integration installation adds its default settings to `~/.tuicolors` through one top-level `include: app_codex` entry.
* {#s-w8g5my <m-c4p8vy,arch} A newly added Codex theme include precedes existing home rules so personal overrides retain precedence.
* {#s-j2n7vd <m-c4p8vy,arch} Reinstalling the Codex integration leaves an existing top-level `include: app_codex` at its configured position.
* {#s-q5p4zk <m-c4p8vy,arch} On installation, the Codex integration removes inline blocked defaults in the home configuration that exactly match defaults generated by previous versions of the integration.
* {#s-tc0185 <arch} Installing the Codex integration preserves custom blocked colors.
* {#s-r9c7ms <m-c4p8vy,arch} Installing the Codex integration preserves the ordering of the existing personal rules in the home configuration.
* {#s-c4w8ge <m-c4p8vy,s-tc0148} A home reset with Codex hooks installed restores the `app_codex` include and makes its theme available in the user theme registry.
* {#s-q6w4mt <m-c4p8vy,arch} The bundled `app_codex` theme supplies the bundled default palette for Codex at its include position, allowing later palette rules to take precedence.
* {#s-n6p2fx <m-c4p8vy} The bundled `app_codex` theme applies the active theme's darker variant to Codex statuses matching `completed*`.
* {#s-k3t9dr <m-c4p8vy} The bundled `app_codex` theme applies the active theme's lighter variant to Codex statuses matching `working*`.
* {#s-x8m4jq <m-c4p8vy} The bundled `app_codex` theme alternates the active theme's lighter and darker variants in that order for Codex statuses matching `blocked*` unless a later rule overrides the pattern.
* {#s-g5h3nv <m-c4p8vy} The bundled `app_codex` theme applies the active theme's lighter variant to Codex's `blocked-interacted` status before its cursor color override.
* {#s-y7v2pm <m-c4p8vy} The bundled `app_codex` theme sets the first idle threshold for Codex's `blocked-interacted` status to 60000 milliseconds.
* {#s-m4c8rw <m-c4p8vy} The bundled `app_codex` theme alternates the cursor fill between red and white in that order for Codex's `blocked-interacted` status.
* {#s-f4w7jt <m-c4p8vy} The bundled `app_codex` theme alternates the active theme's lighter and darker variants in that order for Codex's `blocked-interacted-idle` status.
* {#s-tc0186 <arch} The Codex background preset uses 10% of the supplied color while working.
* {#s-tc0187 <arch} The Codex background preset uses 20% of the supplied color when completed.
* {#s-g6m4xz <m-ks9hj2} The Codex background preset alternates completed followed by working when blocked.
* {#s-tc0189 <arch} The Codex foreground preset uses the supplied color while working.
* {#s-tc0190 <arch} The Codex foreground preset uses 80% of the supplied color when completed.
* {#s-s8v5kp <m-ks9hj2} The Codex foreground preset alternates completed followed by working when blocked.

* {#s-tc0098 <arch} Setting a theme to `random` selects from installed themes, saves the selected name, and prints it.

* {#s-d7wq4m <arch,m-y4dt5c} A variable assignment parses its value as YAML.
* {#s-f4sy8x <arch,m-y4dt5c} A variable assignment reads a leading hexadecimal color such as `#123456` as a color expression.
