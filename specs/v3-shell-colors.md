# tuicolors v3

Statement ids: complete

## Terminal monitor

* {#s-tc0001 <arch} Each supported terminal can run one detached monitor bound to that terminal.
* {#s-tc0002 <arch} The monitor selects background and foreground colors from the effective configuration and application state.
* {#s-tc0003 <arch} The monitor follows working directory changes published by an integrated shell.
* {#s-tc0009 <arch} When the active configuration stops supplying a foreground color, the monitor restores the terminal default foreground.
* {#s-v5hc8q <m-m7nj2b} The monitor uses the same terminal adapter interface for each supported terminal type.
* {#s-g4pb2t <arch,m-m7nj2b} The CLI selects a registered adapter for the current terminal when starting a monitor.
* {#s-r9zc5f <arch,m-m7nj2b} Restart selects the adapter associated with each running monitor.
* {#s-w6vg8m <arch,m-m7nj2b} Restart treats a running v3 monitor with no recorded adapter identity as a Ghostty monitor.

### Animation and working transitions

* {#s-b9s6gf <m-f7r2hp} User input in the monitored terminal stops color animation and displays each channel's first value.
* {#s-n3z8wd <arch,m-f7r2hp} The current colors stay at their first values until the monitor applies a different directory, application, or state.
* {#s-c5x2vn <arch,m-f7r2hp} Input detection preserves delivery of every keystroke to its normal recipient.
* {#s-w6pd4m <arch,m-f7r2hp} Input detection uses a signal that exposes no keystroke content to the monitor.
* {#s-m8f5qj <arch,m-f7r2hp} Terminal output leaves color animations running.
* {#s-g5v7rn <arch,m-t8q3kz} A transition to `working` or `working-*` applies after the same directory, application, and working state have been continuously selected for 200 ms.
* {#s-k7tc9x <arch,m-t8q3kz} While a working transition is pending, the monitor continues displaying the previously applied colors.
* {#s-h2q6wp <arch,m-t8q3kz} A new selection cancels any pending working transition for the superseded selection.
* {#s-v4z8dt <arch,m-t8q3kz} When a completed or error state supersedes a pending working transition, the monitor applies that state's normal color rules without the working delay.

## Ghostty support

* {#s-q3kd7n <m-m7nj2b} The Ghostty adapter implements terminal access and foreground and background color control for Ghostty on macOS.
* {#s-x5sb4p <arch,m-m7nj2b} The Ghostty adapter carries out the repaint behavior for a Ghostty terminal.
* {#s-tc0004 <arch} A foreground color change sends the terminal color sequences immediately and waits 500 ms for terminal output before forcing a repaint.
* {#s-tc0005 <arch} Output from an app during the repaint wait cancels the forced repaint.
* {#s-tc0006 <arch} Color changes sent by the monitor do not count as app output.
* {#s-tc0007 <arch} Reapplying identical colors does not start a new repaint timer.
* {#s-tc0008 <arch} When a repaint is still due, the monitor briefly increases and restores the terminal font size through macOS Automation.

## Configuration

* {#s-tc0010 <arch} Configuration is UTF-8 YAML stored in `.tuicolors`.
* {#s-tc0011 <m-j4s6e8} The configuration cascade applies `~/.tuicolors` first when present, then the files from the root down to the working directory.
* {#s-tc0012 <m-n2h9f4} The monitor leaves terminal colors alone when no configuration applies.
* {#s-tc0013 <arch} Within a configuration file, broader directory selectors apply before more specific ones, with document order breaking ties.
* {#s-tc0014 <m-j4s6e8} Within a directory or app body, the last matching entry wins independently for each color channel.
* {#s-tc0015 <arch} A property omitted by a more local file retains its inherited value.
* {#s-tc0016 <arch} Directory scopes accept `directory(<pattern>)` and `dir(<pattern>)`.
* {#s-tc0017 <arch} Application scopes use `app(<pattern>)`.
* {#s-tc0018 <arch} Directory and application scopes may appear at the top level or inside each other.
* {#s-tc0019 <arch} A rule matches when all of its enclosing selectors match.
* {#s-tc0020 <arch} Directory selectors match the working directory relative to the configuration file.
* {#s-tc0021 <arch} `directory(.)` matches only the directory that contains the file.
* {#s-tc0022 <arch} `directory(*)` matches the directory that contains the file and its descendants.
* {#s-tc0023 <arch} A top-level app scope has the directory specificity of `directory(*)`.
* {#s-tc0024 <arch} App and status selectors match the reported names with shell globs.
* {#s-tc0025 <arch} Configuration files and scope bodies accept ordered YAML mappings and sequences of one-key entries.
* {#s-tc0026 <arch} An ordered sequence may repeat an entry key.
* {#s-tc0027 <arch} A relative state-file path resolves from the application's working directory.
* {#s-tc0028 <arch} The reader accepts legacy `directory-<pattern>` and `app-<pattern>` selectors.
* {#s-tc0029 <arch} Editing a config converts legacy directory and app selectors to the parenthesized form.
* {#s-tc0030 <arch} Saving configuration or writing state in a Git worktree adds `.tuicolors-state` and `.tuicolors-state.lock` to the nearest repository root's `.gitignore`.
* {#s-tc0031 <arch} A write to a custom state file also adds its path and its lock to that repository's `.gitignore`.
* {#s-tc0032 <arch} Saving configuration in a Git worktree adds `.tuicolors.lock` to the nearest repository root's `.gitignore`.
* {#s-tc0033 <arch} The top-level `allow-in-git` in `~/.tuicolors` sets the default Git policy for project configurations, and that default is false when absent.
* {#s-tc0034 <arch} A project `allow-in-git` setting overrides the home policy for that configuration file.
* {#s-tc0035 <arch} A configuration save applies the Git preference and preserves the relative order of existing ignore entries.

## Color expressions

* {#s-tc0036 <arch} The `colors.bg` and `colors.font` declarations set the background and foreground channels independently.
* {#s-tc0037 <arch} A `colors` mapping outside a status scope applies to every status in its containing scope.
* {#s-tc0038 <arch} Both channels accept named colors, six-digit hex, decimal RGB tuples, and the terminal color `default`.
* {#s-tc0039 <m-b6p3v9} The bundled named color catalog is a data file separate from the implementation.
* {#s-tc0040 <m-g4k8f2} Named colors match case-insensitively and ignore non-alphanumeric separators.
* {#s-tc0041 <arch} An exact catalog name takes precedence over a modifier or a comma-separated sequence.
* {#s-tc0042 <arch} Explicit multipliers disambiguate modifier expressions, and explicit durations or YAML lists disambiguate sequences.
* {#s-tc0043 <arch} Consecutive prefix multipliers accumulate and final RGB channels are rounded and clamped to the range 0 to 255.
* {#s-tc0044 <arch} The modifier `dark` applies a multiplier of 0.8.
* {#s-tc0045 <arch} The modifier `light` applies a multiplier of 1.2.
* {#s-tc0046 <arch} The modifier `opposite_hue` adds half a turn to HSV hue, wrapping at one.
* {#s-tc0047 <arch} The modifier `opposite_saturation` maps HSV saturation to `1-S`.
* {#s-tc0048 <arch} The modifier `opposite_brightness` maps HSV value to `1-V` while preserving hue and saturation.
* {#s-tc0049 <arch} Modifiers apply from the color outward, clamping each adjacent group of RGB multipliers before applying an HSV modifier.
* {#s-tc0050 <m-p8j2s5} The modifier `contrast` returns white below the sRGB relative luminance of `#808080` and black at or above it.
* {#s-tc0051 <arch} Color sequences repeat and may give each frame a duration in milliseconds.
* {#s-tc0052 <arch} A sequence frame defaults to 500 ms.
* {#s-tc0053 <arch} Background and foreground sequence frames use independent timing.

## References

* {#s-tc0054 <arch} An entry with an ordinary name stores its YAML value for all apps at directory scope or for matching apps at app scope.
* {#s-tc0055 <arch} Later matching definitions replace earlier definitions of the same name.
* {#s-tc0056 <arch} A color expression reads a stored value with `$name`.
* {#s-tc0057 <arch} A color expression reads an effective status channel with a reference such as `$status(working).colors.bg` or `$status(working).colors.font`.
* {#s-tc0058 <arch} A named value accepts any YAML data, and a color expression requires the referenced value to resolve to a color or sequence.
* {#s-tc0059 <arch} References resolve after the full configuration cascade and theme expansion, including when the referencing rule comes from home.
* {#s-tc0060 <arch} A modifier on a reference applies to each referenced frame.
* {#s-tc0061 <arch} A reference keeps the frame's duration unless it supplies a replacement.
* {#s-tc0062 <arch} A missing or circular reference reports the requested rule and its source location when available.
* {#s-tc0063 <arch} A status rule can sequence the effective colors of named states for both channels using values such as `[$status(working), $status(completed)]`.
* {#s-tc0064 <arch} An explicit frame duration controls a status reference's timing, which otherwise retains the referenced duration or defaults to 500 ms.
* {#s-tc0065 <arch} In a status sequence, a missing working color falls back to the completed color for that channel.
* {#s-tc0066 <arch} An unset channel uses the terminal default.
* {#s-tc0067 <arch} An undefined status or a circular status reference in a sequence reports a configuration error.

## Themes

* {#s-tc0068 <arch} An installed theme accepts a YAML mapping or a sequence of one-key entries.
* {#s-tc0069 <m-d3v8b7} `include: name` inserts the installed theme's entries at the position of the include.
* {#s-tc0070 <arch} An include may name a YAML file relative to the file containing the include.
* {#s-tc0071 <m-d3v8b7} `theme: name` remains a legacy spelling for an installed theme reference.
* {#s-tc0072 <arch} Directory and application scopes may contain color rules, named values, state-file settings, palette definitions, theme references, and child scopes.
* {#s-tc0073 <m-d3v8b7} A theme's entries take the scope of the include.
* {#s-tc0074 <arch} A theme may include other installed themes.
* {#s-tc0075 <arch} A theme may expand at more than one position.
* {#s-tc0076 <arch} A `theme` mapping accepts a human-readable `description`.
* {#s-tc0077 <arch} A `theme` mapping defines named palette variants, such as `lighter` and `darker`.
* {#s-tc0078 <arch} A palette variant can contain a `colors` mapping with `bg` and `font` entries.
* {#s-tc0079 <arch} A status accepts an inline `colors` mapping or a whole palette variant such as `$theme.darker`.
* {#s-tc0080 <arch} A color channel accepts a palette field reference such as `$theme.darker.colors.bg` or `$theme.darker.colors.font`.
* {#s-tc0081 <arch} Directory, app, and status selectors are optional.
* {#s-tc0082 <arch} Palette fields follow the configuration cascade and can be overridden independently.
* {#s-tc0083 <arch} The bundled `default` theme provides fallback variants.
* {#s-tc0084 <arch} Bundled themes define palette variants independently of assignments to working and completed statuses.
* {#s-tc0085 <arch} `tuicolors theme install [--replace] FILE` stores the theme in `$XDG_CONFIG_HOME/tuicolors/themes` or, by default, in `~/.config/tuicolors/themes`.
* {#s-tc0086 <arch} The installed name is a lowercase identifier derived from the file's stem.
* {#s-tc0087 <arch} Replacing an installed theme requires `--replace`.
* {#s-tc0088 <arch} `tuicolors theme list` lists installed theme names.
* {#s-tc0089 <arch} `tuicolors theme uninstall NAME` removes the installed theme and preserves its configuration references.
* {#s-tc0090 <arch} `tuicolors set theme [--dir PATTERN] [--app PATTERN] NAME` stores a theme reference in the selected configuration.
* {#s-tc0091 <arch} The default directory pattern for setting a theme is `*`.
* {#s-tc0092 <arch} Setting a theme for an app replaces that app section for the selected directory pattern, including equivalent app-first rules.
* {#s-tc0093 <m-y6g8v2} Setting a theme without an app removes earlier includes in equivalent directory scopes, including unscoped includes when the directory pattern is `*`.
* {#s-tc0094 <m-y6g8v2} Setting a theme puts the new include at the end of the selected configuration scope.
* {#s-tc0095 <arch} Setting a theme creates missing scopes.
* {#s-tc0096 <arch} Setting a theme validates the expansion before saving.
* {#s-tc0097 <arch} Setting a theme follows the atomic write and Git ignore policy used for configuration edits.
* {#s-tc0098 <arch} Setting a theme to `random` selects from installed themes, saves the selected name, and prints it.
* {#s-tc0099 <arch} Invalid theme rules report the theme name and the source location when available.
* {#s-tc0100 <arch} A missing or circular theme include reports the include chain.
* {#s-tc0101 <arch} The monitor reloads changes to referenced themes, including nested themes.
* {#s-tc0102 <arch} The monitor reports invalid updates and continues to display the last valid colors.

## Theme packs

* {#s-j4mt7k <m-y6d4k2,m-p4qx7d} The Default Theme Pack is an independent Git subproject that contains all 21 stock themes, including `default`.
* {#s-h5xy9z <m-y6d4k2} `tuicolors theme install [--replace] PACK` installs the named YAML themes supplied by a theme pack.
* {#s-f8nd6q <m-y6d4k2} Theme packs can be installed and updated independently of the tuicolors application.
* {#s-d3vp9w <m-y6d4k2} The Default Theme Pack uses the same installation operation as other theme packs.
* {#s-c9qy2h <arch,m-y6d4k2} A theme installed from a pack resolves by the same name as the matching YAML theme installed individually.
* {#s-q9cx3m <arch,m-r4h8zk} The separately installable Coolors Trending Theme Pack contains between 180 and 220 distinct palettes from `https://coolors.co/palettes/trending`.
* {#s-t6vq2b <arch,m-r4h8zk} Each Coolors theme assigns palette colors to the `colors.bg` and `colors.font` fields of its `lighter` and `darker` variants.
* {#s-z8kn3p <arch,m-r4h8zk} Each Coolors theme's lighter background has higher luminance than its darker background.
* {#s-h7dm4w <arch,m-r4h8zk} Each Coolors theme uses foreground and background colors chosen for legible contrast in each variant.
* {#s-mx9t6c <m-rw7g2h} The Coolors Trending Theme Pack publishes its themes under names that omit the `coolors_` prefix.
* {#s-w6mv4z <arch,m-rw7g2h} Registering the Coolors Trending Theme Pack in an existing installation migrates each corresponding `coolors_NAME` entry to `NAME` when the destination is available.
* {#s-b5nj3p <arch,m-rw7g2h} The Coolors name migration preserves the installed definition, including any customization.
* {#s-v4kq8d <arch,m-rw7g2h} The Coolors name migration reconciles identical definitions at the old and new names into one installed entry.
* {#s-g3tp6n <arch,m-rw7g2h} When different definitions share a Coolors migration destination, both definitions remain available under distinct unprefixed installed names.
* {#s-x7dp2x <arch,m-rw7g2h} A named include that uses a migrated Coolors theme's former name resolves to that theme's migrated definition.
* {#s-f8qs4k <arch,m-rw7g2h} The Coolors name migration preserves a theme's last-use time under its resulting installed name.
* {#s-a6hr7c <arch,m-rw7g2h} The Coolors name migration keeps the most recent last-use timestamp when it reconciles two entries that share the same definition.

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
* {#s-b6xq7m <arch,m-r4h8zk} When the terminal is too narrow for both columns, the picker places the previews below the list.
* {#s-f3mn5p <m-r4h8zk} Enter applies the highlighted theme using the same configuration edit as `tuicolors set theme`.
* {#s-j9br3v <m-r4h8zk} The picker accepts the same `--app`, `--dir`, and `in DIRECTORY` scope controls as `tuicolors set theme`.
* {#s-d7zh4n <m-r4h8zk} Escape exits the picker with configuration and theme history unchanged.
* {#s-x8tw4k <arch,m-r4h8zk} The picker restores the terminal display and input mode on exit.
* {#s-n6mp2v <arch,m-r4h8zk} A successful named or random `tuicolors set theme` records the applied theme's last-use time.
* {#s-g5kd7x <arch,m-r4h8zk} A successful picker selection records the applied theme's last-use time.
* {#s-a8wn4m <arch,m-r4h8zk} Theme history is stored separately from `.tuicolors`, under `$XDG_STATE_HOME/tuicolors` or `~/.local/state/tuicolors` if `XDG_STATE_HOME` is unset.

## Configuration inspection

* {#s-tc0103 <arch} `tuicolors describe themes` lists installed themes and the bundled default by name and description.
* {#s-tc0104 <arch} A theme with no description displays `No description provided.`
* {#s-tc0105 <arch} `tuicolors describe theme` displays the effective palette for the current context.
* {#s-tc0106 <arch} The effective palette name comes from the latest applicable palette include and is retained by inline overrides.
* {#s-tc0107 <arch} `tuicolors describe theme NAME` displays the named installed theme's description and YAML settings.
* {#s-tc0108 <arch} A theme description may be supplied at the top level or under `theme`.
* {#s-tc0109 <arch} `tuicolors describe` prints the combined configuration for the current directory as YAML.
* {#s-tc0110 <arch} Describing the combined configuration merges compatible settings and preserves rule order where selectors overlap.
* {#s-tc0111 <arch} `tuicolors describe FIELD [FIELD ...]` prints the requested fields with optional dot-separated `dir(PATH)`, `app(PATTERN)`, and `status(PATTERN)` prefixes.
* {#s-tc0112 <arch} A field description uses the current directory, app, and session status for omitted selectors.
* {#s-tc0113 <arch} App and status globs in field descriptions select known apps and configured status entries.
* {#s-tc0114 <arch} Describing color fields resolves the effective expressions and preserves frame durations.
* {#s-tc0115 <arch} Inspecting configuration leaves terminal and app state unchanged.

## Session state

* {#s-tc0116 <arch} The state file is separate from configuration.
* {#s-tc0117 <arch} State writers use a lock to serialize read-modify-write updates.
* {#s-tc0118 <arch} State writers replace the state file atomically.
* {#s-tc0119 <arch} State entries associate an app name and a session ID with a state string.
* {#s-tc0120 <arch} Session IDs are unique within an app's entries, allowing different apps to use the same session ID.
* {#s-tc0121 <arch} Apps can report custom state names, and status selectors can assign them colors.
* {#s-tc0122 <arch} The monitor uses the foreground application's reported state when available and the current zsh shell's own state.
* {#s-tc0123 <arch} When a shell wrapper obscures the foreground app, the monitor follows the app that reported activity until the shell starts another command or returns to its prompt.
* {#s-tc0124 <arch} Applicable states are ordered by priority from blocked to error, custom, app working, shell working, and completed.
* {#s-tc0125 <arch} The most recently updated session wins ties within the same priority.
* {#s-tc0126 <arch} With no entries, the monitor displays completed.
* {#s-tc0127 <arch} A command-specific zsh state without a matching rule uses the corresponding plain state color.

```yaml
states:
- zsh:
  - '4021': working-telnet
- codex:
  - example-session: working
```

## Commands and integrations

* {#s-v9pr6b <arch,m-m7cs8w} `set`, `color`, `statefile`, `allow-in-git`, and `reset` accept a trailing `in DIRECTORY` to select an existing directory's configuration.
* {#s-tc0129 <arch} A directory edit target expands `~` to the user's home and resolves relative paths from the command's working directory.
* {#s-tc0130 <arch} Directory patterns written by a command are relative to its selected configuration file.
* {#s-tc0131 <arch} Where supported, `--app` and `--dir` may appear anywhere before the `--` option terminator.
* {#s-tc0132 <arch} `tuicolors` and `tuicolors run` start the monitor and return.
* {#s-tc0133 <m-w7q2c6} `tuicolors restart` replaces running monitors in the user's runtime directory with processes from the current installation.
* {#s-tc0134 <arch} Restart verifies each monitor still owns its terminal and lock before stopping it.
* {#s-tc0135 <arch} Restart preserves the terminal, working directory, and context of each replaced monitor.
* {#s-tc0136 <arch} `tuicolor set [--dir GLOB] [--app APP] color COLOR` writes an inline palette into the selected app and directory scope.
* {#s-tc0137 <arch} The inline palette records the base command in its description.
* {#s-tc0138 <arch} The inline palette uses 80% of the base RGB channels for the darker background and 120% for the lighter background.
* {#s-tc0139 <m-p8j2s5} The inline palette calculates each foreground with `contrast` using that variant's background.
* {#s-tc0140 <arch} The inline palette leaves the existing status assignments to variants intact.
* {#s-tc0141 <arch} `tuicolor set color bg|font COLOR` applies the selected app's preset for that channel.
* {#s-tc0142 <arch} `tuicolor set color bg|font STATE COLOR` sets the selected state's rule for that channel.
* {#s-p7mj3v <arch,m-y4dt5c} `tuicolors set STATE COLOR` sets the background rule for a built-in state name, a shell command state, or a state glob.
* {#s-tc0144 <arch} The `set` color commands select Codex in a Codex session and zsh otherwise unless `--app` specifies an app.
* {#s-w9fz4d <m-s8zp4q} `tuicolors set colors` accepts every form supported by `tuicolors set color` and produces the same configuration.
* {#s-q5cc6n <m-y4dt5c} `tuicolors set VAR VALUE` assigns a named value or a dot-separated field in the selected configuration.
* {#s-t3wp9j <arch,m-y4dt5c} A variable assignment without `--dir` applies to directory pattern `*`.
* {#s-c5gs7h <arch,m-y4dt5c} A variable assignment applies at directory scope unless `--app` supplies an application scope.
* {#s-d7wq4m <arch,m-y4dt5c} A variable assignment parses its value as YAML.
* {#s-f4sy8x <arch,m-y4dt5c} A variable assignment reads a leading hexadecimal color such as `#123456` as a color expression.
* {#s-r6mg2t <m-y4dt5c} An assignment to `theme.VARIANT.colors.CHANNEL` changes that channel while preserving the theme's other fields and the configuration outside the selected scope.
* {#s-bh4p2m <arch,m-y4dt5c} A variable assignment uses the existing atomic configuration write and Git ignore policy.
* {#s-jx3z6n <arch,m-y4dt5c} An invalid variable assignment leaves the configuration file unchanged.
* {#s-tc0145 <arch} `tuicolors color [--dir GLOB] [--app GLOB] [--state GLOB] COLOR` writes a background rule to the selected configuration, with omitted selectors defaulting to `*`.
* {#s-tc0146 <arch} `tuicolors statefile [--dir GLOB] [--app GLOB] PATH` assigns a state file to the matching directory and app.
* {#s-tc0147 <arch} `tuicolors reset [DIRECTORY]` and `tuicolors reset in DIRECTORY` reset the selected configuration, defaulting to the current directory when omitted.
* {#s-tc0148 <arch} A reset targeting the user's home restores the bundled home configuration and the defaults for installed app integrations.
* {#s-tc0149 <arch} A reset targeting any other existing directory writes an empty `.tuicolors`.
* {#s-tc0150 <arch} Reset replaces the configuration atomically.
* {#s-tc0151 <arch} Reset preserves hooks, themes, and state files.
* {#s-tc0152 <arch} `tuicolors allow-in-git [true|false]` sets the selected configuration's Git policy, with an omitted argument opting in.
* {#s-ht8p5r <m-m7cs8w} The CLI rejects the top-level commands `setcolor` and `setcolors`.
* {#s-tc0155 <arch} Applying a preset writes all of its state colors in one update.
* {#s-tc0156 <arch} `tuicolors state [--app APP] [--session ID] STATE` sets the selected session's state.
* {#s-tc0157 <arch} The state command defaults the app to the parent process's command name.
* {#s-tc0158 <arch} The state command defaults the session ID to the parent process's PID.
* {#s-tc0159 <arch} `tuicolors state --clear` removes the selected session's entry.
* {#s-tc0160 <arch} `tuicolors install APP` and `tuicolors uninstall APP` manage only the selected app's integration.
* {#s-tc0161 <arch} Base installation installs the CLI and creates the bundled home configuration when `~/.tuicolors` is absent.
* {#s-tc0162 <arch} The bundled home configuration includes the default palette and assigns its darker variant to completed and lighter variant to working.
* {#s-tc0163 <arch} The bundled home configuration uses 80% red for the error background.
* {#s-tc0164 <arch} The bundled home configuration uses the directory-local `.tuicolors-state` file.

## Command documentation

* {#s-p3fx9a <m-h2r9kv} `tuicolors --help` lists the public commands with short descriptions.
* {#s-z4th8n <m-h2r9kv} The top-level help synopsis and command list exclude private entry points.
* {#s-vx7d4m <m-h2r9kv} Each public command and nested subcommand accepts `--help` and displays its supported invocation forms and options.
* {#s-k8q3zn <arch,m-h2r9kv} A valid help request exits successfully without executing the selected command.
* {#s-j6w2pb <m-h2r9kv} Help for a command that accepts a configuration edit target describes the `in DIRECTORY` form.
* {#s-c7m4rg <arch,m-h2r9kv} Top-level help identifies the `tuicolor` alias and the installed manual pages.
* {#s-yr5j82 <m-h2r9kv} The section 1 `tuicolors` manual page documents the public command syntax, option defaults, and examples.
* {#s-w3kt8n <m-h2r9kv} The section 5 `tuicolors` manual page documents configuration locations, precedence, rule syntax, color expressions, and the state file format.
* {#s-a9dp4w <arch,m-h2r9kv} Each manual page cross-references the other by name and section.

## zsh integration

* {#s-tc0165 <arch} The zsh integration starts the monitor during interactive shell startup.
* {#s-a6gn8x <arch,m-m7nj2b} The zsh integration uses the CLI's registered terminal support to decide whether to start a monitor.
* {#s-tc0166 <arch} The zsh integration publishes working directory changes to the monitor.
* {#s-tc0167 <m-u3h7a5} Before executing a command, the zsh integration reports `working-<command>` with the name from zsh's execution event.
* {#s-tc0168 <arch} A command that exits zero reports `completed-<command>`.
* {#s-tc0169 <arch} A command that exits nonzero reports `error-<command>`.
* {#s-tc0170 <m-u3h7a5} Status rules such as `status(working-telnet)` apply to zsh commands even when there is no integration for the foreground app.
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
* {#s-n7wq4m <m-ks9hj2} Installing the Codex integration adds a default blocked sequence of completed followed by working to `~/.tuicolors`.
* {#s-tc0184 <arch} Installing the Codex integration migrates a previous generated blocked rule pair in place.
* {#s-zp8fx3 <arch,m-ks9hj2} Installing the Codex integration replaces the exact former generated blocked sequence `[$status(working), $status(completed)]` in place with completed followed by working.
* {#s-tc0185 <arch} Installing the Codex integration preserves custom blocked colors.
* {#s-tc0186 <arch} The Codex background preset uses 10% of the supplied color while working.
* {#s-tc0187 <arch} The Codex background preset uses 20% of the supplied color when completed.
* {#s-g6m4xz <m-ks9hj2} The Codex background preset alternates completed followed by working when blocked.
* {#s-tc0189 <arch} The Codex foreground preset uses the supplied color while working.
* {#s-tc0190 <arch} The Codex foreground preset uses 80% of the supplied color when completed.
* {#s-s8v5kp <m-ks9hj2} The Codex foreground preset alternates completed followed by working when blocked.

## Legacy configuration

* {#s-tc0192 <arch} The reader accepts legacy flat color settings.
* {#s-tc0193 <arch} A configuration save converts earlier color keys and references to structured status colors.
* {#s-tc0194 <arch} Session state writes use only the separate v3 state file.
