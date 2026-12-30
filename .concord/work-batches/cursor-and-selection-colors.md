# Cursor and selection colors

| Agent | Module | Owned paths | Dependency | Focused verification | Status |
| --- | --- | --- | --- | --- | --- |
| cursor_pair_config_spec | Configuration | Configuration specification | Cursor and selection settings contract | `concord remap` | complete |
| cursor_pair_monitor_spec | Terminal Monitor and Ghostty Support | Monitor and Ghostty specifications | Optional adapter operations | `concord remap` | complete |
| cursor_pair_config_fix | Configuration | Configuration source and tests | Revised configuration specification | `python -m pytest -q modules/configuration-and-color-rules/test` passed 60 tests | complete |
| cursor_pair_monitor_fix | Terminal Monitor and Ghostty Support | Monitor and Ghostty implementations and tests | Revised adapter contract | Focused monitor and Ghostty suites passed 21 and 15 tests | complete |
| root | CLI and Integrations | CLI, documentation and cross-module test | Revised settings contract | Three CLI and pseudo-terminal regressions passed and `concord validate` reported no static findings | complete |
