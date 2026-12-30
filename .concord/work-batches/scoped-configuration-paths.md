# Scoped configuration paths

| Agent | Area | Owned paths | Dependency | Focused verification | Status |
| --- | --- | --- | --- | --- | --- |
| scope_config_spec | Configuration | Configuration specification | User scope rules | `concord remap` | complete |
| scope_cli_spec | CLI | CLI specification | User scope rules | `concord remap` | complete |
| scope_config_fix | Configuration | Configuration implementation and unit tests | Canonical config contract | 63 configuration tests and 59 subtests passed | complete |
| scope_cli_fix | CLI | CLI commands and inspection, CLI unit tests | Shared path parser and writer | CLI evidence, setup and app integration suites passed | complete |
| scope_integration_fix | Cross-module | Root test suite | Canonical CLI and configuration contracts | Scoped assignment, theme migration, and preset precedence regressions | complete |
| root | Manuals and integration | README, manual pages and sidecars, aggregate checks | Canonical CLI contract | Both manual pages rendered with `mandoc`; aggregate gate runs from the parent project | complete |
