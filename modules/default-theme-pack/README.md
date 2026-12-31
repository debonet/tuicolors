# tuicolors theme catalog

From this directory, run `tuicolors theme install .` to register all 21 stock
themes. Tuicolors also registers this pack during setup. Apply Catppuccin
Mocha in the current directory and its descendants.

```sh
tuicolors set theme catppuccin_mocha
```

To register only this file manually, run `tuicolors theme install
./catppuccin_mocha.yml` from the pack directory.

The bundled fallback palette is [default.yml](default.yml). A checkout
installation stores it at `~/.local/share/tuicolors/themes/default.yml`.

Use `tuicolors set 'dir(.).app(codex).theme' catppuccin_mocha` to apply the theme
to Codex in the current directory only.

| Family | Dark | Light |
| --- | --- | --- |
| Catppuccin | `catppuccin_frappe`, `catppuccin_macchiato`, `catppuccin_mocha` | `catppuccin_latte` |
| GitHub | `github_dark_default` | `github_light_default` |
| Nightfox | `carbonfox`, `duskfox`, `nightfox`, `nordfox`, `terafox` | `dawnfox`, `dayfox` |
| Nord | `nord` | `nord_light` |
| One Half | `one_half_dark` | `one_half_light` |
| Rosé Pine | `rose_pine`, `rose_pine_moon` | `rose_pine_dawn` |

Each theme pairs the source background with a 24% blend of ANSI color 4
and labels the pair `theme.lighter` and `theme.darker` by background
luminance. Your status selectors decide which variant to use for working and completed. Error still
uses a 30% blend of ANSI color 1. The themes inherit app-specific blocked
colors. With the Codex defaults, blocked alternates between the active
working and completed colors for both channels.

Each lighter and darker variant includes a coordinated cursor fill and text
pair and a matching ANSI palette. A status can use the whole variant to apply
its terminal colors, cursor colors, and palette together.

The source palettes are the iTerm2 exports at revision `7f9d673`. The
collection's license index identifies the selected palettes as MIT-licensed.
See [LICENSE](LICENSE) for copyright notices and terms.
[Palette files](https://github.com/mbadolato/iTerm2-Color-Schemes/tree/7f9d67321b596155727a410f5f97533dee450b12/schemes)
and [license index](https://github.com/mbadolato/iTerm2-Color-Schemes/blob/7f9d67321b596155727a410f5f97533dee450b12/licenses.yml).

## Palette authors

- Catppuccin. [Catppuccin palette](https://github.com/catppuccin/palette)
- Primer. [GitHub Theme](https://github.com/primer/github-vscode-theme)
- James Simpson. [Nightfox](https://github.com/EdenEast/nightfox.nvim)
- Sven Greb. [Nord for iTerm2](https://github.com/nordtheme/iterm2)
- Son A. Pham. [One Half](https://github.com/sonph/onehalf)
- mvllow. [Rosé Pine](https://github.com/rose-pine/build)
