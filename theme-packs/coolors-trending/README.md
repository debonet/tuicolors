# Coolors Trending Theme Pack

This pack contains 192 terminal themes derived from public Coolors Trending
palettes. Each YAML file links to its source palette. [Coolors Trending](https://coolors.co/palettes/trending)

Each theme has lighter and darker variants with terminal colors, cursor
colors, and eight paired ANSI palette entries. ANSI accents take cues from
the original palette while keeping the live slot legible. Each slot's `font`
color has at least 4.5:1 contrast against the variant's terminal background.
The pack uses original swatches where possible, with occasional shade
adjustments to keep the backgrounds distinct and reach at least 4.5:1
foreground contrast. Cursor fill swatches contrast with their terminal
background, and the text under the cursor contrasts with the fill.
The theme descriptions and names are written for this pack.

Themes use short names such as `cobalt_denim`. Upgrading migrates themes with
the former `coolors_` prefix and preserves older includes and recent-use order.

Checkout and npm setup both register the pack. To install it separately, run
the following from the tuicolors checkout.

```sh
tuicolors theme install theme-packs/coolors-trending
tuicolors pick theme '*denim'
```

Add `--replace` to `theme install` when you want to replace themes that share
the pack's names.
