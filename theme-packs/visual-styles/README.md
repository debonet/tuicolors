# Visual Styles Theme Pack

Use these themes on their own or layer them with a palette by adding their
named includes after the palette in `.tuicolors`.

| Theme | Effect |
| --- | --- |
| `cursor_block`, `cursor_bar`, `cursor_underline`, `cursor_box` | Steady filled block, bar, underline, or hollow block |
| `title_working` | Adds a working label while work is in progress |
| `title_app_status` | Adds the current app and an activity label |
| `title_directory` | Adds the current working directory |
| `wallpaper_blocked`, `wallpaper_error` | Show large amber **BLOCKED** or rose **ERROR** text in the corresponding state |
| `style_focus` | Nord, bar cursor, and app and activity titles |
| `style_alert` | GitHub Dark Default, underline cursor, working and blocked titles, and the blocked wallpaper |

```sh
tuicolors theme install theme-packs/visual-styles
tuicolors set theme style_focus
```

The combined themes reference `nord` and `github_dark_default` from
the [Default Theme Pack](../../modules/default-theme-pack/README.md). Tuicolors
setup registers both packs. If you install the Visual Styles pack separately,
install the Default Theme Pack to use the combined themes.

```yaml
- include: nord
- include: cursor_underline
- include: title_directory
```

Wallpaper themes carry their PNG files alongside their YAML. Live wallpaper
and hollow cursor support depend on the terminal adapter. Ghostty's live
terminal controls support the bar, filled block, and underline shapes.
Its hollow block and wallpaper are configuration options.
