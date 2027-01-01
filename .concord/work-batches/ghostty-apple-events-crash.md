# Ghostty Apple Events crash

| Agent | Scope | Owned paths | Dependency | Focused test | Status | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| root, architect | Ghostty compatibility on macOS 26.5.2 | Ghostty spec and terminal intent | Three crash dumps with the same Apple Events stack | `concord remap` | complete | Keep title overrides disabled on this release and use PTY activity to attribute key-down events without Apple Events. |
| root, fixer | Ghostty adapter and regression tests | Ghostty adapter, Ghostty tests and README | Updated Ghostty spec | `concord test --changed modules/ghostty-support/test/test_tuicolors_ghostty_input.py modules/ghostty-support/test/test_ghostty_adapter.py` | complete | The original guard provided no input watcher on macOS 26.5.2. The revision passed 20 Ghostty tests and 64 executed test units. A local installation test with two PTYs confirmed that only the PTY receiving the input reported interaction. |
