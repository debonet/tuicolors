# tuicolors theme catalog

These 20 themes are ready to install individually. Run this from the repository
root to install and apply Catppuccin Mocha in the current directory and its
descendants.

```sh
tuicolors theme install themes/catppuccin_mocha.yml
tuicolors set theme catppuccin_mocha
```

Add `--app codex` to apply the theme to Codex, or `--dir .` to limit the change
to the current directory.

| Family | Dark | Light |
| --- | --- | --- |
| Catppuccin | `catppuccin_frappe`, `catppuccin_macchiato`, `catppuccin_mocha` | `catppuccin_latte` |
| GitHub | `github_dark_default` | `github_light_default` |
| Nightfox | `carbonfox`, `duskfox`, `nightfox`, `nordfox`, `terafox` | `dawnfox`, `dayfox` |
| Nord | `nord` | `nord_light` |
| One Half | `one_half_dark` | `one_half_light` |
| Rosé Pine | `rose_pine`, `rose_pine_moon` | `rose_pine_dawn` |

Each theme uses the source palette's background for `completed*`. Working
blends in 24% of ANSI color 4, and error blends in 30% of ANSI color 1.
Blocked alternates the completed background with a 28% blend of ANSI color 3
every 800 ms. The patterns also cover shell states such as `working-ls`.
The source foreground is used where it meets 4.5:1 contrast. A few states
use an alternate text color, and blocked keeps the same text color through
both background frames.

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
