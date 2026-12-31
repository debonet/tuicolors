# Color pattern duration

* {#m-k6r4yp} USER: "<pattern> duration

  means: the pattern gets duration time to play out. If it doesn't complete in that time, then it just gets terminated."

  The user wants nested and referenced color patterns to use the following duration as a playback window, preserving their own frame timing. Their example gives a red/green pattern 2000 ms before 1000 ms of blue. The user also requested: "And we should add a special STOP word, which effectively is infinite time (i.e. hold the last pattern forever)." Their nested stop example displays red for 500 ms, green for the rest of the 2000 ms enclosing window, then blue indefinitely.
