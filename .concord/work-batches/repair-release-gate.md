# Repair Tuicolors' Concord release gate

The user requested "Fix all the concord issues." followed by "*Then commit and push".
The module boundaries and existing release behavior are the starting point. Where existing tests expose a behavior the specifications omit, an architect records it before the fixer links or extends its tests.

| Agent | Scope | Owned paths | Dependency | Focused test | Status | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| ghostty_gap_spec | Architecture | Ghostty and picker specification gaps | Existing behavior | Review source and existing tests | complete | Architecture completed for uncovered Ghostty, picker, config, session, loader, and developer command behavior; concord remap recorded identities. |
| color_evidence | Color expressions | Color parser and color tests | Existing specification | Configuration color tests | complete | pytest color evidence and contrast: 9 passed, 13 subtests. |
| config_evidence | Configuration | Config/files implementation and config tests | Existing specification | Configuration tests | complete | unittest discovery test_config_evidence.py: 24 passed; shell fallback red reproduced before fix. |
| themes_evidence | Themes | Theme implementation, history, data links and tests | Existing specification and data ownership | Theme tests | complete | pytest theme suites: 31 passed and 411 subtests; invalid theme history link corrected. |
| terminal_evidence | Ghostty | Adapter and its tests | Ghostty architecture | Ghostty tests | complete | pytest Ghostty suite and test_tuicolors_terminal_adapters.py: 16 passed. |
| monitor_evidence | Monitor and session state | Both modules and their integration tests | Existing specification | Monitor and state tests | complete | pytest monitor/session targeted suites: 19 passed and 9 subtests; targeted monitor paint suite: 5 passed. |
| apps_evidence | App and shell support | App implementations and shell tests | Bash suite registration | Shell and app tests | complete | pytest app/shell evidence: 15 passed and 18 subtests; native interactive trace exercises Bash 3.2 and 5.3. |
| cli_evidence | CLI | CLI, setup, describe, picker and manpage links | Picker architecture | CLI and picker tests | complete | pytest targeted CLI/picker/describe/help suite: 54 passed and 71 subtests. |
| build_evidence | Distribution | Installer, Homebrew/npm and build proof | Project-level file ownership | Distribution tests | complete | unittest discovery test_distribution_evidence.py: 9 passed; checkout/npm and isolated formula exercised. |
| root | Coordination | Module map, shared integration proofs, aggregate gate and release commit | All fixer items | npm run validate | complete | Baseline gate reported 574 findings. `npm run spec-coverage -- --full` passed all 244 Tuicolors tests with zero coverage findings. `npm run validate` passed, including the required theme-pack child. |
