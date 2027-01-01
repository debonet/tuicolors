# Terminal interaction and idle statuses

| Owner | Module | Paths | Dependencies | Focused verification | Status |
| --- | --- | --- | --- | --- | --- |
| activity_config_arch | Configuration and Color Rules | Configuration specification | Derived status, timeout and alias contract | Concord remap | complete |
| activity_monitor_arch | Terminal Monitor | Monitoring specification | Shared timeout and base-status interfaces | Concord remap | complete |
| activity_cli_arch | CLI and Integrations | CLI specification | Activity configuration contracts | Concord remap | complete |
| activity_config_fix | Configuration and Color Rules | Configuration resolver and tests | Configuration specification | 87 tests, 848 subtests passed | complete |
| activity_monitor_fix | Terminal Monitor | Monitor and tests | Timeout and derived status interfaces | 36 tests, 5 subtests passed | complete |
| activity_cli_fix | CLI and Integrations | Manual, proof and CLI inspection if needed | Configuration and monitor contracts | 10 focused tests and both manual pages passed | complete |
| root | Integration | README, terminal integration tests and personal timeout setting | All implementations | 334 tests, Concord validation, pseudo-terminal and home settings verified | complete |
