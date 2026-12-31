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
* {#s-k8p4vb <m-k6r4yp} The monitor plays a bounded color pattern on its own frame schedule until its time budget expires, then advances to the next pattern at that boundary.
* {#s-c2u9mz <m-k6r4yp} A held color continues to display until its enclosing time budget expires or the monitor applies a different color plan.
* {#s-h8k2vq <m-k6r4yp,arch} Playback of a repeated pattern uses storage independent of how many times the pattern fits within its time budget.
* {#s-b9j3xm <m-k6r4yp} The monitor continues playing a repeating pattern with an infinite duration until an enclosing time budget expires or the monitor applies a different color plan.

## ANSI palette

* {#s-v6p2da <m-p7k2za,arch} The monitor applies the effective status palette through the adapter's optional `set_palette_color(fd, index, color)` operation.
* {#s-w8r3cf <m-p7k2za,arch} The monitor maps black, red, green, yellow, blue, purple, cyan, and white to indices 0 through 7 in that order.
* {#s-n2j8tx <m-p7k2za,arch} Each index uses the resolved `palette.<name>.font` pattern when supplied and otherwise uses `palette.<name>.bg`.
* {#s-f6k2vg <m-p7k2za,arch} Palette sequences play with the applied status' other color sequences and hold their first values on user input.
* {#s-y3z7mc <m-p7k2za,arch} When an applied palette slot ceases to apply, including when a monitor exits for restart, the monitor passes `None` for that slot to restore the adapter's default.
* {#s-q5r8ny <arch,m-p7k2za} The monitor leaves palette slots that it has never changed untouched.

## Status visuals

* {#s-tm2m8e <m-h6m4vs,arch} Cursor shape, cursor color, title, wallpaper, and shader follow the effective settings of the monitor's applied status, including the existing working delay.
* {#s-tm2m8f <m-h6m4vs,arch} A configuration reload updates the visual settings of the active status.
* {#s-tm2m8g <m-h6m4vs,arch} Cursor color follows the same frame timing and first-frame hold on user input as the other animated colors.
* {#s-tm2m8h <m-h6m4vs,arch} Changing or pausing the cursor color sequence leaves native cursor blinking under the control of the cursor shape setting.
* {#s-rq73cv <m-n8c4yp,arch} The monitor sends `cursor.colors.bg` frames to the adapter's optional `set_cursor_color(fd, color)` operation.
* {#s-mb82nf <m-n8c4yp,arch} The monitor sends `cursor.colors.font` frames to the adapter's optional `set_cursor_font(fd, color)` operation.
* {#s-ff63zd <m-n8c4yp,arch} Each cursor color channel animates on its own timeline when the adapter provides its operation.
* {#s-jt95ek <m-n8c4yp,arch} When an applied cursor color channel clears, the monitor passes `None` only to the corresponding adapter operation to restore its default.
* {#s-yj97pf <m-p9q6jf,arch} The monitor sends `selection.colors.bg` frames to the adapter's optional `set_selection_background(fd, color)` operation.
* {#s-tk24dz <m-p9q6jf,arch} The monitor sends `selection.colors.font` frames to the adapter's optional `set_selection_foreground(fd, color)` operation.
* {#s-hm56qw <m-p9q6jf,arch} Each selection color channel animates on its own timeline when the adapter provides its operation.
* {#s-wm39gt <m-p9q6jf,arch} When an applied selection color channel clears, including during monitor restart, the monitor passes `None` only to the corresponding adapter operation to restore its default.
* {#s-tm2m8j <m-h6m4vs,arch} When a supported cursor, wallpaper, or shader setting ceases to apply after the monitor set it, the monitor asks the adapter to restore its default for that setting.
* {#s-j7p2kw <m-p7k2za} The monitor silently skips wallpaper and shader settings that the adapter cannot apply.
* {#s-w7a9kx <m-v7q9jm,arch} The monitor treats a configured cursor shape as unavailable if the adapter lacks a shape setter or its optional `supports_cursor_shape(shape)` operation returns false.
* {#s-c7y2ph <m-v7q9jm,arch} When the active configuration supplies an unavailable cursor shape, the monitor logs it once per consecutive selection and continues applying the available visual settings.
* {#s-tm2m8l <m-h6m4vs} A status title substitution takes the current unmodified terminal title as input whenever the monitor has that title available.
* {#s-n2gv5h <m-v7q9jm,s-tm2m8e} A status title substitution receives the effective application name of the applied status as its `app` argument.
* {#s-c6p8qx <m-v7q9jm,s-tm2m8e} A status title substitution receives the absolute working directory of the applied status as its `directory` argument.
* {#s-tm2m8n <m-h6m4vs,arch} The monitor recalculates the displayed title when the underlying title changes while a title rule applies.
* {#s-tm2m8p <m-h6m4vs,arch} A title request identifies the last override the monitor successfully set so the adapter can preserve independently supplied overrides.
* {#s-tm2m8q <m-h6m4vs,arch} When a title rule ceases to apply, the monitor requests removal of its own title override if it has one.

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
* {#s-p3qx7m <arch,m-h6m4vs} When restart stops a monitor, that monitor releases its own title override and restores any cursor, wallpaper, or shader setting it managed before relinquishing the terminal lock.

* {#s-tc0170 <m-u3h7a5} Status rules such as `status(working-telnet)` apply to zsh commands even when there is no integration for the foreground app.
