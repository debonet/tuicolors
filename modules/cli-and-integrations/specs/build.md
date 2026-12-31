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
* {#s-gv7k4a <m-h2r9kv} The npm distribution registers the section 1 and section 5 `tuicolors` manual pages for global installation.
* {#s-k2b6dx <m-h2r9kv} The checkout installer places both `tuicolors` manual pages in their section directories under `~/.local/share/man`.
* {#s-u4qh8p <arch,m-r4h8zk} The checkout installer registers the Coolors Trending Theme Pack alongside the Default Theme Pack.
* {#s-v3rf9k <arch,m-r4h8zk} The npm launcher setup registers the Coolors Trending Theme Pack alongside the Default Theme Pack.
* {#s-e7tp5v <arch,m-r4h8zk} Automatic installation of the Coolors Trending Theme Pack preserves already installed themes.
* {#s-h4m8j2 <m-v7q9jm} The checkout installer registers the bundled Visual Styles Theme Pack with its wallpaper images.
* {#s-r9d4n7 <m-v7q9jm} The npm distribution includes the Visual Styles Theme Pack and its wallpaper images for registration by the launcher.
* {#s-w2p6g3 <m-v7q9jm} The Homebrew formula installs the Visual Styles Theme Pack and its wallpaper images as bundled package data.

## Visual Styles Theme Pack

* {#s-f5v8c2 <m-v7q9jm} The Visual Styles Theme Pack supplies separately selectable cursor-style themes, including a hollow block.
* {#s-n4q8m2 <m-v7q9jm} The Visual Styles Theme Pack supplies separately selectable title themes, including one that uses the current app and one that uses the current directory.
* {#s-e3d7w6 <m-v7q9jm} The Visual Styles Theme Pack supplies wallpaper themes with distinct text images for blocked and error states.
* {#s-c6p9r2 <m-v7q9jm} The Visual Styles Theme Pack supplies composed themes that include a palette, a title theme, and a cursor-style theme.
