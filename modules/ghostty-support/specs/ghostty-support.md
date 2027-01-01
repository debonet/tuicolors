# Ghostty Support

Statement ids: complete

## Terminal access and colors

* {#s-q3kd7n <m-m7nj2b} The Ghostty adapter implements terminal access and foreground and background color control for Ghostty on macOS.

## ANSI palette

* {#s-d9x2kb <m-p7k2za,arch} `set_palette_color(fd, index, color)` sends OSC 4 to set the pane's shared foreground and background color at the specified base ANSI index.
* {#s-a8m4fw <m-p7k2za,arch} `set_palette_color(fd, index, None)` sends OSC 104 for only the specified base ANSI index to restore its default.

## Cursor

* {#s-e7yn9b <m-h6m4vs,arch} `set_cursor_shape(fd, shape)` sends DECSCUSR to the pane, using codes 2, 6, and 4 for steady block, bar, and underline, and codes 1, 5, and 3 for their blinking forms.
* {#s-k5z4jc <m-h6m4vs,arch} `set_cursor_shape(fd, None)` sends DECSCUSR with code 0 to restore Ghostty's configured cursor style.
* {#s-r4b7mw <m-v7q9jm,arch} `supports_cursor_shape(shape)` reports that Ghostty can apply block, bar, and underline with or without blinking and that hollow `box` shapes are unavailable for live changes.
* {#s-u5k3wh <m-v7q9jm,arch} `set_cursor_shape(fd, shape)` leaves the terminal unchanged for `box` and `blinking box`.
* {#s-fw6v2n <m-h6m4vs,arch} `set_cursor_color(fd, color)` sends OSC 12 to set the pane's cursor color independently of its shape and the text colors.
* {#s-q8tr6c <m-h6m4vs,arch} `set_cursor_color(fd, None)` sends OSC 112 to restore the pane's default cursor color.
* {#s-bv26py <m-n8c4yp,arch} The Ghostty adapter exposes cursor fill as its sole live cursor color control.

## Selection

* {#s-kd35qz <m-p9q6jf,arch} The Ghostty adapter leaves selection colors under the control of Ghostty's own display settings.

## Title override

* {#s-r6wb7a <m-h6m4vs,arch} With Ghostty's `title-report` setting enabled, `get_title(fd)` requests the pane's application title using CSI 21 t, which reports the original even while a native title override is displayed.
* {#s-n5jx2q <m-h6m4vs,arch} On Ghostty 1.4 for macOS, `set_title(fd, value, previous)` updates the native AppleScript `name override` only on the pane matching the terminal device for `fd` and only when its current override equals `previous`, with `None` representing no override.
* {#s-b5cp9f <m-h6m4vs,arch} The title setter returns whether it applied the request, and a `None` value clears only the matching override.
* {#s-j7h5fw <m-e3km7q,arch} On macOS 26.5.2, the title setter returns false without sending an Apple Event.

## Input activity

* {#s-c5x2vn <arch,m-f7r2hp} Input detection preserves delivery of every keystroke to its normal recipient.
* {#s-w6pd4m <arch,m-f7r2hp} Input detection uses a signal that exposes no keystroke content to the monitor.
* {#s-4n8v6c <arch,m-f7r2hp} Input detection requires a new key-down event, so terminal output and terminal responses alone do not count as user input.
* {#s-t5n8zk <arch,m-f7r2hp,m-q2v8td} When Apple Events are available, the focus check attributes a key-down event to the monitored terminal only when Ghostty is frontmost and its focused pane matches the monitored terminal device.
* {#s-b9j4pc <arch,m-f7r2hp} If a focus check reaches its deadline, input detection cancels it and disregards its result.
* {#s-v6c2nh <arch,m-f7r2hp} Closing input detection cancels any outstanding focus check.
* {#s-h8rz3k <arch,m-f7r2hp} Closing input detection returns without waiting to reap a slow focus-check process.
* {#s-f5nd9t <arch,m-f7r2hp} Input detection is unavailable when the CoreGraphics key-down counter cannot be used.
* {#s-j9x4wp <m-q2v8td,m-e3km7q,arch} On macOS 26.5.2, the monitor pairs a macOS key-down with a read timestamp change or a newly readable input queue on its own PTY, in the same sample or within 200 milliseconds after the key-down.
* {#s-x6r2fh <m-q2v8td,m-e3km7q,arch} On macOS 26.5.2, the input watcher sends no Apple Events and never reads the terminal input stream.

## Repaint

* {#s-x5sb4p <arch,m-m7nj2b} The Ghostty adapter carries out the repaint behavior for a Ghostty terminal.
* {#s-y9c3xm <m-k8h3qw,arch} When setting or restoring the default foreground, the Ghostty adapter writes the color command and a reverse-video mode save and restore to the terminal in a single write, triggering a redraw without changing the terminal's font size or current reverse-video mode.
