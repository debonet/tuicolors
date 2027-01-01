# Group built-in integrations by application

| Owner | Module | Owned paths | Dependencies | Focused verification | Status |
| --- | --- | --- | --- | --- | --- |
| root, architect | CLI and Integrations | Intent, build and integration specs, README | Existing integration package and startup behavior | `concord remap` recorded 657 statement hashes | complete |
| root, fixer | CLI and Integrations | App packages, shell loader, zsh wrapper, distribution and shell tests | Package distribution and startup resolution | 9 shell, 15 setup, and 15 distribution tests passed | complete |
| root, coordinator | CLI and Integrations | Integrated app packages | Focused tests | `concord spec-coverage --full` passed 348 tests with zero coverage findings. `concord validate` passed. | complete |
