# Configuration and terminal colors

* {#m-n2h9f4} USER: "If no .tuicolors files are defined, then running tuicolors should have no effect"
* {#m-d3v8b7} USER: "A theme is a named, reusable bundle of background and font rules. A `theme:` entry inserts the theme’s rules at that exact position in the surrounding YAML list. Theme expansion operates on parsed YAML entries, so the same fragment can be inserted at different indentation levels."
* {#m-j4s6e8} USER: "Within an ordered list, **the last matching rule wins for each color channel**. A later wildcard can override an earlier exact match. Put the catchall first when specific exceptions should win. Configuration files still cascade from home through parent directories to the current directory."
* {#m-b6p3v9} USER: "Obviously this huge table of colors should live externally from the code, in a dedicated file."
* {#m-g4k8f2} USER: "allow any non-aphanum as well as <nothing> to match space" The user gave `long-distance`, `longdistance`, `long_distance`, and `long.distance` as spellings of the color “long distance.”
* {#m-w7q2c6} USER: "we need a tuicolors restart command which kicks all the running tuicolors and gets them to rerun the latest code"
* {#m-y6g8v2} USER: "When you `set theme` it should remove the old `include` from wherever it was in the file and put the new include at the bottom."
* {#m-u3h7a5} USER: "The reason for that change is so that we can do thing that color running apps without having special app handlers (and supporting hooks in the code) e.g.:" The user gave `color-working-telnet: green` as an example of coloring a command via zsh.
* {#m-p8j2s5} USER: "So then we should change the rule for `set color`: instead of making the font an opposite_brightness of the bg color, it should make the font white if the bg color is darker than mid gray, or black if it is lighter than mid gray."
