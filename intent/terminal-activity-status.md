# Terminal interaction and idle statuses

* {#m-w4c8qp} USER: "Next change: instead of auto changing from blocked to completed status on a keypress we should have an automatic status change when a key is pressed, e.g.:"

  The user's example uses `status(blocked-interacted)` to select terminal and cursor colors, `status(blocked-idle): $status(blocked)` to reuse a status, and a separate rule for the next idle level. They corrected the latter to `status(blocked-idle-1):`. They requested a configuration like `timeouts: {idle: [120000, 600000, 900000]}`, probably in `~/.tuicolors`. This supersedes the old first-frame-on-input motive [m-f7r2hp](terminal-support.md#m-f7r2hp).

* {#m-t7v5wp} USER: "The default .tuicolors needs to set the * versions of the states:
  ```
  - state(completed*): $theme.darker
  - state(working*): $theme.lighter
  - state(error*):
      colors:
        bg: dark red
  ```
  so that -interaction doesn't immediately change the color

  You can do this work in parallel"
