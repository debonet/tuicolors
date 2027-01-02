# Functional themes

* {#m-g7v2kx} USER: "getting back to our roots, we should support functional themes that get called with (dir, app, state) and return values.
  ```
  - include: function(<function-name>)
  ```

  so in this case we'd call `<function-name>($dir, $app, $state)`

  Functions get installed and registered in some well-known place, so that we can have separately installable functions as brew packages

  Then we can create a functional theme that uses the directory name to make a different but consistent color scheme. Bonus points if we can tie the colors semantically to the directory, e.g. ( "@tuicolors" => teals, "@concord" => purples ). It should generate lighter and darker colors and palettes with an eye towards coordinating with the primary color and providing sufficient contrast between all the colors, especially pairs of font and bg"

* {#m-e6j5sp} USER: "steer: nooo noo. Do not hardcode things like this:

  > The bundled directory function will use teal for @tuicolors and purple for @concord.

  instead have some way to map things based on lexical or semantic relationships"
