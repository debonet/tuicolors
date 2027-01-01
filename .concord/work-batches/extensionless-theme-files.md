# Remove YAML filename extensions

| Owner | Module | Scope | Verification | Status |
| --- | --- | --- | --- | --- |
| root, architect | Configuration and Color Rules, CLI and Integrations, Default Theme Pack | Extensionless naming, migration, and packaging specs | Parent and child `concord remap` | complete |
| root, fixer | Configuration and Color Rules, CLI and Integrations, Default Theme Pack | Registry, distribution, fixtures, and asset renames | Theme installation reproduced the suffix before the change. Registry migration, distribution, stock, and CLI tests passed. | complete |
| root, coordinator | Tuicolors | Integration and installed checkout | All 350 project tests and the parent and child Concord gates passed. Verified 224 registered local themes, zero `.yml` or `.yaml` files in Tuicolors-managed data directories, and five restarted monitors. | complete |
