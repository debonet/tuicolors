# Independently installable theme packs

* {#m-y6d4k2} USER: "No. In addition, the first should be split farther, with the default themes being a separate module (e.g. the default theme \"package\", with other theme packages being similarly installable)." The first module in the proposal was Configuration and State.
* {#m-p4qx7d} USER: "And the Default Theme Pack should be an independent git subproject"
* {#m-r4h8zk} USER: "Now we're going to improve themes:

  1) go here https://coolors.co/palettes/trending and grab about 200 themes. Use your best judgement to pick which colors go in each of our four slots: {lighter,darker}.{fg,bg}

  2) we're going to make TUI that lets you pick a theme `tuicolors pick theme` it should just have a big list of themes, sorted by time last used, then alphabetically. (so recents are at the top). Up down arrows move up an down the list. On the right show two panels with the lighter and darker color setups. Enter selects the theme, escape exits without setting. All the usual args work --app and --dir"
* {#m-rw7g2h} USER: "remove "coolors_" prefix from all those themes.

  Allow pick theme to take a theme-pattern e.g. `tuicolors pick theme '*denim'`"
* {#m-c8r5kp} USER: "I see. So we need `tuicolors add theme cursor_block`" The user had selected `style_focus` and then used `set theme cursor_block`, which replaced the selected theme rather than layering the cursor style.
* {#m-h7v3qa} USER: "escape and q should exit the picker without making any changes. Make that fix"
* {#m-v4p8sx} USER: “Tuicolors should read themes directly from a shared directory owned by the installation. include: app_codex, the picker, and theme search can all use that directory. The installer can add include: app_codex to ~/.tuicolors, and everyone using the same installation gets theme updates automatically.” They also requested `include: app(codex)` to read `tuicolors_apps/codex/theme` and symmetric `include: theme(<themename>)` for palette themes.
