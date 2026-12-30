# Status visuals

| Agent | Module | Owned paths | Dependency | Focused verification | Status |
| --- | --- | --- | --- | --- | --- |
| visual_config_spec | Configuration | Configuration specification | Shared settings contract | `concord remap` recorded the new statements | complete |
| visual_monitor_spec | Terminal Monitor | Monitor specification | Shared settings and adapter contracts | `concord remap` recorded the new statements | complete |
| visual_ghostty_spec | Ghostty Support | Ghostty specification | Ghostty 1.4 capabilities | `concord remap` recorded the new statements | complete |
| visual_config_fix | Configuration | Configuration implementation and tests | Configuration specification | `python -m pytest -q modules/configuration-and-color-rules/test` passed 56 tests and 42 subtests | complete |
| visual_ghostty_fix | Ghostty Support | Adapter implementation and tests | Ghostty specification | `python -m pytest -q modules/ghostty-support/test` passed 15 tests and 10 subtests | complete |
| visual_monitor_fix | Terminal Monitor | Monitor implementation and tests | Monitor specification and adapter contract | `npm run test:unittest -- --start-directory modules/terminal-monitor/test` passed 19 tests | complete |
| root | CLI and Integrations | CLI specification, commands, documentation and tests | Shared settings contract | `python -m pytest -q modules/cli-and-integrations/test/test_cli_evidence.py` passed; cursor pseudo-terminal integration passed | complete |

Ghostty 1.4 has per-pane cursor controls and a separate title override. Its documented wallpaper and shader controls are Ghostty configuration settings. Record the status settings and capability boundary before implementing the adapters.
