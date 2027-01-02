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
* {#s-5c0075 <m-r5j8vk} State scopes use `state(<pattern>)`.
* {#s-tc0018 <arch} Directory and application scopes may appear at the top level or inside each other.
* {#s-tc0019 <arch} A rule matches when all of its enclosing selectors match.
* {#s-tc0020 <arch} Directory selectors match the working directory relative to the configuration file.
* {#s-tc0021 <arch} `directory(.)` matches only the directory that contains the file.
* {#s-tc0022 <arch} `directory(*)` matches the directory that contains the file and its descendants.
* {#s-tc0023 <arch} A top-level app scope has the directory specificity of `directory(*)`.
* {#s-5c0001 <m-r5j8vk,arch} Application and state selectors match the reported names with shell globs.
* {#s-5c0002 <m-r5j8vk,arch} The `rules` value in `.tuicolors` and each scope body accept ordered YAML mappings and sequences of one-key entries.
* {#s-tc0026 <arch} An ordered sequence may repeat an entry key.
* {#s-y3k8jm <arch} A recursive YAML alias in an application or directory scope reports a circular YAML scope and identifies the source file and line.
* {#s-tc0027 <arch} A relative state-file path resolves from the application's working directory.
* {#s-tc0028 <arch} The reader accepts legacy `directory-<pattern>` and `app-<pattern>` selectors.
* {#s-tc0029 <arch} Editing a config converts legacy directory and app selectors to the parenthesized form.

## Configuration versions and migration

* {#s-5c0061 <m-r5j8vk,arch} A `.tuicolors` file written by tuicolors begins with `version` containing the full tuicolors release number followed by `rules` containing the configuration body.
* {#s-k7v4jp <m-r5j8vk,m-d8k4vw,arch} Configuration reads check the stored major version and apply any registered compatible migrations before using the configuration rules.
* {#s-5c0063 <m-r5j8vk} Reading an unversioned or supported pre-5 configuration migrates it to the versioned document format.
* {#s-5c0064 <m-r5j8vk} The version-5 configuration migration renames `status(...)` rule selectors to `state(...)`.
* {#s-5c0065 <m-r5j8vk} The version-5 configuration migration renames `$status(...)` references to `$state(...)`.
* {#s-5c0066 <m-r5j8vk,s-tc0026,arch} Configuration migration preserves the order and precedence of the original rules, including when renamed selectors share an identical key.
* {#s-5c0067 <m-r5j8vk,arch} Configuration migration preserves settings and YAML data unrelated to the state syntax.
* {#s-5c0068 <m-r5j8vk,arch} A read of a supported old format applies each available migration in ascending major-version order until the file reaches the current major version.
* {#s-5c0069 <m-r5j8vk,arch} A successful migration on a configuration read outside an edit replaces the file atomically under the same lock as configuration edits.
* {#s-5c0070 <m-r5j8vk,s-jx3z6n,arch} A configuration edit persists its required migrations together with the validated edit under the configuration lock.
* {#s-z5q8mf <m-d8k4vw} The migration to 5.0.2 prepends any missing default `state(launched)` and `state(launched*)` aliases to an older home configuration and preserves the order of existing rules.
* {#s-f4m9vr <m-d8k4vw,arch} The launch-alias migration applies only to the home configuration, so a project does not receive defaults that could shadow home rules.
* {#s-n8q2kh <m-d8k4vw,arch} Once a home file reaches 5.0.2, users can remove the default launch aliases without them being reapplied on reads.
* {#s-5c0071 <m-r5j8vk,arch} A configuration version with no supported migration path reports an error identifying the file and version without rewriting the file.
* {#s-5c0072 <m-r5j8vk} Configuration field paths use `state(...)` for state selectors.
* {#s-5c0073 <m-r5j8vk,arch} Including a legacy theme interprets its `status(...)` rule selectors and `$status(...)` references as their `state` equivalents without rewriting the theme file.

## Activity settings

* {#s-v8m4qa <m-w4c8qp} A configuration, directory scope, or app scope accepts `timeouts.idle` as a YAML sequence of elapsed inactivity thresholds in milliseconds.
* {#s-5c0003 <m-v6w4np,s-v8m4qa} A state scope accepts `timeouts.idle` as a YAML sequence of elapsed inactivity thresholds in milliseconds.
* {#s-f4d2nk <m-w4c8qp,s-tc0015} The last matching `timeouts.idle` definition wins in the configuration cascade.
* {#s-b6r7wp <m-w4c8qp,arch} An invalid `timeouts.idle` reports the source location when available and requires thresholds to be strictly increasing positive finite numbers.
* {#s-5c0004 <m-v6w4np,s-f4d2nk,s-5c0001} `AppConfig.idle_timeouts_for(state)` exposes the effective inactivity thresholds for the supplied reported state as a tuple of seconds, empty when no definition applies.
* {#s-5c0005 <m-v6w4np,s-tc0127,s-r4m8wq,arch} A command-specific shell state with no matching idle-timeout definition uses its plain state's idle-timeout definition.
* {#s-5c0006 <m-h4z8pk,s-f4d2nk,s-5c0001} With `fallback=False`, `AppConfig.idle_timeouts_for(state)` uses the supplied state name as the sole candidate for matching state selector globs.
* {#s-5c0007 <m-v6w4np,s-f4d2nk,arch} A matching empty `timeouts.idle` sequence disables inherited inactivity thresholds for that state.
* {#s-5c0008 <m-w4c8qp,m-v6w4np,s-v8m4qa} `AppConfig.idle_timeouts` exposes the effective inactivity thresholds declared outside state scopes as a tuple of seconds, empty when the sequence is empty or absent.
* {#s-5c0009 <m-n5w8fz,s-tc0014,s-5c0001} With `fallback=False`, `AppConfig.color` resolves each channel using only state selectors whose glob matches the supplied state name.
* {#s-5c0010 <m-n5w8fz,s-5c0021,s-5c0001} With `fallback=False`, `AppConfig.visuals` resolves each visual field using only state selectors whose glob matches the supplied state name.

## Git ignore rules

* {#s-tc0030 <arch} Saving configuration or writing state in a Git worktree adds `.tuicolors-state` and `.tuicolors-state.lock` to the nearest repository root's `.gitignore`.
* {#s-tc0031 <arch} A write to a custom state file also adds its path and its lock to that repository's `.gitignore`.
* {#s-tc0032 <arch} Saving configuration in a Git worktree adds `.tuicolors.lock` to the nearest repository root's `.gitignore`.
* {#s-tc0033 <arch} The top-level `allow-in-git` in `~/.tuicolors` sets the default Git policy for project configurations, and that default is false when absent.
* {#s-tc0034 <arch} A project `allow-in-git` setting overrides the home policy for that configuration file.
* {#s-tc0035 <arch} A configuration save applies the Git preference and preserves the relative order of existing ignore entries.

## Color expressions

* {#s-tc0036 <arch} The `colors.bg` and `colors.font` declarations set the background and foreground channels independently.
* {#s-5c0011 <arch} A `colors` mapping outside a state scope applies to every state in its containing scope.
* {#s-h8g4t5 <m-y3k9fd} A `colors` rule such as `colors: $theme.lighter` takes both channels from the named theme variant after the configuration cascade.
* {#s-q6v2zc <m-w4c8qp,s-h8g4t5} A `colors` value such as `$theme.darker.colors` takes both channels from the named theme variant's color pair.
* {#s-5c0012 <m-w4c8qp,s-5c0034,s-5c0036} A `colors` list such as `[$theme.lighter, $theme.darker]` sequences the terminal color channels of the named variants in order using the existing color timing rules.
* {#s-5c0013 <m-w4c8qp,s-tc0036} A theme sequence assigned to `colors` leaves all state visual fields to their own rules.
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
* {#s-tc0052 <arch} A sequence frame defaults to 500 ms.
* {#s-g3d9u6 <m-k6r4yp,arch} A top-level color sequence repeats when its last item completes.
* {#s-q9v4e2 <m-k6r4yp} A YAML color sequence accepts a nested sequence as a single pattern item.
* {#s-m3c7y8 <m-k6r4yp,arch} An unsuffixed nested sequence plays for one natural pass within its enclosing sequence.
* {#s-j9f4m6 <m-k6r4yp} A numeric suffix gives the preceding pattern a total play time in milliseconds.
* {#s-v5q2n4 <m-k6r4yp,arch} The case-insensitive suffix `stop` gives the preceding pattern unbounded play time.
* {#s-n8z3m7 <m-k6r4yp,arch} A recursive YAML sequence used as a color pattern reports a configuration error.
* {#s-5c0014 <arch} When YAML reads an unquoted hexadecimal state color as a comment, the missing-color error identifies the source file, line, and state channel and tells the user to quote the hexadecimal value.

### Expanded color frames

* {#s-n9e2k6 <m-k6r4yp,arch} Within the expanded `(expression, seconds)` frame format, a timed compound pattern may appear as a `ColorWindow` expression exposing its child frames through `.frames`.
* {#s-k4a9r2 <m-k6r4yp,arch} A color window exposes one copy of its child frames regardless of how many times the child plays within the window.
* {#s-c7h2f4 <m-k6r4yp,arch} The expanded frame duration represents explicit `stop` with positive infinity and an untimed scalar color with `None`.

## State visuals

* {#s-5c0015 <m-h6m4vs,arch} A state `wallpaper` accepts a nonempty file path, resolving relative paths from the file that defines the field and expanding `~/` from the user's home directory.
* {#s-5c0016 <m-h6m4vs,arch} A state `title` accepts a single sed-style `s/pattern/replacement/` substitution with an optional `g` flag.
* {#s-v9k3fy <m-h6m4vs,arch} A title substitution accepts numbered capture references and `&` for the whole match in the replacement.
* {#s-ty6q9p <m-v7q9jm} In a title replacement, `$app` and `${app}` expand to the application supplied to `.apply(original, app=...)`.
* {#s-tt8k2r <m-v7q9jm} In a title replacement, `$dir` and `${dir}` expand to the working directory path supplied to `.apply(original, directory=...)`.
* {#s-td4m7v <m-v7q9jm,arch} A backslash before the dollar sign keeps a title replacement variable literal.
* {#s-tr5c8n <m-v7q9jm,arch} A title replacement inserts application and directory values literally, without interpreting any characters in the values as substitution syntax.
* {#s-5c0017 <m-h6m4vs,arch} A state `shader` accepts a lowercase extension identifier containing letters, digits, underscores, or hyphens and beginning with a letter or digit.
* {#s-bc7h4m <m-h6m4vs,m-v7q9jm} A `cursor.shape` accepts `block`, `box`, `bar`, or `underline`, optionally prefixed by `blinking`.
* {#s-w8k3yn <m-n8c4yp,m-h6m4vs} The `cursor.colors.bg` and `cursor.colors.font` fields independently accept the color expressions and animations described in [Color expressions](#color-expressions) and [References](#references).
* {#s-5c0018 <m-n8c4yp,arch} A `cursor` rule outside a state applies to every state in its enclosing directory or application scope.
* {#s-c7hf2z <m-n8c4yp} A rule such as `cursor: $theme.lighter` takes its cursor colors from the corresponding `colors` channels of the named theme variant after the configuration cascade.
* {#s-n4ga8p <m-n8c4yp,arch} A cursor theme reference supplies only cursor color fields, leaving both the terminal colors and cursor shape to their own rules.
* {#s-j9sv3h <m-n8c4yp,arch} A YAML null for `cursor.colors` clears both cursor color channels.
* {#s-x8bp6t <m-n8c4yp,arch} A YAML null for `cursor` clears its shape and both color channels.
* {#s-b2wn6f <m-p9q6jf} The `selection.colors.bg` and `selection.colors.font` fields independently accept the color expressions and animations described in [Color expressions](#color-expressions) and [References](#references).
* {#s-5c0019 <m-p9q6jf,arch} A `selection` rule outside a state applies to every state in its enclosing directory or application scope.
* {#s-t6qp3h <m-p9q6jf,arch} A rule such as `selection: $theme.lighter` takes its selection colors from the corresponding `colors` channels of the named theme variant after the configuration cascade.
* {#s-z3dr9v <m-p9q6jf,arch} A selection theme reference supplies only selection color fields.
* {#s-v5ma2y <m-p9q6jf,arch} A YAML null for `selection` or `selection.colors` clears both selection color channels.
* {#s-5c0020 <m-h6m4vs,arch} When a state references a whole theme variant, its visual fields resolve from that variant after the configuration cascade.
* {#s-5c0021 <arch,m-h6m4vs} The last matching state entry wins independently for each visual field, with the same state-family fallback as the color channels and a final fallback to `completed`.
* {#s-6crx8k <arch,m-h6m4vs} An explicit YAML null clears the visual field and prevents fallback for that field.
* {#s-r5twq8 <arch,m-h6m4vs} An invalid visual value reports its field and source location when available.
* {#s-gb3d4v <arch,m-p9q6jf,m-n8c4yp,m-h6m4vs,m-p7k2za} `AppConfig.visuals(state, *, exact_pattern=False)` returns a flat mapping of visual fields keyed by dotted path, omitting absent fields and returning `None` for explicit resets.
* {#s-5c0022 <arch,m-h6m4vs} `AppConfig.visuals` with `exact_pattern=True` selects state entries with exactly the supplied selector and skips state-family and `completed` fallback.
* {#s-k5uf2c <arch,m-h6m4vs} `AppConfig.visuals` returns wallpaper paths, shader identifiers, and cursor shapes as strings.
* {#s-q7bn5r <arch,m-n8c4yp,m-h6m4vs} `AppConfig.visuals` returns each configured cursor color in the same expanded frame format as a terminal color channel.
* {#s-r6av8x <arch,m-p9q6jf} `AppConfig.visuals` returns each configured selection color in the same expanded frame format as a terminal color channel.
* {#s-c4x9jy <arch,m-h6m4vs} A resolved title substitution exposes its original expression as `.source` and transforms a supplied original title through `.apply(original)` without executing commands.

### ANSI palettes

* {#s-5c0023 <m-p7k2za} A state or named theme variant accepts `palette` entries for `black`, `red`, `green`, `yellow`, `blue`, `purple`, `cyan`, and `white`.
* {#s-jbr72v <m-p7k2za} Each palette entry accepts independent `bg` and `font` color expressions, including the ordinary color animations and references.
* {#s-5c0024 <m-p7k2za,s-5c0021,s-vr2n7m} Palette channels, including channels supplied by whole theme variants, participate in the cascade independently using their full dotted paths.
* {#s-hqp5x6 <m-p7k2za,s-gb3d4v} `AppConfig.visuals` returns an effective palette channel under `palette.<name>.<bg|font>` as expanded color frames.
* {#s-lf7zp4 <m-p7k2za,s-r5twq8} Invalid palette names, channel names, and values report the affected path and source location when available.
* {#s-y4aj86 <m-p7k2za,s-6crx8k} A YAML null for a palette channel explicitly resets that channel.

## References

* {#s-tc0054 <arch} An entry with an ordinary name stores its YAML value for all apps at directory scope or for matching apps at app scope.
* {#s-5c0025 <m-y3k9fd,arch} An ordinary value under `state(*)` is available to color expressions in the enclosing scope.
* {#s-tc0055 <arch} Later matching definitions replace earlier definitions of the same name.
* {#s-tc0056 <arch} A color expression reads a stored value with `$name`.
* {#s-5c0026 <arch,m-r5j8vk} A color expression reads an effective state channel with a reference such as `$state(working).colors.bg` or `$state(working).colors.font`.
* {#s-tc0058 <arch} A named value accepts any YAML data, and a color expression requires the referenced value to resolve to a color or sequence.
* {#s-tc0059 <arch} References resolve after the full configuration cascade and theme expansion, including when the referencing rule comes from home.
* {#s-tc0060 <arch} A modifier on a reference applies to each referenced frame.
* {#s-5c0027 <m-k6r4yp,s-tc0056,s-5c0026} An unsuffixed color reference in a sequence plays one natural pass of the referenced value with its frame timing intact.
* {#s-tc0062 <arch} A missing or circular reference reports the requested rule and its source location when available.
* {#s-5c0028 <arch,m-r5j8vk} A state rule can sequence the effective colors of named states for both channels using values such as `[$state(working), $state(completed)]`.
* {#s-5c0029 <arch} In a state sequence, a missing working color falls back to the completed color for that channel.
* {#s-tc0066 <arch} An unset channel uses the terminal default.
* {#s-5c0030 <arch} An undefined state or a circular state reference in a sequence reports a configuration error.
* {#s-5c0031 <m-w4c8qp,s-5c0026,s-tc0059} A scalar state alias such as `state(blocked-idle): $state(blocked)` takes the named state's effective terminal colors.
* {#s-5c0032 <m-w4c8qp,s-5c0021,s-tc0059} A scalar state alias takes the named state's effective visual fields, including cursor and ANSI palette settings.
* {#s-5c0033 <m-w4c8qp,s-tc0062} A cycle through scalar state aliases reports a state-reference error.
* {#s-l4p8mz <m-j4t8rw} A scalar alias from a state prefix ending in `*` to another state prefix ending in `*` resolves the target by carrying across the matched suffix for both colors and visual fields.
* {#s-d6n4qp <m-j4t8rw,arch} The configuration reports an app as individually configured when matching rules have an app selector narrower than the catchall `app(*)`.
* {#s-vm2g9x <m-p7k2za,s-tc0059} A `colors` value can reference a theme palette entry, as in `colors: $theme.lighter.palette.black`, taking `bg` and `font` from the corresponding leaves of that entry.
* {#s-r3j7vf <m-p7k2za,s-tc0059} A theme's palette entries and other color channels can reference one another regardless of declaration order.
* {#s-h5n7t9 <m-p7k2za,s-tc0059} `$theme.<variant>.<palette-name>.<channel>` is shorthand for `$theme.<variant>.palette.<palette-name>.<channel>`.
* {#s-5c0034 <m-p7k2za,s-5c0028,s-5c0027} A state list such as `[$theme.darker, $theme.lighter]` sequences corresponding color leaves across the referenced variants, including terminal, palette, cursor, and selection channels, in the order given.
* {#s-5c0035 <m-p7k2za,s-5c0028} A sequence of named state references also sequences their palette color leaves.
* {#s-5c0036 <m-k6r4yp,s-5c0028,s-5c0034} A timing suffix after a whole theme variant or state reference gives each corresponding color leaf the same total play window.
* {#s-5c0037 <m-p7k2za,s-5c0029,s-tc0015} In a theme variant sequence, a color leaf absent in one variant uses its first defined value in the sequence for that step, while a leaf absent in every variant follows the ordinary cascade.
* {#s-rx6v92 <m-p7k2za,arch} A color leaf explicitly reset in a theme variant contributes a terminal-default frame when sequenced alongside a defined color.
* {#s-e5qj9v <m-p7k2za,arch} A theme variant sequence uses the first defined value, including an explicit reset, for each non-color visual field.

## Themes

* {#s-v7x3nd <m-v4p8sx} `include: theme(NAME)` reads the theme from the installation's bundled packs when present, falling back to the user's theme registry.
* {#s-m4d8tk <m-v4p8sx} `include: app(NAME)` reads `tuicolors_apps/NAME/theme` from the installation.
* {#s-h9v3cm <m-v4p8sx,arch} A bare `app_NAME` include uses the packaged app theme when available, otherwise retaining legacy named-theme lookup.
* {#s-j3k8wm <m-v4p8sx,arch} A bare regular name keeps the legacy user-registry lookup and falls back to the bundled theme when no personal copy exists.
* {#s-w4k7tv <m-v4p8sx} The named theme catalog combines shared and personal entries, with each regular theme name listed once.
* {#s-r6j4qn <m-v4p8sx} Setting or adding a named theme writes `include: theme(NAME)`.
* {#s-b8m3vx <m-v4p8sx,arch} Replacing a directory's palette includes preserves its application integration includes.

* {#s-tc0068 <arch} An installed theme accepts a YAML mapping or a sequence of one-key entries.
* {#s-tc0069 <m-d3v8b7} `include: name` inserts the installed theme's entries at the position of the include.
* {#s-nh2f6k <m-v7q9jm,s-tc0069,s-tc0073} Including a named theme assigns that name to `theme.name` at the position and scope of the include, even when the theme contains only rules.
* {#s-tc0070 <arch} An include may name a YAML file relative to the file containing the include.
* {#s-nr8g4w <m-v7q9jm,s-tc0070} An include by YAML path leaves `theme.name` to the entries it expands.
* {#s-tc0071 <m-d3v8b7} `theme: name` remains a legacy spelling for an installed theme reference.
* {#s-tc0072 <arch} Directory and application scopes may contain color rules, named values, state-file settings, palette definitions, theme references, and child scopes.
* {#s-tc0073 <m-d3v8b7} A theme's entries take the scope of the include.
* {#s-tc0074 <arch} A theme may include other installed themes.
* {#s-ni7c3q <m-v7q9jm,s-tc0074} A named theme's own `theme.name` takes precedence over the names of its constituent themes in the same scope.
* {#s-tc0075 <arch} A theme may expand at more than one position.
* {#s-tc0076 <arch} A `theme` mapping accepts a human-readable `description`.
* {#s-tc0077 <arch} A `theme` mapping defines named palette variants, such as `lighter` and `darker`.
* {#s-tc0078 <arch} A palette variant can contain a `colors` mapping with `bg` and `font` entries.
* {#s-5c0038 <m-v7q9jm,s-5c0020} A palette variant accepts `cursor`, `selection`, `title`, `wallpaper`, and `shader` fields alongside `colors`, using the same syntax as state visuals.
* {#s-5c0039 <arch} A state accepts an inline `colors` mapping or a whole palette variant such as `$theme.darker`.
* {#s-tc0080 <arch} A color channel accepts a palette field reference such as `$theme.darker.colors.bg` or `$theme.darker.colors.font`.
* {#s-5c0040 <arch} Directory, app, and state selectors are optional.
* {#s-tc0082 <arch} Palette fields follow the configuration cascade and can be overridden independently.
* {#s-vr2n7m <m-v7q9jm,s-tc0082} When themes compose or override the same variant, each visual field cascades independently, including individual cursor and selection color channels.
* {#s-5c0041 <arch} Bundled themes define palette variants independently of assignments to working and completed states.

## Functional themes

* {#s-uz8p4m <m-g7v2kx,s-tc0073} An `include: function(NAME)` entry is valid in the same scopes as an ordinary theme include.
* {#s-ps4h9x <m-g7v2kx,s-nm4r8p} A function include name starts with a lowercase ASCII letter and contains only lowercase ASCII letters, digits, underscores, and hyphens.
* {#s-h7r2km <m-g7v2kx,s-tc0069,s-tc0073} The returned rules enter the cascade at the include's position and scope.
* {#s-j6p3hv <m-g7v2kx,s-nh2f6k} A function include defines `theme.name` from the include name at the same point in the cascade.
* {#s-q4m9vk <m-g7v2kx,arch} Function lookup checks executable files named `NAME` in the user registry, then the Homebrew registries, then the functions bundled with tuicolors.
* {#s-q7b3zk <m-g7v2kx,arch} Function lookup is limited to those registries and bundled functions, independently of the current directory and `PATH`.
* {#s-n7v3jd <m-g7v2kx,arch} The user function registry is `$XDG_CONFIG_HOME/tuicolors/functions` with `~/.config/tuicolors/functions` as the default when `XDG_CONFIG_HOME` is unset or empty.
* {#s-w6k2yb <m-g7v2kx,arch} The Homebrew function registries are `share/tuicolors/functions` under the first nonempty prefix in `TUICOLORS_HOMEBREW_PREFIX` and `HOMEBREW_PREFIX`, followed by the same path under `/opt/homebrew` and then `/usr/local`.
* {#s-r9j5hq <m-g7v2kx} An external function receives the absolute resolved working directory, the app name, and the effective state name as three literal command-line arguments in that order.
* {#s-f8v6mw <m-g7v2kx,s-tc0068} An external function returns its rules on standard output as a UTF-8 YAML mapping or an ordered sequence of one-key rule entries.
* {#s-v2k7jr <m-g7v2kx,arch} A returned rule document may not contain another include directive, including the legacy named-theme shorthand.
* {#s-c8q4jn <m-g7v2kx,arch} A returned rule document may not set `state-file`.
* {#s-b5w7pz <m-g7v2kx,arch} An external function that takes longer than two seconds reports a timeout.
* {#s-d2y6hk <m-g7v2kx,s-tc0099,s-tc0100} A missing function, invocation failure, or invalid output reports the function name and include location when available.
* {#s-g6p8vr <m-g7v2kx,s-d6n4qp,arch} Loading a configuration exposes its state paths and app scopes without calling any functions.
* {#s-k8j2wf <m-g7v2kx,s-tc0019,arch} `Config.for_app(app, state=STATE)` evaluates only the function includes whose containing directory and app scopes match that context.
* {#s-m4r7vc <m-g7v2kx,arch} `Config.for_app(app)` resolves static rules without calling functions.
* {#s-y3k5np <m-g7v2kx,arch} A configuration snapshot reuses a function's result for repeated evaluations of the same directory, app, and state.
* {#s-t8m2hv <m-g7v2kx,arch} The configuration snapshot exposes change stamps for every function registry candidate consulted during lookup, including absent candidates.

### Directory theme function

* {#s-u5q7px <m-g7v2kx} The bundled `directory` function returns a palette determined by the working directory name and stable across invocations, apps, and states.
* {#s-q9f4mz <m-e6j5sp,arch} The `directory` function infers its primary hue from ordinary color words and semantic word families in the basename, such as blue for ocean, green for forest, and purple for lavender.
* {#s-h6v3jx <m-e6j5sp,arch} A hue-bearing word in a basename keeps its hue family when followed by a descriptor that adds no competing color association.
* {#s-c4b9yp <m-e6j5sp,arch} Hue inference recognizes separated words and camel-case components in a basename.
* {#s-n2p7kw <m-e6j5sp,arch} When the basename has no recognized hue association, the `directory` function chooses a deterministic primary hue from the normalized name.
* {#s-a7m2zr <m-g7v2kx,s-tc0077,s-tc0078,s-5c0041} The `directory` function returns `lighter` and `darker` variants with distinct terminal backgrounds ordered by relative luminance.
* {#s-e2h8kp <m-g7v2kx,s-5c0023,s-jbr72v} Each `directory` variant defines the foreground and background channels for all eight ANSI palette entries.
* {#s-j7w4nz <m-g7v2kx,s-pm4w6x,s-t9v4hx,arch} A `directory` variant's terminal color pair and each of its ANSI color pairs meet a WCAG sRGB contrast ratio of at least 4.5:1.
* {#s-k2q9my <m-g7v2kx,s-pm4w6x,arch} Each ANSI foreground in a `directory` variant meets a WCAG sRGB contrast ratio of at least 4.5:1 against the variant's terminal background.

## Theme installation and selection

* {#s-tc0085 <arch} `tuicolors theme install [--replace] FILE` stores the theme in `$XDG_CONFIG_HOME/tuicolors/themes` or, by default, in `~/.config/tuicolors/themes`.
* {#s-b7m5rx <m-j8r4ky} The registry uses the theme identifier as the installed filename without a filename extension.
* {#s-h9r3kx <m-j8r4ky,arch} Registry migration moves previously installed YAML-suffixed theme files to their extensionless names without overwriting a different theme at the destination.
* {#s-tc0086 <arch} The installed name is a lowercase identifier derived from the file's stem.
* {#s-nm4r8p <m-v7q9jm,s-tc0086} Theme names can contain hyphens and underscores.
* {#s-tc0087 <arch} Replacing an installed theme requires `--replace`.
* {#s-tc0088 <arch} `tuicolors theme list` lists installed theme names.
* {#s-tc0089 <arch} `tuicolors theme uninstall NAME` removes the installed theme and preserves its configuration references.
* {#s-c4s7m2 <m-y3k9fd,arch} Setting a theme by name stores an include in the selected directory or application scope.
* {#s-tc0091 <arch} The default directory pattern for setting a theme is `*`.
* {#s-tc0092 <arch} Setting a theme for an app replaces that app section for the selected directory pattern, including equivalent app-first rules.
* {#s-tc0093 <m-y6g8v2} Setting a theme without an app removes earlier includes in equivalent directory scopes, including unscoped includes when the directory pattern is `*`.
* {#s-tc0094 <m-y6g8v2} Setting a theme puts the new include at the end of the selected configuration scope.
* {#s-tc0095 <arch} Setting a theme creates missing scopes.
* {#s-tc0096 <arch} Setting a theme validates the expansion before saving.
* {#s-tc0097 <arch} Setting a theme follows the atomic write and Git ignore policy used for configuration edits.
* {#s-tc0099 <arch} Invalid theme rules report the theme name and the source location when available.
* {#s-tc0100 <arch} A missing or circular theme include reports the include chain.
* {#s-a6u3kv <m-c8r5kp,s-tc0069} `add_theme(directory, directory_glob, app_glob, name)` appends an `include` for the named theme at the end of the selected directory or application scope.
* {#s-w9e5qn <m-c8r5kp} Adding a theme preserves existing rules and includes in their relative order.
* {#s-v8k4jx <m-c8r5kp,s-tc0095} Adding a theme creates any missing scopes addressed by the selectors.
* {#s-m9z2pt <m-c8r5kp,s-tc0075} Adding a theme already included in the selected scope appends another include for that theme.
* {#s-r8x6wd <m-c8r5kp,s-tc0096,s-tc0097} Adding a theme validates the expansion before atomically saving the configuration.
* {#s-j5k7yn <m-c8r5kp,s-tc0035} Adding a theme applies the normal configuration Git ignore policy.

## Theme packs

* {#s-h5xy9z <m-y6d4k2} `tuicolors theme install [--replace] PACK` installs the named YAML themes supplied by a theme pack.
* {#s-c5k9tw <m-j8r4ky} Theme packs can supply themes in extensionless files named by theme identifier.
* {#s-f8nd6q <m-y6d4k2} Theme packs can be installed and updated independently of the tuicolors application.
* {#s-c9qy2h <arch,m-y6d4k2} A theme installed from a pack resolves by the same name as the matching YAML theme installed individually.
* {#s-d3vp9w <m-y6d4k2} The Default Theme Pack uses the same installation operation as other theme packs.
* {#s-5c0042 <m-v7q9jm,s-5c0015} Installing a theme from a file or pack carries its referenced wallpaper assets under `wallpapers/<theme-name>/` alongside the installed theme, preserving their relative paths.

### Coolors Trending Theme Pack

* {#s-q9cx3m <arch,m-r4h8zk} The separately installable Coolors Trending Theme Pack contains between 180 and 220 distinct palettes from `https://coolors.co/palettes/trending`.
* {#s-t6vq2b <arch,m-r4h8zk} Each Coolors theme assigns palette colors to the `colors.bg` and `colors.font` fields of its `lighter` and `darker` variants.
* {#s-cc9g5r <m-v7q9jm,s-t6vq2b} Each Coolors theme provides a cursor background and foreground that coordinate with each of its two palette variants.
* {#s-5c0043 <m-p7k2za,s-5c0023,s-jbr72v} Each bundled Coolors theme defines both channels of all eight ANSI palette entries in its `lighter` and `darker` variants.
* {#s-pm4w6x <m-p7k2za,arch} In each bundled Coolors variant, each ANSI palette `font` color has an sRGB relative luminance contrast ratio of at least 4.5:1 against that variant's terminal background.
* {#s-t9v4hx <m-b7p9tg,arch} In each bundled Coolors variant, each ANSI palette `font` color has a contrast ratio of at least 4.5:1 against the background color paired with it.
* {#s-y7m3jb <m-b7p9tg} Each bundled Coolors theme has a distinct combination of lighter and darker ANSI palettes.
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
* {#s-5c0044 <m-y3k9fd,m-r5j8vk} A newly written ordinary field is nested under `dir(pattern)`, then `app(pattern)`, then `state(pattern)` in that order.
* {#s-a6x8m3 <m-y3k9fd,arch} An edit uses the same canonical path for compatible legacy rules addressing the selected scope when the rules can be relocated without changing their precedence.
* {#s-5c0045 <m-y3k9fd,arch,m-r5j8vk} `split_field_path(path)` returns the supplied `dir`, `app`, and `state` selectors and the remaining dot-separated field.
* {#s-v6b2n5 <m-y3k9fd} `split_field_path(path)` rejects duplicate or out-of-order selector prefixes.
* {#s-a9q5f2 <m-y3k9fd,arch} `split_field_path(path)` returns an empty field for a selector-only inspection path.
* {#s-5c0046 <m-y3k9fd,arch} `set_scoped_variable(directory, directory_glob, app_glob, state_glob, field, value)` assigns the field using the supplied selectors, preserving unrelated fields.
* {#s-5c0047 <m-v6w4np,s-5c0046} Setting `timeouts.idle` with an explicit state selector writes the sequence inside that state scope.
* {#s-5c0048 <m-s6j3cx} `clear_scoped_variable(directory, directory_glob, app_glob, state_glob, field)` removes every local definition of the field or its subtree at the exact supplied selectors.
* {#s-5c0049 <m-v6w4np,s-5c0048} Clearing `timeouts.idle` with an explicit state selector removes the local sequence at that selector.
* {#s-x4f8w2 <m-s6j3cx,s-tc0015} Clearing a local definition leaves the field absent so an inherited definition can apply.
* {#s-k7d2m5 <m-s6j3cx} Clearing a field preserves the other entries and their relative order.
* {#s-h8p4r6 <m-s6j3cx} Clearing a local field leaves definitions from other configuration files and included themes intact.
* {#s-5c0053 <m-s6j3cx,m-r5j8vk} Clearing a field that is already absent leaves a current-format `.tuicolors` file untouched.
* {#s-w9t2c4 <m-s6j3cx,s-n4ga8p,s-z3dr9v} Clearing `cursor.colors` or `selection.colors` also removes a theme reference stored as the value of the corresponding `cursor` or `selection` field.
* {#s-5c0054 <m-y3k9fd} A scoped theme definition or include is stored at its directory or application scope outside any state.
* {#s-b7r2q4 <m-y3k9fd,arch} An inline palette is written into the selected directory and application scope.
* {#s-tc0137 <arch} The inline palette records the base command in its description.
* {#s-tc0138 <arch} The inline palette uses 80% of the base RGB channels for the darker background and 120% for the lighter background.
* {#s-tc0139 <m-p8j2s5} The inline palette calculates each foreground with `contrast` using that variant's background.
* {#s-5c0055 <arch} The inline palette leaves the existing state assignments to variants intact.
* {#s-q5cc6n <m-y4dt5c} `tuicolors set VAR VALUE` assigns a named value or a dot-separated field in the selected configuration.
* {#s-r6mg2t <m-y4dt5c} An assignment to `theme.VARIANT.colors.CHANNEL` changes that channel while preserving the theme's other fields and the configuration outside the selected scope.
* {#s-bh4p2m <arch,m-y4dt5c} A variable assignment uses the existing atomic configuration write and Git ignore policy.
* {#s-jx3z6n <arch,m-y4dt5c} An invalid variable assignment leaves the configuration file unchanged.
* {#s-5c0056 <m-y3k9fd,arch} A background color edit writes a rule for the selected directory, application, and state.
* {#s-e2m5bk <arch} A valid `tuicolors color` edit can replace a selected rule whose unquoted hexadecimal value was parsed as a YAML comment.
* {#s-w3v8cz <arch} A color edit that supplies an invalid color expression is rejected without changing the configuration file.
* {#s-5c0057 <m-y3k9fd,arch} A state-file assignment writes `state-file` under `state(*)` for the selected directory and application.
* {#s-5c0058 <m-y3k9fd,arch} A `state-file` under `state(*)` selects the file used to determine the application state.
* {#s-5c0059 <m-y3k9fd,arch} A state-file assignment rejects any state selector other than `*`.
* {#s-t7x6kn <arch} A state-file assignment rejects absolute paths and paths to a `.tuicolors` configuration without changing the configuration file.
* {#s-tc0155 <arch} Applying a preset writes all of its state colors in one update.

## Legacy configuration

* {#s-tc0192 <arch} The reader accepts legacy flat color settings.
* {#s-5c0060 <arch} A configuration save converts earlier color keys and references to structured state colors.
