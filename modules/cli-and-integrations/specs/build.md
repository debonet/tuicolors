# Development commands

Statement ids: complete

## Development commands

* {#s-x5q3b8 <m-z7t3w8} Tuicolors resolves the Concord CLI from the developer's global installation.
* {#s-r6t4m2 <m-k8f4q2} `npm run validate` runs the Concord validation gate.
* {#s-j7d2n5 <m-k8f4q2} `npm run spec-coverage` runs Concord's specification coverage measurement.
* {#s-y3j8xq <arch,m-c8q3pr} `npm run spec-coverage` measures the required Default Theme Pack child project before measuring Tuicolors.
* {#s-f7k4pq <arch,m-k8f4q2} `npm test` runs `concord test`, which reuses successful test evidence when it is current.
* {#s-v6x8tn <arch,m-k8f4q2} `npm run test:full` runs all declared Concord test suites with `concord test --full`.
* {#s-j2w5me <arch} `npm run test:unittest` runs the Python suite directly through unittest.
* {#s-c8h2df <m-w2k3cx,m-n7r3pz} Concord indexes tuicolors's Python source and tests.
* {#s-f6k3zp <arch,m-n7r3pz} Concord runs the Python test suite through pytest when measuring specification coverage.
* {#s-j8z4fv <m-e7w2kh,s-r6t4m2} The pre-commit hook runs `concord validate --full` when staged changes include the bundled Default Theme Pack and `concord validate` otherwise.
* {#s-w7r3kx <m-e7w2kh,s-r6t4m2} The pre-commit hook prevents a commit when Concord validation fails.

## Distribution and installation

* {#s-j9v2zn <arch} The installed Tuicolors entry point finds its runtime modules relative to the installation root from any working directory.
* {#s-c4j7vg <arch,m-v4r7xz} The Homebrew tap installs Tuicolors from a pinned GitHub release and packages its Python runtime dependencies, manual pages, and bundled themes.
* {#s-z6m2ap <arch,m-v4r7xz} Direct Homebrew formula installation prints `tuicolors setup` as the command to configure application integrations.
* {#s-b2f6qd <arch,m-v4r7xz} The Homebrew formula leaves user configuration, hooks, and the personal theme registry unchanged during package installation.
* {#s-u9x7rk <arch,m-v4r7xz} The `brew install-tuicolors` tap command runs interactive setup after installing the formula when invoked from a terminal.
* {#s-h5q8zb <arch,m-v4r7xz} The checkout installer offers interactive setup when its input and output are terminals.
* {#s-n6d4yf <arch,m-v4r7xz} Package installation leaves app startup files and hooks unchanged unless the user accepts app support during setup.
* {#s-v8k3am <arch,m-v4r7xz} Homebrew-installed integrations keep working across formula upgrades through the stable Homebrew executable path.
* {#s-xp6s9v <m-g7v2kx,arch} The Homebrew entry point exposes its installation's shared Homebrew prefix to Tuicolors as `TUICOLORS_HOMEBREW_PREFIX`, so separate formulae can register functional themes in that prefix's `share/tuicolors/functions` directory.
* {#s-gv7k4a <m-h2r9kv} The npm distribution registers the section 1 and section 5 `tuicolors` manual pages for global installation.
* {#s-k2b6dx <m-h2r9kv} The checkout installer places both `tuicolors` manual pages in their section directories under `~/.local/share/man`.
* {#s-u4qh8p <arch,m-r4h8zk} The checkout installer registers the Coolors Trending Theme Pack alongside the Default Theme Pack.
* {#s-v3rf9k <arch,m-r4h8zk} The npm launcher setup registers the Coolors Trending Theme Pack alongside the Default Theme Pack.
* {#s-pr7x2g <m-v7q9jm,m-p7k2za} The checkout installer registers the bundled Visual Styles Theme Pack.
* {#s-x9m3p2 <m-v7q9jm,m-p7k2za} The npm distribution includes the Visual Styles Theme Pack for registration by the launcher.
* {#s-a9z6t4 <m-v7q9jm,m-p7k2za} The Homebrew formula installs the Visual Styles Theme Pack as bundled package data.
* {#s-m9j4pz <m-c4p8vy,arch} The checkout installer makes the bundled `app_codex` theme available to the installed Codex integration.
* {#s-t5w7nk <m-c4p8vy,arch} The npm distribution includes the bundled `app_codex` theme as Codex integration data.
* {#s-b4q8ht <m-c4p8vy,arch} The Homebrew formula makes the bundled `app_codex` theme available to the installed Codex integration.
* {#s-w4j2xp <m-r9w7kx} The npm distribution ships the Codex installer and its default theme together in the importable Codex integration package.
* {#s-p4q8mv <m-e5c7az} Distributions ship each built-in integration in its own importable application package.
* {#s-t3n7yx <m-j8r4ky} Distributions bundle the stock, visual, and Coolors theme files under their extensionless theme names.
* {#s-5c0074 <m-r5j8vk,arch} Bundled theme data uses `state(...)` selectors and `$state(...)` references wherever it defines or references state rules.

## Visual Styles Theme Pack

* {#s-f5v8c2 <m-v7q9jm} The Visual Styles Theme Pack supplies separately selectable cursor-style themes, including a hollow block.
* {#s-n4q8m2 <m-v7q9jm} The Visual Styles Theme Pack supplies separately selectable title themes, including one that uses the current app and one that uses the current directory.
* {#s-c6p9r2 <m-v7q9jm} The Visual Styles Theme Pack supplies composed themes that include a palette, a title theme, and a cursor-style theme.
* {#s-u8m4y9 <m-p7k2za} Bundled theme packs exclude themes that specify wallpaper or shader effects directly or through their constituents.
* {#s-b2n9z7 <m-p7k2za} Bundled theme packs exclude wallpaper images and shader files.
