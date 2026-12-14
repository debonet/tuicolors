This project uses IDD. Before other work, install or update IDD globally with `npm install --global @debonet/idd@latest`, then run `idd instructions` and follow its instructions.

For terminal background requests, use `tuicolors <working|blocked|completed> <color-sequence>` for one state, `tuicolors set <color-sequence>` for all states, `tuicolors clear` to restore state defaults, and `tuicolors base <color>` to set the directory base. Run from the target directory.

When ending a response that needs the user's input or approval, run `tuicolors state blocked` first. This explicit block survives tool-use and stop hooks; the next submitted prompt changes it back to `working`. Don't mark informational responses as blocked.
