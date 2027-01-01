# Register bundled app themes automatically

| Owner | Module | Owned paths | Focused verification | Status |
| --- | --- | --- | --- | --- |
| root, architect | CLI and Integrations | Intent, integration specs, README | `concord remap` recorded 661 current and historical statements | complete |
| root, fixer | CLI and Integrations | Shared setup, CLI reset, Codex installation, bundled app theme and installation tests | The new non-Codex install test failed before the change and passed after it. App integration, interactive setup, and npm packaging tests passed. | complete |
| root, coordinator | CLI and Integrations | Integrated app theme registration | `concord spec-coverage --full` passed 349 tests without coverage findings. `concord validate` passed. | complete |
