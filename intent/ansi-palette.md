# ANSI palettes and effect availability

* {#m-p7k2za} USER: "1) turn off wallpapers and shaders
   a) remove the themes that use them
   b) issue a warning when installed on a terminal that does not support them (only once)

  2) let's add ansi palette changes"

  The user specified `dir(*).app(*).status(*).palette` with `bg` and `font` values for black, red, green, yellow, blue, purple, cyan, and white. They also requested paired palettes for the lighter and darker variants of the bundled themes, reuse of palette pair and leaf definitions by reference, and whole-variant sequences such as `status(blocked): [ $theme.darker, $theme.lighter ]` that combine color leaves recursively.
