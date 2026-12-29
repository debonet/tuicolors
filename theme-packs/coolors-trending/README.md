# Coolors Trending Theme Pack

This pack contains 192 terminal themes derived from public Coolors Trending
palettes. Each YAML file links to its source palette. [Coolors Trending](https://coolors.co/palettes/trending)

Each theme has a lighter and darker background and a foreground for each.
The pack uses original swatches where possible, with occasional shade
adjustments to keep the backgrounds distinct and reach at least 4.5:1
foreground contrast. The theme descriptions and names are written for this
pack.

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
