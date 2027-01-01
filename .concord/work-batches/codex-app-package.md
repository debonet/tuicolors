# Group the Codex installer and theme

| Owner | Module | Owned paths | Dependencies | Focused verification | Status |
| --- | --- | --- | --- | --- | --- |
| root, architect | CLI and Integrations | `intent/codex-app-package.md`, `specs/build.md`, README | Existing Codex theme and distribution requirements | `concord remap` recorded 655 statement hashes | complete |
| root, fixer | CLI and Integrations | `src/tuicolors_apps/codex/`, npm manifest, distribution and integration tests | Codex package distribution specification | 8 Codex, 1 install/uninstall, 15 distribution, and 3 runtime layout tests passed | complete |
| root, coordinator | CLI and Integrations | Integrated Codex app package | Focused tests | `concord spec-coverage --full` passed 347 tests with zero coverage findings. `concord validate` passed. | complete |
