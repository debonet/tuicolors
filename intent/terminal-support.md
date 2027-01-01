# Modular terminal support

* {#m-e3km7q} USER: "You seem to be crashing ghostty. Figure out why and fix it ASAP."
* {#m-q2v8td} USER: "Find another way to make -interacted work"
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
* {#m-h6m4vs} USER: "Seems trivial to add to each state:

  * .wallpaper <-- a file name
  * .title  <-- I'd make this a sed style expression that is applied to the current (un-tuicolors-modified) title
  * .shader <-- a named shader that can be installed as an extension
  * .cursor.shape <-- [blinking] <style=block|bar|unerline>
  * .cursor.color <-- color pattern, notice we could allow for colored blinking (e.g. red-blue) versus appear-disappear of native blinking

  The hard part is really the config file munging, and that basically alreday supports everything we need.

  Kickoff each of these"
* {#m-n8c4yp} USER: "cursor should actually be:

  cursor.colors.bg
  cursor.colors.font

  so you can do things like

  - cursor: $theme.lighter"
* {#m-p9q6jf} USER: "and we can have a matching:

  selection.colors.bg
  selection.colors.font"
* {#m-y3k9fd} USER: 'Ok, so I want to change some things about the tuicolors cli:

  We should get rid of the --app and --dir directives and instead you should be able set any variable, e.g.:

  tuicolors set "app(codex).colors" "$theme.lighter"

  or

  tuicolors set "dir(*).colors" "$theme.lighter"

  Also, there should be ONE and only one heirarchy, so not:

  `app(codex)` and `dir(*).app(codex)`

  so the cannonical prefix for everything (other than a theme) is `dir().app().status().`

  So if you do

  tuicolors set "status(foo).colors" "$theme.lighter"

  it means:

  `dir(*).app(<calculated-app>).status(foo).colors = $theme.lighter`

  where <calculated-app> is the current app name making the call, or "*" if the current app is a shell.

  Is that clear?

  Also the .tuicolors file structure and known variables should be described in the manpage'
* {#m-s6j3cx} USER: 'Ok. Let''s make setting state use that same cannonical formulation, e.g.:

  `tuicolors set state.app(codex).session($CODEX_SESSION_ID) blocked`

  `state.` routes the write to the configured state file. An empty session() uses  the parent PID. An explicit session(ID) would target exactly that session.


  Then we can have a general `clear` function which unsets a state or any other variable, e.g.:

  `tuicolors clear state.app(codex).session($CODEX_SESSION_ID)`

  or


  `tuicolors clear app(codex).cursor.colors`'
* {#m-v7q9jm} USER: 'Next we need to revisit all our themes.

  we have

  ```
  - theme:
    description:
    lighter:
      colors:
    darker:
      colors:
  ```

  but we should also have standard slots for all the other things we''ve enabled


  ```
  - theme:
    description:
    lighter:
      colors:
      cursor:
      wallpaper:
      etc.
    darker:
      colors:
  ```


  Mission 1: revisit all our color themes and figure out coordinating cursor colors

  Mission 2: make a few themes for cursor styles (also, I forgot to mention, we should also have a "box" style, which is a hollow "block")

  Mission 3: make a few title themes, e.g. "s/(.*)/working:\\1" etc. This points out that we need to have accessible variables for that subsitution for the current directory and current app, e.g. "s/(.*)/($app):working:\\1"

  Mission 4: make a couple of wallpaper themes (big text saying what state it''s in, e.g. "BLOCKED")

  Mission 5: make some style themes which combine a bunch of the consituent themes (e.g. a color, title, cursor, etc)

  Mission 6: it''s important that including a theme puts its name into the tuicolors hierarchy:

  ```
  - include foo-theme
  ```

  results in:

  ```
  - theme:
    name: foo-theme
    <contents of theme file>
  ```'
