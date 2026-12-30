# Ghostty foreground repaint

| Agent | Scope | Owned paths | Dependency | Focused test | Status | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| root, architect | Ghostty and monitor contracts | Ghostty and monitor specs, terminal intent, README | User request | `concord remap` and `concord diagnostics` | complete | Specify color and redraw in one Ghostty write and a separate repaint only for adapters that expose it. |
| root, fixer | Terminal behavior | Ghostty adapter, monitor and their tests | Updated contracts | `python -m pytest -q modules/ghostty-support/test modules/terminal-monitor/test test/test_tuicolors_terminal_adapters.py` | complete | The old code failed five regression assertions. The updated code passed 27 tests and three subtests. |
