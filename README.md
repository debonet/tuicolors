# tuicolors

tuicolors makes multiple local coding-agent sessions easier to tell apart. It
gives each terminal window a dark background based on its title, and lets you
assign a persistent color to a directory when you want its windows to match.
Agent hooks update the color during a session; the CLI also lets you set or
clear it yourself.

## Support status and requirements

- **Implemented:** macOS with Ghostty 1.4 or later, Python 3, and
  `osascript`.
- **Not implemented yet:** Linux, Windows, and terminals other than Ghostty.
  Those platforms currently fail with a message explaining that an adapter is
  needed.

The CLI is agent-independent. The installer registers Codex project hooks;
Claude Code hooks are configured separately below.

The macOS adapter asks Ghostty for the focused terminal's TTY, working
directory, and title, then writes OSC 11 to that terminal. It checks that the
terminal directory matches the agent's working directory before coloring it.
It can fall back to the caller's TTY and process ancestry when needed.
The first AppleScript use may ask macOS to let your terminal or agent control
Ghostty. Allow that access; if it was denied, enable it under System Settings
> Privacy & Security > Automation.

## Install

Clone the repository and run the installer from its root:

```sh
git clone https://github.com/debonet/tuicolors.git
cd tuicolors
./install.sh
```

The installer puts `tuicolors`, the title helper, the Codex hook, and platform
modules in `~/.local/bin`. It creates
`~/.config/tuicolors/config` if absent and registers named Codex hooks in this
checkout's `.codex/hooks.json`. It removes old tuicolors entries from the
global Codex hooks file but preserves unrelated hooks. It does not install
Claude Code hooks. After pulling an update, rerun `./install.sh` to refresh the
installed CLI and hook and add any new default settings.

To check the CLI manually, run this inside the Ghostty terminal you want to
color:

```sh
~/.local/bin/tuicolors apply --cwd "$PWD"
```

Without a directory override, the first A–Z letter in the Ghostty terminal
title selects a fixed dark shade. A persistent `.tuicolor` override takes
precedence over the title.

### Add support for another terminal or operating system

Create `bin/tuicolors_platforms/<platform>_<term_program>.py`. The platform is
`macos`, `linux`, or `windows`. The terminal suffix is the lowercase
`TERM_PROGRAM` value with each run of non-alphanumeric characters changed to
`_`; for example, `TERM_PROGRAM=iTerm.app` selects
`macos_iterm_app.py`. When `TERM_PROGRAM` is unavailable, the CLI looks for
the platform fallback module (`linux.py` or `windows.py`). The installer
automatically copies every adapter module beside the CLI.

An adapter exports:

- `name`
- `get_terminal_records()`, returning records with `tty`, `directory`, and
  `title` (additional fields are allowed)
- `nearest_tty(expected_directory=None)`, identifying the terminal that
  belongs to the caller
- `write_color(terminal, color)`, applying the color to that exact terminal

The CLI matches the returned TTY against terminal records and passes the full
record to `write_color`. Keep terminal-specific discovery and output in the
adapter. Use OSC 11 when the terminal supports it; otherwise use that
platform's supported control interface. Do not assume every terminal
implements the same sequence. Validate the TTY and directory before writing
so a hook cannot recolor another window.

To add a new operating system, implement its platform fallback module and
terminal adapters, update `bin/tuicolors_platforms/__init__.py` if the
platform needs special selection, and add platform-specific tests and CI
coverage. The current Linux and Windows modules are stubs only.

Without an override, the first A–Z letter in the terminal title selects one of
the fixed dark shades in `bin/tuicolors`. A transient `Action Required |`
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

On installation, settings are written to
`~/.config/tuicolors/config` (or `$XDG_CONFIG_HOME/tuicolors/config`). The
installer preserves existing values and adds defaults that are missing:

```json
{
  "perDirectory": true,
  "filename": ".tuicolor",
  "addToGitignore": true,
  "errorLogFile": "~/.local/state/tuicolors/errors.log"
}
```

Set `perDirectory` to `false` to store overrides in the user-level config,
keyed by absolute directory path. Set `addToGitignore` to `false` to keep
`.tuicolor` visible to Git. `errorLogFile` sets where CLI and hook errors are
logged as JSON lines; by default it uses `$XDG_STATE_HOME/tuicolors/errors.log`
or `~/.local/state/tuicolors/errors.log`. Set it to `false` to disable file
logging. Each entry includes the time, hook event when available, and error
message. Existing overrides from earlier releases are migrated into the
directory file the next time that directory is opened by a hook or changed
with `set`.

Agent hooks do not generally register slash commands. For example, Codex CLI
removed custom prompts in 0.117.0, so `/color` and `/prompts:color` are
unavailable there.

## Agent setup

### Codex

The installer adds project hooks to this checkout. Open the tuicolors
directory as the Codex project, run `/hooks`, and review and trust the three
named `tuicolor` entries. Codex skips project hooks until that project layer
is trusted, and asks for review again if a hook definition changes. See the
[Codex hooks guide](https://developers.openai.com/codex/hooks).

To run the color hook in **all projects**, merge these entries into
`$CODEX_HOME/hooks.json` (normally `~/.codex/hooks.json`) instead. Preserve
other hooks in that file, and remove the duplicate `tuicolor` entries from
the project's `.codex/hooks.json` so Codex does not run the same hook twice:

```json
{
  "hooks": {
    "SessionStart": [{"hooks": [{"type": "command", "command": "\"$HOME/.local/bin/codex-tuicolors-hook\"", "timeout": 5, "statusMessage": "tuicolor"}]}],
    "UserPromptSubmit": [{"hooks": [{"type": "command", "command": "\"$HOME/.local/bin/codex-tuicolors-hook\"", "timeout": 5, "statusMessage": "tuicolor"}]}],
    "Stop": [{"hooks": [{"type": "command", "command": "\"$HOME/.local/bin/codex-tuicolors-hook\"", "timeout": 5, "statusMessage": "tuicolor"}]}]
  }
}
```

Add the instruction below to the global `$CODEX_HOME/AGENTS.md` (normally
`~/.codex/AGENTS.md`) so Codex knows how to set and clear a directory color.
The exact instruction is in the [Agent instruction](#agent-instruction)
section below.

### Claude Code

The installer places the hook executable at `~/.local/bin/codex-tuicolors-hook`;
despite its filename, it accepts Claude Code's `SessionStart`,
`UserPromptSubmit`, and `Stop` event payloads too. Merge the following into
`~/.claude/settings.json` to enable it for all your projects. Preserve any
existing settings and hooks:

```json
{
  "hooks": {
    "SessionStart": [{"hooks": [{"type": "command", "command": "\"$HOME/.local/bin/codex-tuicolors-hook\"", "timeout": 5}]}],
    "UserPromptSubmit": [{"hooks": [{"type": "command", "command": "\"$HOME/.local/bin/codex-tuicolors-hook\"", "timeout": 5}]}],
    "Stop": [{"hooks": [{"type": "command", "command": "\"$HOME/.local/bin/codex-tuicolors-hook\"", "timeout": 5}]}]
  }
}
```

Accept Claude Code's workspace trust prompt so hooks can run. Use `/hooks` to
inspect the configured entries. Add the instruction below to
`~/.claude/CLAUDE.md` so Claude knows how to set and clear a directory color.
Use the exact text in the [Agent instruction](#agent-instruction) section
below.
See the [Claude Code hooks reference](https://code.claude.com/docs/en/hooks).

### Agent instruction

Add this compact rule to Codex's global `AGENTS.md`, Claude Code's global
`CLAUDE.md`, or the equivalent global instruction file for another agent:

> When Jeremy asks to change this directory's Ghostty color, run
> `~/.local/bin/tuicolors set <color>` from that directory (`<color>` may be a
> dark name, `#rrggbb`, or `random`). Run `~/.local/bin/tuicolors reset` to
> clear the override.

### Other local agents

Configure the agent's session-start, before-prompt, and post-turn hooks to run
the installed `~/.local/bin/tuicolors apply --cwd <working-directory>` command.
Use the agent's hook input to pass its current working directory. A rename
event is preferable when the agent provides one; otherwise the title color
refreshes on the next configured lifecycle event. Remote agents cannot change
the background of this Mac's Ghostty terminal.

The CLI and hooks need a local session that can use Ghostty's AppleScript
interface and write to the terminal TTY. Claude Code restricts hook access to
`/dev/tty` and direct terminal sequences, so verify the Claude hook on your
local setup; if its hook runner blocks Ghostty's AppleScript/TTY access, the
hook cannot change the background from that session.

## Manual use

Run this from a Ghostty terminal:

```sh
~/.local/bin/set-bg-color-like-title
```

OSC 11 changes the terminal surface background, not the macOS window frame.
