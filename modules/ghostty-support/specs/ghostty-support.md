# Ghostty Support

Statement ids: complete

## Terminal access and colors

* {#s-q3kd7n <m-m7nj2b} The Ghostty adapter implements terminal access and foreground and background color control for Ghostty on macOS.

## Input activity

* {#s-c5x2vn <arch,m-f7r2hp} Input detection preserves delivery of every keystroke to its normal recipient.
* {#s-w6pd4m <arch,m-f7r2hp} Input detection uses a signal that exposes no keystroke content to the monitor.
* {#s-4n8v6c <arch,m-f7r2hp} Input detection requires a new key-down event, so terminal output and terminal responses alone do not count as user input.
* {#s-k2n7yf <arch,m-f7r2hp} Input detection attributes a key-down event to the monitored terminal only when Ghostty is frontmost and its focused pane matches the monitored terminal device.
* {#s-b9j4pc <arch,m-f7r2hp} If a focus check reaches its deadline, input detection cancels it and disregards its result.
* {#s-v6c2nh <arch,m-f7r2hp} Closing input detection cancels any outstanding focus check.
* {#s-h8rz3k <arch,m-f7r2hp} Closing input detection returns without waiting to reap a slow focus-check process.
* {#s-f5nd9t <arch,m-f7r2hp} Input detection is unavailable when the CoreGraphics key-down counter cannot be used.

## Repaint

* {#s-x5sb4p <arch,m-m7nj2b} The Ghostty adapter carries out the repaint behavior for a Ghostty terminal.
* {#s-y9c3xm <m-k8h3qw,arch} When setting or restoring the default foreground, the Ghostty adapter writes the color command and a reverse-video mode save and restore to the terminal in a single write, triggering a redraw without changing the terminal's font size or current reverse-video mode.
