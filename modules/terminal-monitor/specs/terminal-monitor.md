# Terminal Monitor

Statement ids: complete

## Monitor lifecycle

* {#s-tc0001 <arch} Each supported terminal can run one detached monitor bound to that terminal.
* {#s-tc0002 <arch} The monitor selects background and foreground colors from the effective configuration and application state.
* {#s-tc0003 <arch} The monitor follows working directory changes published by an integrated shell.
* {#s-tc0009 <arch} When the active configuration stops supplying a foreground color, the monitor restores the terminal default foreground.
* {#s-v5hc8q <m-m7nj2b} The monitor uses the same terminal adapter interface for each supported terminal type.
* {#s-y4r6nh <m-r5j8vk} The monitor requests stale-session cleanup when it first reads a session state file and when it detects changes to that file.

## Activity and working transitions

{#d-f4x7zm} **Base context** means the current directory, effective application, and reported application state. The reported state is the base state.

* {#s-p5j9kh <m-w4c8qp,m-r5j8vk} Verified key input in the monitored terminal selects `<base-state>-interacted` as the effective display state.
* {#s-h4g9vf <m-w4c8qp,arch} The monitor observes key input through the terminal adapter independently of whether any applied color is animated.
* {#s-t8q2nc <m-w4c8qp,arch,m-r5j8vk} Activity changes select display rules without writing a state to the application's state file.
* {#s-g7k2vn <m-w4c8qp} The monitor measures elapsed idle time from the last verified key input in the current base context, or from entry into that context if no input has been verified.
* {#s-z4x7wk <m-v6w4np,m-h4z8pk,m-r5j8vk} Before verified key input in the current base context, the monitor uses the idle timeout schedule for the reported base state.
* {#s-v8r9jw <m-h4z8pk,m-n5w8fz,m-r5j8vk} After verified key input in the current base context, the monitor resolves idle thresholds using only selectors that match `<base-state>-interacted`.
* {#s-n5p9ks <m-h4z8pk,arch,m-r5j8vk} A transition between idle levels retains the state name used to resolve the idle timeout schedule.
* {#s-r9d6bc <m-w4c8qp} Idle time selects the highest elapsed configured idle threshold for the effective application, including when no key input has occurred in the current base context.
* {#s-b7t2pm <m-w4c8qp,m-y8r5jw,m-r5j8vk} Before verified key input in the current base context, the selected idle threshold yields `<base-state>-idle` at index zero and `<base-state>-idle-<index>` at later zero-based indices.
* {#s-w9q4ga <m-w4c8qp,m-y8r5jw,m-r5j8vk} After verified key input in the current base context, the selected idle threshold yields `<base-state>-interacted-idle` at index zero and `<base-state>-interacted-idle-<index>` at later zero-based indices.
* {#s-m8j7kz <m-w4c8qp,arch,m-r5j8vk} A base context change returns the effective display state to the base state before applying activity from the new context.
* {#s-e3w9tx <m-w4c8qp,arch} Reloading configuration within the same base context retains the elapsed idle time.
* {#s-a1g9jr <m-n5w8fz,m-r5j8vk} The monitor resolves terminal colors for an activity display state using only selectors that match the display state name.
* {#s-d2b7cz <m-n5w8fz,m-r5j8vk} The monitor resolves state visuals for an activity display state using only selectors that match the display state name.
* {#s-h2v8pw <m-g7v2kx} The monitor resolves function-generated display rules for the current directory, effective application, and effective display state, including interacted and idle states.
* {#s-k9f2wa <m-g7v2kx,s-z4x7wk,s-v8r9jw,s-n5p9ks,arch} To resolve a function-generated idle timeout schedule, the monitor supplies the state that anchors the schedule, including after an idle threshold has selected a different display state.
* {#s-n7x8qj <m-n5w8fz,arch,m-r5j8vk} When a transition to an activity display state removes the background color the monitor was applying, the monitor restores the terminal default background.
* {#s-z5n7gf <m-w4c8qp,arch} An activity change within the same base context preserves the running animation schedule when the resolved color plan is unchanged.
* {#s-m8f5qj <arch,m-f7r2hp} Terminal output leaves color animations running.
* {#s-c8q3yr <m-w4c8qp,m-t8q3kz,m-r5j8vk} A transition to a base `working` or `working-*` state applies after its base context has been continuously selected for 200 ms.
* {#s-k7tc9x <arch,m-t8q3kz} While a working transition is pending, the monitor continues displaying the previously applied colors.
* {#s-t3q8rk <m-w4c8qp,m-t8q3kz} A base context change cancels any pending working transition for the superseded context.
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

* {#s-p7k9qa <m-p7k2za,arch,m-r5j8vk} The monitor applies the effective state palette through the adapter's optional `set_palette_color(fd, index, color)` operation.
* {#s-w8r3cf <m-p7k2za,arch} The monitor maps black, red, green, yellow, blue, purple, cyan, and white to indices 0 through 7 in that order.
* {#s-n2j8tx <m-p7k2za,arch} Each index uses the resolved `palette.<name>.font` pattern when supplied and otherwise uses `palette.<name>.bg`.
* {#s-m6x2sk <m-w4c8qp,m-p7k2za,m-r5j8vk} Palette sequences play with the other color sequences of the effective display state.
* {#s-y3z7mc <m-p7k2za,arch} When an applied palette slot ceases to apply, including when a monitor exits for restart, the monitor passes `None` for that slot to restore the adapter's default.
* {#s-q5r8ny <arch,m-p7k2za} The monitor leaves palette slots that it has never changed untouched.

## State visuals

* {#s-t7w3vx <m-h6m4vs,arch,m-r5j8vk} Cursor shape, cursor color, title, wallpaper, and shader follow the effective settings of the monitor's applied state, including the existing working delay.
* {#s-t4a5jz <m-h6m4vs,arch,m-r5j8vk} A configuration reload updates the visual settings of the active state.
* {#s-h8y2zc <m-w4c8qp,m-h6m4vs,m-r5j8vk} Cursor color follows the frame timing of its effective color sequence through activity state changes.
* {#s-y2h8kd <m-w4c8qp,m-h6m4vs} Changing the cursor color sequence leaves native cursor blinking under the control of the cursor shape setting.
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
* {#s-v3y9wk <m-h6m4vs,m-r5j8vk} A state title substitution takes the current unmodified terminal title as input whenever the monitor has that title available.
* {#s-n6z4cp <m-v7q9jm,s-t7w3vx,m-r5j8vk} A state title substitution receives the effective application name of the applied state as its `app` argument.
* {#s-c7k2ws <m-v7q9jm,s-t7w3vx,m-r5j8vk} A state title substitution receives the absolute working directory of the applied state as its `directory` argument.
* {#s-tm2m8n <m-h6m4vs,arch} The monitor recalculates the displayed title when the underlying title changes while a title rule applies.
* {#s-tm2m8p <m-h6m4vs,arch} A title request identifies the last override the monitor successfully set so the adapter can preserve independently supplied overrides.
* {#s-tm2m8q <m-h6m4vs,arch} When a title rule ceases to apply, the monitor requests removal of its own title override if it has one.

## Configuration reloads

* {#s-tc0101 <arch} The monitor reloads changes to referenced themes, including nested themes.
* {#s-tc0102 <arch} The monitor reports invalid updates and continues to display the last valid colors.
* {#s-n4j7vm <m-g7v2kx,s-tc0101,arch} The monitor re-resolves a referenced function when its installed executable changes or its registration appears or disappears.
* {#s-w6c3td <m-g7v2kx,s-tc0102,arch} If a function fails to supply valid rules for the selected context, the monitor reports the error and continues displaying the last valid plan.

## Foreground application tracking

* {#s-tc0123 <arch} When a shell wrapper obscures the foreground app, the monitor follows the app that reported activity until the shell starts another command or returns to its prompt.
* {#s-k7n3vw <m-j4t8rw,arch} The monitor uses the shell's foreground context timestamp as the start of the current application launch.
* {#s-p6x9hj <m-j4t8rw} The monitor renders a selected `launched` state with its application settings as soon as it observes the launch.

## Restart

* {#s-tc0133 <m-w7q2c6} `tuicolors restart` replaces running monitors in the user's runtime directory with processes from the current installation.
* {#s-tc0134 <arch} Restart verifies each monitor still owns its terminal and lock before stopping it.
* {#s-tc0135 <arch} Restart preserves the terminal, working directory, and context of each replaced monitor.
* {#s-r9zc5f <arch,m-m7nj2b} Restart selects the adapter associated with each running monitor.
* {#s-w6vg8m <arch,m-m7nj2b} Restart treats a running v3 monitor with no recorded adapter identity as a Ghostty monitor.
* {#s-p3qx7m <arch,m-h6m4vs} When restart stops a monitor, that monitor releases its own title override and restores any cursor, wallpaper, or shader setting it managed before relinquishing the terminal lock.

* {#s-e5v7kw <m-u3h7a5,m-r5j8vk} State rules such as `state(working-telnet)` apply to zsh commands even when there is no integration for the foreground app.
