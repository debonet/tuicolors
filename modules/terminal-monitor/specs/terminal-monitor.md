# Terminal Monitor

Statement ids: complete

## Monitor lifecycle

* {#s-tc0001 <arch} Each supported terminal can run one detached monitor bound to that terminal.
* {#s-tc0002 <arch} The monitor selects background and foreground colors from the effective configuration and application state.
* {#s-tc0003 <arch} The monitor follows working directory changes published by an integrated shell.
* {#s-tc0009 <arch} When the active configuration stops supplying a foreground color, the monitor restores the terminal default foreground.
* {#s-v5hc8q <m-m7nj2b} The monitor uses the same terminal adapter interface for each supported terminal type.

## Animation and working transitions

* {#s-b9s6gf <m-f7r2hp} User input in the monitored terminal stops color animation and displays each channel's first value.
* {#s-n3z8wd <arch,m-f7r2hp} The current colors stay at their first values until the monitor applies a different directory, application, or state.
* {#s-m8f5qj <arch,m-f7r2hp} Terminal output leaves color animations running.
* {#s-g5v7rn <arch,m-t8q3kz} A transition to `working` or `working-*` applies after the same directory, application, and working state have been continuously selected for 200 ms.
* {#s-k7tc9x <arch,m-t8q3kz} While a working transition is pending, the monitor continues displaying the previously applied colors.
* {#s-h2q6wp <arch,m-t8q3kz} A new selection cancels any pending working transition for the superseded selection.
* {#s-v4z8dt <arch,m-t8q3kz} When a completed or error state supersedes a pending working transition, the monitor applies that state's normal color rules without the working delay.

## Repaint timing

* {#s-v3n8kp <m-k8h3qw,arch} A foreground color change sends the terminal color sequences immediately and waits 500 ms for terminal output before requesting a separate repaint when the adapter provides that operation.
* {#s-tc0005 <arch} Output from an app during the repaint wait cancels the forced repaint.
* {#s-tc0006 <arch} Color changes sent by the monitor do not count as app output.
* {#s-tc0007 <arch} Reapplying identical colors does not start a new repaint timer.

## Applying colors

* {#s-tc0012 <m-n2h9f4} The monitor leaves terminal colors alone when no configuration applies.
* {#s-tc0053 <arch} Background and foreground sequence frames use independent timing.

## Configuration reloads

* {#s-tc0101 <arch} The monitor reloads changes to referenced themes, including nested themes.
* {#s-tc0102 <arch} The monitor reports invalid updates and continues to display the last valid colors.

## Foreground application tracking

* {#s-tc0123 <arch} When a shell wrapper obscures the foreground app, the monitor follows the app that reported activity until the shell starts another command or returns to its prompt.

## Restart

* {#s-tc0133 <m-w7q2c6} `tuicolors restart` replaces running monitors in the user's runtime directory with processes from the current installation.
* {#s-tc0134 <arch} Restart verifies each monitor still owns its terminal and lock before stopping it.
* {#s-tc0135 <arch} Restart preserves the terminal, working directory, and context of each replaced monitor.
* {#s-r9zc5f <arch,m-m7nj2b} Restart selects the adapter associated with each running monitor.
* {#s-w6vg8m <arch,m-m7nj2b} Restart treats a running v3 monitor with no recorded adapter identity as a Ghostty monitor.

* {#s-tc0170 <m-u3h7a5} Status rules such as `status(working-telnet)` apply to zsh commands even when there is no integration for the foreground app.
