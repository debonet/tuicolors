# Match the effective display status

* {#m-n5w8fz} USER: "You should only apply the rules that match.

  If status is blocked-interacted, it does not match status(blocked). It does however match status(blocked*)."

  The user gave `status(blocked*): {colors: {bg: red, font: white}}` followed by `status(blocked-interacted): {colors: {bg: blue}}` as the way to share styling across the reported and activity statuses.

* {#m-y8r5jw} USER: "Ohh. We can't tell the difference between blocked-idle and blocked-interacted-idle... :(. Bummer."

* {#m-h4z8pk} USER: "No they should not use the same timeout schedule"

  They were distinguishing idling before the first keypress from idling after interaction.

* {#m-b2h6tz} USER: "Timeout schedule should be set the same way as everything else.

  If you want the same schedule use

  status(blocked*): {timeout:[1,2,3,4]}"

* {#m-w8j3hz} USER: "I wouldn't do this if we think we're going to have other kinds of timeouts."

  The comment responds to `timeout: [...]` as shorthand for `timeouts.idle`. Use the named timeout setting so other timeout types can share the `timeouts` mapping.
