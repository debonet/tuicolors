# Codex defaults as an app theme

* {#m-c4p8vy} USER: "When a new user chooses to install codex, what do they get in their tuiconfig?

  I claim it should be just adding this to ~/.tuicolors::"

  The requested YAML is `- include: app_codex`. The example theme applies to Codex and uses darker colors for completed, lighter colors for working, a lighter/darker animation while waiting, a one-minute idle timer and alternating red/white cursor after interaction, then the lighter/darker animation after going idle. The example's `broken` labels refer to `blocked`, the status reported by the existing hooks. The user previously requested `timeouts.idle` rather than a `timeout` shorthand.
