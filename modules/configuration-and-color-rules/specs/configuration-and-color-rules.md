# Configuration and Color Rules

Statement ids: complete

## Configuration files and the cascade

* {#s-tc0010 <arch} Configuration is UTF-8 YAML stored in `.tuicolors`.
* {#s-tc0011 <m-j4s6e8} The configuration cascade applies `~/.tuicolors` first when present, then the files from the root down to the working directory.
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
* {#s-y3k8jm <arch} A recursive YAML alias in an application or directory scope reports a circular YAML scope and identifies the source file and line.
* {#s-tc0027 <arch} A relative state-file path resolves from the application's working directory.
* {#s-tc0028 <arch} The reader accepts legacy `directory-<pattern>` and `app-<pattern>` selectors.
* {#s-tc0029 <arch} Editing a config converts legacy directory and app selectors to the parenthesized form.

## Git ignore rules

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
* {#s-g8r4mc <arch} When YAML reads an unquoted hexadecimal status color as a comment, the missing-color error identifies the source file, line, and status channel and tells the user to quote the hexadecimal value.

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
* {#s-tc0084 <arch} Bundled themes define palette variants independently of assignments to working and completed statuses.

## Theme installation and selection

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
* {#s-tc0099 <arch} Invalid theme rules report the theme name and the source location when available.
* {#s-tc0100 <arch} A missing or circular theme include reports the include chain.

## Theme packs

* {#s-h5xy9z <m-y6d4k2} `tuicolors theme install [--replace] PACK` installs the named YAML themes supplied by a theme pack.
* {#s-f8nd6q <m-y6d4k2} Theme packs can be installed and updated independently of the tuicolors application.
* {#s-c9qy2h <arch,m-y6d4k2} A theme installed from a pack resolves by the same name as the matching YAML theme installed individually.
* {#s-d3vp9w <m-y6d4k2} The Default Theme Pack uses the same installation operation as other theme packs.

### Coolors Trending Theme Pack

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

## Theme history

* {#s-a8wn4m <arch,m-r4h8zk} Theme history is stored separately from `.tuicolors`, under `$XDG_STATE_HOME/tuicolors` or `~/.local/state/tuicolors` if `XDG_STATE_HOME` is unset.

## Command-specific shell colors

* {#s-tc0127 <arch} A command-specific zsh state without a matching rule uses the corresponding plain state color.
* {#s-r4m8wq <arch,m-v4r7xz} For Bash, fish, and tcsh, a command-specific state without a matching rule uses the corresponding plain state color.

## Configuration edits

* {#s-tc0130 <arch} Directory patterns written by a command are relative to its selected configuration file.
* {#s-tc0136 <arch} `tuicolor set [--dir GLOB] [--app APP] color COLOR` writes an inline palette into the selected app and directory scope.
* {#s-tc0137 <arch} The inline palette records the base command in its description.
* {#s-tc0138 <arch} The inline palette uses 80% of the base RGB channels for the darker background and 120% for the lighter background.
* {#s-tc0139 <m-p8j2s5} The inline palette calculates each foreground with `contrast` using that variant's background.
* {#s-tc0140 <arch} The inline palette leaves the existing status assignments to variants intact.
* {#s-q5cc6n <m-y4dt5c} `tuicolors set VAR VALUE` assigns a named value or a dot-separated field in the selected configuration.
* {#s-t3wp9j <arch,m-y4dt5c} A variable assignment without `--dir` applies to directory pattern `*`.
* {#s-c5gs7h <arch,m-y4dt5c} A variable assignment applies at directory scope unless `--app` supplies an application scope.
* {#s-r6mg2t <m-y4dt5c} An assignment to `theme.VARIANT.colors.CHANNEL` changes that channel while preserving the theme's other fields and the configuration outside the selected scope.
* {#s-bh4p2m <arch,m-y4dt5c} A variable assignment uses the existing atomic configuration write and Git ignore policy.
* {#s-jx3z6n <arch,m-y4dt5c} An invalid variable assignment leaves the configuration file unchanged.
* {#s-tc0145 <arch} `tuicolors color [--dir GLOB] [--app GLOB] [--state GLOB] COLOR` writes a background rule to the selected configuration, with omitted selectors defaulting to `*`.
* {#s-e2m5bk <arch} A valid `tuicolors color` edit can replace a selected rule whose unquoted hexadecimal value was parsed as a YAML comment.
* {#s-w3v8cz <arch} A color edit that supplies an invalid color expression is rejected without changing the configuration file.
* {#s-tc0146 <arch} `tuicolors statefile [--dir GLOB] [--app GLOB] PATH` assigns a state file to the matching directory and app.
* {#s-t7x6kn <arch} A state-file assignment rejects absolute paths and paths to a `.tuicolors` configuration without changing the configuration file.
* {#s-tc0155 <arch} Applying a preset writes all of its state colors in one update.

## Legacy configuration

* {#s-tc0192 <arch} The reader accepts legacy flat color settings.
* {#s-tc0193 <arch} A configuration save converts earlier color keys and references to structured status colors.
