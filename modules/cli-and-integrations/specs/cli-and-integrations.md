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
* {#s-g4n7xq <m-b7p9tg,m-f9q2vd} The lighter and darker panels divide all terminal rows from the first row to the last, giving the lighter panel the extra row when the terminal height is odd.
* {#s-s7c5nk <m-y6w3kn} Each variant preview with a palette shows swatches for all eight ANSI roles using their foreground and background colors.
* {#s-r6k9qn <m-t3q8ny,m-w4n8jc} Each ANSI role is shown as one swatch five rows high and 30 columns wide in that role's background color.
* {#s-t5v8fb <m-t3q8ny,m-y6w3kn} Each swatch shows the full name of its ANSI role centered on the patch in that role's foreground color.
* {#s-v8j3bw <m-b7p9tg} When full-size swatches fit, the grid spaces them evenly on both axes and leaves at least two panel background rows or columns around every swatch.
* {#s-c8v4nh <m-w4n8jc,arch} When the swatches require more room than the preview provides, left and right arrows navigate palette pages for both variants while preserving the full swatch dimensions and margins.
* {#s-y5p7dg <m-w4n8jc,arch} If the preview cannot fit a single full-size swatch and its margins, it displays a resize hint.
* {#s-pd3k8n <m-y6w3kn,arch} Palette preview colors resolve theme references and use the first frame of any color pattern.
* {#s-k5r9vz <m-y6w3kn,arch} Palette previews use the terminal's ANSI colors for slots the selected theme leaves unset.
* {#s-h2t8mv <arch,m-r4h8zk,m-f9q2vd} When the terminal is too narrow for a theme list beside the previews, the full-width previews show the selected theme's name in the lighter panel heading and the theme navigation keys remain available.
* {#s-f3mn5p <m-r4h8zk} Enter applies the highlighted theme using the same configuration edit as `tuicolors set theme`.
* {#s-v6h2nd <m-y3k9fd,m-r4h8zk} The picker accepts a theme field prefixed with `dir(...)`, `app(...)`, or both in canonical order to target the same scope as the corresponding `set` command.
* {#s-x4r8kf <m-r4h8zk,arch} The theme picker accepts a trailing `in DIRECTORY` to select an existing directory's configuration.
* {#s-d7zh4n <m-r4h8zk} Escape exits the picker with configuration and theme history unchanged.
* {#s-q6m4ht <m-h7v3qa} Pressing `q` cancels the picker the same way as Escape.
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
* {#s-f1z8mq <m-p6t4jw,m-r5j8vk,s-k8c4mx} Finding themes leaves the theme registry, configuration, session state, and theme history unchanged.

## Configuration inspection

* {#s-e8n1sx <m-y3k9fd,arch,m-r5j8vk} An ordinary value under a specific state is available for inspection in that state.
* {#s-tc0103 <arch} `tuicolors describe themes` lists installed themes and the bundled default by name and description.
* {#s-tc0104 <arch} A theme with no description displays `No description provided.`
* {#s-tc0105 <arch} `tuicolors describe theme` displays the effective palette for the current context.
* {#s-tc0106 <arch} The effective palette name comes from the latest applicable palette include and is retained by inline overrides.
* {#s-tc0107 <arch} `tuicolors describe theme NAME` displays the named installed theme's description and YAML settings.
* {#s-tc0108 <arch} A theme description may be supplied at the top level or under `theme`.
* {#s-tc0109 <arch} `tuicolors describe` prints the combined configuration for the current directory as YAML.
* {#s-tc0110 <arch} Describing the combined configuration merges compatible settings and preserves rule order where selectors overlap.
* {#s-mk9q2f <m-g7v2kx,arch} Describing the combined configuration retains each functional theme include at its position in the ordered scope without calling the function.
* {#s-x8f3jq <m-r5j8vk} Describing the combined configuration writes state selectors as `state(PATTERN)`.
* {#s-u2v7c9 <m-v7q9jm} `tuicolors describe` exposes the included theme name as `theme.name` in its configuration scope.
* {#s-b5x8n2 <m-v7q9jm} `tuicolors describe theme.name` prints the effective theme name for the current context.
* {#s-p3x5jn <m-y3k9fd,arch,m-r5j8vk} `tuicolors describe FIELD [FIELD ...]` prints the requested fields with optional dot-separated `dir(PATH)`, `app(PATTERN)`, and `state(PATTERN)` selectors in that order.
* {#s-g8v5dm <m-h6m4vs,m-n8c4yp,m-p9q6jf,arch} A scoped describe query shows the effective visual settings with independent `colors.bg` and `colors.font` members under `cursor` and `selection`.
* {#s-q5a4x8 <m-p7k2za} A scoped describe query for `palette` shows the effective ANSI palette as a mapping from color names to `bg` and `font` fields.
* {#s-k7b9x2 <m-p7k2za} A scoped describe query for an individual palette color field such as `palette.red.font` shows that field's effective color expression and frame durations.
* {#s-r6t1mv <m-v6w4np,s-p3x5jn,m-r5j8vk} Describing `timeouts.idle` for an explicit base state, such as `state(blocked).timeouts.idle`, prints that state's effective idle thresholds as a YAML sequence in milliseconds.
* {#s-r6v8hj <m-h6m4vs,arch} `tuicolors shader install FILE [--replace]` stores one nonempty UTF-8 `.glsl` extension under its filename's lowercase identifier in `$XDG_CONFIG_HOME/tuicolors/shaders`, with `~/.config` as the fallback for the config home.
* {#s-f3w5pn <m-h6m4vs,arch} Installing a shader with an existing name requires `--replace`.
* {#s-q9d5vf <m-h6m4vs,arch} `tuicolors shader list` prints the installed shader names in alphabetical order.
* {#s-o4id3t <m-h6m4vs,arch,m-r5j8vk} `tuicolors shader uninstall NAME` removes only the named shader extension and leaves state rules that reference it in place.
* {#s-qf64r9 <arch,m-r5j8vk} A field description uses the current directory, app, and session state for omitted selectors.
* {#s-b1v6td <arch,m-r5j8vk} App and state globs in field descriptions select known apps and configured states.
* {#s-tk8n3q <m-g7v2kx,s-qf64r9} Describing a field for a concrete state evaluates functional theme includes for that state.
* {#s-hf4m8d <m-g7v2kx,s-b1v6td,arch} Describing a field with a state glob evaluates functional themes for matching concrete states, using the current state when no known concrete state matches the glob and the current state matches.
* {#s-tc0114 <arch} Describing color fields resolves the effective expressions and preserves frame durations.
* {#s-n7g3qk <m-k6r4yp,s-tc0114} A color field description represents a bounded compound pattern as a nested YAML sequence followed by its total duration in milliseconds.
* {#s-u4w9fc <m-k6r4yp,s-tc0114} A color field description writes an indefinite hold inside a sequence as `stop` after the held color or pattern.
* {#s-k8c4mx <m-r5j8vk,arch} Inspecting configuration leaves the terminal's display and current-format session state records unchanged.

## Configuration commands

* {#s-v9pr6b <arch,m-m7cs8w} `set`, `color`, `statefile`, `allow-in-git`, and `reset` accept a trailing `in DIRECTORY` to select an existing directory's configuration.
* {#s-tc0129 <arch} A directory edit target expands `~` to the user's home and resolves relative paths from the command's working directory.
* {#s-b7j2fm <m-y3k9fd} Commands reject `--app` and `--dir` as configuration scope options.
* {#s-y2x1ft <m-y3k9fd,m-r5j8vk} `tuicolors set FIELD VALUE` accepts optional `dir(GLOB)`, `app(PATTERN)`, and `state(PATTERN)` field selectors in that order.
* {#s-v9r5az <m-y3k9fd,arch,m-r5j8vk} An omitted directory or state selector in a scoped assignment selects `*` for that scope.
* {#s-h5d9wv <m-y3k9fd} An omitted app selector in a scoped assignment selects the currently detected application when the caller is in an application session.
* {#s-y6k3jb <m-y3k9fd} An omitted app selector in a scoped assignment selects `*` when the caller is in a shell.
* {#s-t8z4mc <m-y3k9fd,arch} An explicit field selector takes precedence over the default for that scope.
* {#s-a9m5gt <m-y3k9fd,arch} `tuicolors set` treats fields with explicit selectors as configuration assignments regardless of any similarly named shorthand.
* {#s-kr83bf <m-y3k9fd,arch} `tuicolors set theme NAME` applies the theme across applications in the selected directory scope, with optional `dir(...)` and `app(...)` prefixes on `theme` to target a narrower scope.
* {#s-d3n5lw <m-y3k9fd,arch,m-r5j8vk} Theme selection accepts directory and app selectors without a state selector.
* {#s-ad9v4k <m-c8r5kp} `tuicolors add theme NAME` appends the named theme to the selected scope's theme stack.
* {#s-j6t2my <m-c8r5kp,s-kr83bf,s-d3n5lw,m-r5j8vk} `tuicolors add` accepts the same theme field selectors and scope defaults as `tuicolors set theme`.
* {#s-y4q8vz <m-c8r5kp,s-v9pr6b} `tuicolors add theme NAME in DIRECTORY` selects an existing directory's configuration using the same target resolution as `tuicolors set`.
* {#s-t9e6bh <m-c8r5kp,s-n6mp2v} A successful `tuicolors add theme` records the applied theme's last-use time.
* {#s-tc0141 <arch} `tuicolor set color bg|font COLOR` applies the selected app's preset for that channel.
* {#s-tc0142 <arch} `tuicolor set color bg|font STATE COLOR` sets the selected state's rule for that channel.
* {#s-p7mj3v <arch,m-y4dt5c} `tuicolors set STATE COLOR` sets the background rule for a built-in state name, a shell command state, or a state glob.
* {#s-p4f6kc <m-y3k9fd,m-v4r7xz,arch} Color presets select their rules using the detected supported app or shell, with zsh as the fallback, and use the assignment's app scope as the write target.
* {#s-f8z3bh <m-y3k9fd,m-s8zp4q} `tuicolors set colors` aliases color shorthand when given a plain color request and assigns the `colors` field when given a YAML mapping or theme-variant reference.
* {#s-f84n2p <m-s6j3cx} `tuicolors clear FIELD` removes the addressed local configuration field using the same selector order and scope defaults as a `set` field assignment.
* {#s-b29ax6 <m-s6j3cx,s-v9pr6b} `tuicolors clear FIELD in DIRECTORY` selects an existing directory in the same way as `set`.
* {#s-k1w7vh <m-v6w4np,s-y2x1ft,m-r5j8vk} `tuicolors set` accepts a state-scoped `timeouts.idle` assignment such as `tuicolors set 'app(codex).state(blocked).timeouts.idle' '[30000]'`.
* {#s-s9d1ht <m-v6w4np,s-f84n2p,m-r5j8vk} `tuicolors clear` removes a state-scoped `timeouts.idle` assignment so inherited thresholds apply again.
* {#s-tc0147 <arch} `tuicolors reset [DIRECTORY]` and `tuicolors reset in DIRECTORY` reset the selected configuration, defaulting to the current directory when omitted.
* {#s-tc0148 <arch} A reset targeting the user's home restores the bundled home configuration and the defaults for installed app integrations.
* {#s-n4vb9q <arch,m-r5j8vk} A reset targeting any other existing directory writes a versioned `.tuicolors` with no rules.
* {#s-tc0150 <arch} Reset replaces the configuration atomically.
* {#s-tc0151 <arch} Reset preserves hooks, themes, and state files.
* {#s-tc0152 <arch} `tuicolors allow-in-git [true|false]` sets the selected configuration's Git policy, with an omitted argument opting in.
* {#s-ht8p5r <m-m7cs8w} The CLI rejects the top-level commands `setcolor` and `setcolors`.

## Session commands

* {#s-f4q3bp <m-s6j3cx,m-r5j8vk} `tuicolors set state.app(APP).session(ID) STATE REASON` stores the supplied state and required reason for the addressed app and session.
* {#s-kg7jra <m-r5j8vk,arch} `tuicolors state [--app APP] [--session ID] STATE REASON` sets the selected session's state and records the supplied reason.
* {#s-v9c6mx <m-r5j8vk,m-b7v4qc} A state-setting command with no reason or an empty reason reports an error without updating the session unless it is a matching legacy zsh report with the reason omitted.
* {#s-k8w4qn <m-b7v4qc,arch} A reasonless `tuicolors state` report with explicit app `zsh`, session equal to the directly owning zsh process's PID, and no explicit owner continues to accept the old working, completed, and error states reported by an already-running zsh integration.
* {#s-t7j3vm <m-b7v4qc,m-r5j8vk,arch} A legacy zsh report uses up to 120 characters of the command name in the state suffix as the reason, with a generic shell explanation when no command name is available.
* {#s-j7q2cm <m-r5j8vk,arch} Both state-setting forms accept `--pid PID` to identify the process that owns the reported state.
* {#s-w2q3nf <m-r5j8vk,arch} Without `--pid`, a state-setting command derives the process owner from a live matching ancestor or the existing session's valid owner.
* {#s-a3r8vw <m-r5j8vk,arch} A state-setting command that cannot identify an owner reports an error without updating the session.
* {#s-g7xc21 <m-s6j3cx} `tuicolors clear state.app(APP).session(ID)` removes the addressed session entry.
* {#s-z9md5v <m-s6j3cx} An empty `session()` selector in a state address uses the parent process ID.
* {#s-d3cev8 <m-s6j3cx} A nonempty session selector in a state address is used as the exact session ID.
* {#s-f9m2xa <m-s6j3cx,s-v2f9gt} `set` and `clear` use the addressed app's configured state file for state addresses, with any `in DIRECTORY` argument selecting the app's working directory for state-file resolution.
* {#s-cj62qs <m-s6j3cx,arch} A `set` or `clear` path beginning with `state.` must have the complete `state.app(APP).session(ID)` form with a nonempty app and no trailing field, or the command reports an error without making a change.
* {#s-tc0157 <arch} The state command defaults the app to the parent process's command name.
* {#s-tc0158 <arch} The state command defaults the session ID to the parent process's PID.
* {#s-r7m4jp <m-y3k9fd,arch} `tuicolors state --app APP` identifies the app whose session is being reported.

## Installation

* {#s-tc0160 <arch} `tuicolors install APP` and `tuicolors uninstall APP` manage only the selected app's integration.
* {#s-q6k3rv <arch} The CLI discovers application integrations by module name in the installed application package, including independently supplied modules, and dispatches each app command to its matching module.
* {#s-m3k8yd <m-y4c8nk,m-v4p8sx} Direct app installation and interactive setup add one top-level `include: app(NAME)` for an application package with a theme.
* {#s-j6t8ra <m-y4c8nk,arch} App installation leaves the home theme configuration alone when the selected app ships no theme.
* {#s-p3n8kr <m-y4c8nk,arch} Home reset restores a bundled theme for an app that reports its integration installed or, when the app has no installation check, has a top-level app theme include in the previous home configuration.
* {#s-k9r4dw <arch,m-v4r7xz} The checkout installer and `tuicolors setup` create the bundled home configuration when `~/.tuicolors` is absent.
* {#s-w7k3pc <m-r5j8vk,s-5c0061,s-k9r4dw} Local and npm installations create a missing home configuration with the running release version and bundled rules on the initial write.
* {#s-rr6mt8 <m-t7v5wp,arch} The bundled home configuration includes the default palette and assigns its darker variant to `state(completed*)` and its lighter variant to `state(working*)`.
* {#s-w6k9nx <m-j4t8rw,m-d8k4vw} The bundled home configuration defines `state(launched): $state(completed)` and `state(launched*): $state(completed*)` ahead of any custom rules.
* {#s-qm5kx7 <m-t7v5wp} The bundled home configuration uses the named color `dark red` for the `state(error*)` background.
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
* {#s-p8k4xf <m-v4p8sx} Setup leaves bundled theme files in the installation and leaves personal theme definitions in the user's registry.
* {#s-g6r9vn <m-v4p8sx} Theme picking, description, and search read shared regular themes through the same named lookup used by `include: theme(NAME)`.

## Shell integrations

* {#s-d9v4ny <arch,m-v4r7xz} Bash, fish, and tcsh integrations start the monitor at interactive startup in a supported terminal and publish their working directory.
* {#s-w7r2vn <arch,m-v4r7xz} Bash, fish, and tcsh integrations report working when a command starts and completed or error according to its exit status.
* {#s-z8m6yk <m-e5c7az} The shell startup entry resolves the setup script from the corresponding shell integration package through the installed CLI.
* {#s-z4x8nb <m-r5j8vk} Shell integration state records use the PID of the shell whose command they report.
* {#s-q6m8ya <m-r5j8vk,arch} The working and completed states reported by a shell integration use the first 120 characters of the original shell command as their reason.
* {#s-g8q6dx <m-r5j8vk,arch} A shell integration's error reason includes the command's exit code and the first 120 characters of the command.

## Claude Code integration

* {#s-x8c6jm <arch,m-v4r7xz} The Claude Code integration uses the hook's session ID and working directory to report working on prompt submission, completed on stop, and clear the session on session end.
* {#s-x4y9cw <arch,m-v4r7xz} The Claude Code integration reports blocked on a permission request and working when a tool completes or fails.
* {#s-v7q3fp <arch,m-v4r7xz} Claude Code hook commands write no instructions or decisions to the agent.
* {#s-g5f8jt <m-r5j8vk,arch} The Claude Code integration uses the first 120 characters of a submitted prompt as its working reason and reuses that prefix as the reason when the turn completes.
* {#s-w8b4ad <m-r5j8vk,arch} When a Claude Code transition has no prompt text available, the integration uses an explanation drawn from the hook event as its reason.

## Command documentation

* {#s-p3fx9a <m-h2r9kv} `tuicolors --help` lists the public commands with short descriptions.
* {#s-q8j4vw <m-f7q4vn,m-v4p8sx} The CLI help explains that setup initializes home settings, app installation references the packaged theme when available, theme listing includes bundled and personal themes, and theme uninstallation removes personal themes.
* {#s-y8m3wf <m-r5j8vk,arch} `tuicolors --version` prints the release number used for new configuration and session state files.
* {#s-d4j7vc <m-v6k2hp} `tuicolors -v` prints the same release number as `tuicolors --version`.
* {#s-z4th8n <m-h2r9kv} The top-level help synopsis and command list exclude private entry points.
* {#s-vx7d4m <m-h2r9kv} Each public command and nested subcommand accepts `--help` and displays its supported invocation forms and options.
* {#s-k8q3zn <arch,m-h2r9kv} A valid help request exits successfully without executing the selected command.
* {#s-j6w2pb <m-h2r9kv} Help for a command that accepts a configuration edit target describes the `in DIRECTORY` form.
* {#s-c7m4rg <arch,m-h2r9kv} Top-level help identifies the `tuicolor` alias and the installed manual pages.
* {#s-yr5j82 <m-h2r9kv} The section 1 `tuicolors` manual page documents the public command syntax, option defaults, and examples.
* {#s-n4v7jk <m-f7q4vn,m-v4p8sx} The section 1 manual documents the `include: app(APP)` entry written by app installation and distinguishes shared themes from personal themes in the theme commands.
* {#s-w3kt8n <m-h2r9kv} The section 5 `tuicolors` manual page documents configuration locations, precedence, rule syntax, color expressions, and the state file format.
* {#s-r1k7mt <m-r5j8vk} The section 1 `tuicolors` manual page documents the required reason and optional process owner for state-setting commands.
* {#s-k2j8vr <m-k6r4yp,s-w3kt8n} The section 5 `tuicolors` manual page documents how a total duration bounds a nested color pattern or reference while preserving its internal frame timing.
* {#s-j7m4qh <m-k6r4yp,s-w3kt8n} The section 5 `tuicolors` manual page documents `stop` and illustrates a bounded nested hold followed by an indefinite hold.
* {#s-a9b3wn <m-k6r4yp,s-yr5j82} The section 1 `tuicolors` manual page shows how to pass a nested color pattern with a duration and `stop` as one quoted configuration value.
* {#s-e6p9nv <m-k6r4yp,s-vx7d4m} The help for `tuicolors set` mentions that scoped color fields accept nested YAML patterns with millisecond durations and `stop`.
* {#s-r6xc3n <m-y3k9fd,m-r5j8vk} The section 5 `tuicolors` manual page describes the canonical `dir(...)`, `app(...)`, and `state(...)` configuration hierarchy.
* {#s-zw6c8n <m-y3k9fd} The section 5 `tuicolors` manual page describes the recognized configuration variables, including terminal colors, cursor, selection, title, wallpaper, shader, state file, theme, include, and Git policy.
* {#s-d7r9k3 <m-p7k2za} The section 5 `tuicolors` manual page documents named ANSI palette entries, their `bg` and `font` fields, and how they map to the terminal's shared indexed colors.
* {#s-d8q1nw <m-p7k2za,m-r5j8vk} The section 5 `tuicolors` manual page documents whole-variant state animation and references to paired palette values.
* {#s-j4x2kg <m-w4c8qp,s-w3kt8n,m-r5j8vk} The section 5 `tuicolors` manual page explains how to configure `state(blocked-interacted)` for terminal input during the blocked state.
* {#s-s8mz4x <m-n5w8fz,s-w3kt8n,m-r5j8vk} The section 5 `tuicolors` manual page explains that activity display rules match the displayed name, so `state(blocked)` does not match `blocked-interacted`.
* {#s-k4w8vz <m-n5w8fz,s-w3kt8n,m-r5j8vk} The section 5 `tuicolors` manual page illustrates sharing colors through `state(blocked*)` and overriding an individual field with a later rule for `state(blocked-interacted)`.
* {#s-t2gv9c <m-w4c8qp,m-y8r5jw,s-w3kt8n,m-r5j8vk} The section 5 `tuicolors` manual page documents the idle display state suffixes `-idle`, `-idle-1`, and subsequent numbered suffixes before the first observed keypress.
* {#s-p8f4cw <m-y8r5jw,s-w3kt8n,m-r5j8vk} The section 5 `tuicolors` manual page documents the idle display state suffixes `-interacted-idle`, `-interacted-idle-1`, and subsequent numbered suffixes after a keypress in the current reported state.
* {#s-x3a7pn <m-h4z8pk,s-w3kt8n,m-r5j8vk} The section 5 `tuicolors` manual page explains that before terminal input, the timeout schedule uses rules matching the reported state throughout its idle levels.
* {#s-z2w6jb <m-h4z8pk,s-w3kt8n,m-r5j8vk} The section 5 `tuicolors` manual page explains that after terminal input, the timeout schedule uses rules matching the reported state with `-interacted` appended throughout its idle levels.
* {#s-v7a3qx <m-w4c8qp,m-v6w4np,s-w3kt8n,m-r5j8vk} The section 5 `tuicolors` manual page shows how to configure the `timeouts.idle` list as a global or scoped setting, including a timeout for a specific base state.
* {#s-q9c4zr <m-h4z8pk,s-w3kt8n,m-r5j8vk} The section 5 `tuicolors` manual page illustrates setting `timeouts.idle` independently under `state(blocked)` and `state(blocked-interacted)`.
* {#s-f4j9ux <m-w8j3hz,s-w3kt8n,m-r5j8vk} The section 5 `tuicolors` manual page illustrates using `state(blocked*): {timeouts: {idle: [1, 2, 3, 4]}}` to share an idle schedule before and after input.
* {#s-h3z2ak <m-v6w4np,s-w3kt8n,m-r5j8vk} The section 5 `tuicolors` manual page explains that an explicit empty state timeout list disables inherited idle thresholds for the matching state.
* {#s-h6v3qf <m-w4c8qp,s-w3kt8n} The section 5 `tuicolors` manual page explains that each idle timeout is measured in milliseconds from entry into the base state in the current directory and app, or from the most recent observed terminal input in that context.
* {#s-g1c7vn <m-w4c8qp,s-w3kt8n,m-r5j8vk} The section 5 `tuicolors` manual page illustrates reusing a state's settings with a rule such as `state(blocked-idle): $state(blocked)`.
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
* {#s-k2m7fv <arch,m-r5j8vk} The SessionStart hook supplies the command for explicitly setting blocked state and tells the caller to supply a reason.
* {#s-tc0180 <arch} The UserPromptSubmit hook writes working state.
* {#s-tc0181 <arch} The Stop and Interrupt hooks write completed while preserving explicit blocked state.
* {#s-tc0182 <arch} The SessionEnd hook removes the session entry.
* {#s-c2j9pn <m-r5j8vk,arch} The Codex integration uses the first 120 characters of the submitted prompt as its working reason and reuses that prefix as the reason when the turn completes.
* {#s-x9h4nr <m-r5j8vk,arch} When a Codex state transition has no prompt text available, the integration uses an explanation drawn from the hook event as its reason.
* {#s-v5d7kn <m-v4p8sx} Codex integration installation uses the packaged theme directly and leaves any personal `app_codex` file intact.
* {#s-t6r4kc <m-c4p8vy,m-v4p8sx} Codex integration installation adds its default settings through one top-level `include: app(codex)` entry.
* {#s-h3m7vp <m-c4p8vy,m-d8k4vw,arch} A newly added Codex theme include follows any leading default launch aliases and precedes other existing home rules so personal overrides retain precedence.
* {#s-j2r7vk <m-c4p8vy,m-v4p8sx} Reinstalling an app normalizes its legacy include to `app(NAME)` in place and keeps the last occurrence if both spellings are present.
* {#s-q5p4zk <m-c4p8vy,arch} On installation, the Codex integration removes inline blocked defaults in the home configuration that exactly match defaults generated by previous versions of the integration.
* {#s-tc0185 <arch} Installing the Codex integration preserves custom blocked colors.
* {#s-r9c7ms <m-c4p8vy,arch} Installing the Codex integration preserves the ordering of the existing personal rules in the home configuration.
* {#s-c4k8ve <m-c4p8vy,m-v4p8sx,s-tc0148} A home reset with Codex hooks installed restores `include: app(codex)`.
* {#s-q6w4mt <m-c4p8vy,arch} The bundled `app_codex` theme supplies the bundled default palette for Codex at its include position, allowing later palette rules to take precedence.
* {#s-n8p3sw <m-c4p8vy,m-r5j8vk} The bundled `app_codex` theme applies the active theme's darker variant to Codex states matching `completed*`.
* {#s-k5d2tx <m-c4p8vy,m-r5j8vk} The bundled `app_codex` theme applies the active theme's lighter variant to Codex states matching `working*`.
* {#s-x7z1wr <m-c4p8vy,m-r5j8vk} The bundled `app_codex` theme alternates the active theme's lighter and darker variants in that order for Codex states matching `blocked*` unless a later rule overrides the pattern.
* {#s-g6f9jp <m-c4p8vy,m-r5j8vk} The bundled `app_codex` theme applies the active theme's lighter variant to Codex's `blocked-interacted` state before its cursor color override.
* {#s-y8z5qm <m-c4p8vy,m-r5j8vk} The bundled `app_codex` theme sets the first idle threshold for Codex's `blocked-interacted` state to 60000 milliseconds.
* {#s-m9a7hj <m-c4p8vy,m-r5j8vk} The bundled `app_codex` theme alternates the cursor fill between red and white in that order for Codex's `blocked-interacted` state.
* {#s-f7m2kq <m-c4p8vy,m-r5j8vk} The bundled `app_codex` theme alternates the active theme's lighter and darker variants in that order for Codex's `blocked-interacted-idle` state.
* {#s-tc0186 <arch} The Codex background preset uses 10% of the supplied color while working.
* {#s-tc0187 <arch} The Codex background preset uses 20% of the supplied color when completed.
* {#s-g6m4xz <m-ks9hj2} The Codex background preset alternates completed followed by working when blocked.
* {#s-tc0189 <arch} The Codex foreground preset uses the supplied color while working.
* {#s-tc0190 <arch} The Codex foreground preset uses 80% of the supplied color when completed.
* {#s-s8v5kp <m-ks9hj2} The Codex foreground preset alternates completed followed by working when blocked.

* {#s-tc0098 <arch} Setting a theme to `random` selects from installed themes, saves the selected name, and prints it.

* {#s-d7wq4m <arch,m-y4dt5c} A variable assignment parses its value as YAML.
* {#s-f4sy8x <arch,m-y4dt5c} A variable assignment reads a leading hexadecimal color such as `#123456` as a color expression.
