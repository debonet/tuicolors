# tuicolors

Set a dark Ghostty background from the current terminal title, with an
optional persistent color override for the current directory. Terminal
discovery and OSC 11 output are behind platform adapters.

## Requirements

- macOS and Ghostty 1.4 or later for the implemented adapter
- `osascript`, `ps`, Python 3, and the macOS `install` utility

The color CLI is agent-independent. Hook configuration is agent-specific; the
included hook installer currently targets Codex.

The helper walks up its caller's process chain to the nearest terminal TTY. It
asks Ghostty for the title belonging to that exact TTY, then writes OSC 11 to
the same device. If it cannot identify exactly one matching Ghostty terminal,
it exits without changing a background.

Platform adapters live in `bin/tuicolors_platforms` and are installed beside
the CLI. The CLI selects an adapter from the operating system and
`TERM_PROGRAM`. The included macOS Ghostty adapter uses AppleScript. Linux and
Windows currently have only fallback stubs, which fail with an explanatory
message.

### Add a terminal adapter

Create `bin/tuicolors_platforms/<platform>_<term_program>.py`. The terminal
part is the lowercase `TERM_PROGRAM` value with runs of non-alphanumeric
characters changed to `_` (for example, `TERM_PROGRAM=iTerm.app` selects
`macos_iterm_app.py`). The installer automatically installs adapter modules.

An adapter exports `name`, `get_terminal_records()`, `nearest_tty()`, and
`write_color(terminal, color)`. Each record is a dictionary with `tty`,
`directory`, and `title`; it may include extra fields for the app. The core
matches `nearest_tty()` against each record's `tty` and passes the full record
to `write_color`, so an adapter can use OSC 11, AppleScript, or another local
mechanism. Keep app-specific discovery and targeting inside the adapter.

Without an override, the first A–Z letter in the terminal title selects one of
the fixed dark shades in `bin/tuicolors`. The transient `Action Required |`
prefix is skipped when Codex adds it to the title.

## Directory color override

Set an override from a Ghostty terminal or an agent shell:

```sh
~/.local/bin/tuicolors set blue
~/.local/bin/tuicolors set '#203050'
~/.local/bin/tuicolors set random
~/.local/bin/tuicolors clear
```

Named colors use the fixed dark palette. Hex colors are saved exactly as
entered. `random` generates and saves a dark color. By default, the setting is
stored as a hex color in `.tuicolor` inside the current directory, so it moves
with the directory. The hook applies it to every open Ghostty terminal whose
working directory matches, so tabs with different titles share the same color.
`clear` (also available as `reset`) deletes the setting and restores
title-derived colors.

On installation, the default settings are written to
`~/.config/tuicolors/config` (or `$XDG_CONFIG_HOME/tuicolors/config`). The
installer preserves this file once it exists:

```json
{
  "perDirectory": true,
  "filename": ".tuicolor",
  "addToGitignore": true
}
```

Set `perDirectory` to `false` to store overrides in the user-level config,
keyed by absolute directory path. Set `addToGitignore` to `false` to keep
`.tuicolor` visible to Git. Existing overrides from earlier releases are
migrated into the directory file the next time that directory is opened by a
hook or changed with `set`.

Agent hooks do not generally register slash commands. For example, Codex CLI
removed custom prompts in 0.117.0, so `/color` and `/prompts:color` are
unavailable there.

## Agent setup

```sh
./install.sh
```

`./install.sh` installs the CLI and adds named Codex hooks to this package's
`.codex/hooks.json`; it also removes any tuicolors hooks from the global Codex
config. Review and trust the project hooks in `/hooks`. For another local
agent, install the CLI and configure native hooks to run
`~/.local/bin/tuicolors apply --cwd <working-directory>`.

Use session-start and before-prompt/before-agent hooks to initialize and
refresh color. A post-turn hook also catches title changes that settle during
the turn. Prefer a title/rename event if the agent provides one; otherwise the
color updates at its next lifecycle event. Hooks must run locally in Ghostty
with access to the working directory and target TTY; remote agents cannot
change this Mac's terminal.

| Agent | Start / refresh events | User hook config | Global instructions |
| --- | --- | --- | --- |
| [Codex](https://developers.openai.com/codex/hooks) | `SessionStart` / `UserPromptSubmit` / `Stop` | Project `.codex/hooks.json` | `$CODEX_HOME/AGENTS.md` |
| [Claude Code](https://code.claude.com/docs/en/hooks) | `SessionStart` / `UserPromptSubmit` | `~/.claude/settings.json` | `~/.claude/CLAUDE.md` |
| [Cursor](https://cursor.com/docs/hooks) | `sessionStart` / `beforeSubmitPrompt` | `~/.cursor/hooks.json` | Settings → Rules → User |
| [Gemini CLI](https://geminicli.com/docs/hooks/reference/) | `SessionStart` / `BeforeAgent` | `~/.gemini/settings.json` | `~/.gemini/GEMINI.md` |

Add this compact rule to the agent's global instructions/rules so it can
change colors from any project:

> When Jeremy asks to change this directory's Ghostty color, run
> `~/.local/bin/tuicolors set <color>` from that directory (`<color>` may be a
> dark name, `#rrggbb`, or `random`). Run `~/.local/bin/tuicolors reset` to
> clear the override.

## Manual use

Run this from a Ghostty terminal:

```sh
~/.local/bin/set-bg-color-like-title
```

OSC 11 changes the terminal surface background, not the macOS window frame.
