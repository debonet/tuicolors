This project uses IDD. Before other work, install or update IDD globally with `npm install --global @debonet/idd@latest`, then run `idd instructions` and follow its instructions.

For v3 terminal background requests, use `tuicolors color --state <state-pattern> <color-pattern>` from the target directory. Use `--app` and `--dir` to limit a rule. Omit `--state` to apply the rule to all states.

When ending a response that needs the user's input or approval, run `tuicolors state --app codex --session "$CODEX_SESSION_ID" blocked 'Waiting for <specific input>'` with Tuicolors 5 and replace the placeholder with the actual reason. For versions 3 and 4, omit the reason. With an installed v2 CLI, use `tuicolors state blocked`. The explicit block survives tool-use and stop hooks. The next submitted prompt changes it back to `working`. Only mark responses blocked when they require the user's input or approval.
Read @/Users/jsd/.local/lib/node_modules/@debonet/concord/AGENTS.md before any other work; this project uses Concord.
