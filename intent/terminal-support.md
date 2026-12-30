# Modular terminal support

* {#m-m7nj2b} USER: "Yes, and Ghostty Supprot should be modularized, so that support for other terminal types can be added."
* {#m-f7r2hp} USER: "In the meantime, add functionality that blinking stops (on the first color value) when the user types into the terminal."
* {#m-t8q3kz} USER: 'Also, the change to working should be "debounced" so that near-instantaneous commands do not flash the screen (e.g. typing `ls` in a typical directory should never change the color to working mode)'
* {#m-ks9hj2} USER: "With our new rule we need to swap these last two lines:

  ```
  - app(codex):
    - status(blocked):
      - $status(working)
      - $status(completed)
  ```

  in the standard codex app settings so that you're typing into a box that changes to the completed view."
* {#m-k8h3qw} USER: "The hack to force font to update with a scaling looks terrible when blinking involves changing font.

  Is there an alternative way we can force a repaint?"
