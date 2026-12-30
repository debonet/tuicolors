# Session state paths and scoped clearing

| Agent | Area | Owned paths | Dependency | Focused verification | Status |
| --- | --- | --- | --- | --- | --- |
| state_clear_cli_spec | CLI architecture | CLI specification | User's command examples | Concord remap | complete |
| state_clear_config_spec | Configuration architecture | Configuration specification | User's clearing contract | Concord remap | complete |
| state_clear_cli_fix | CLI | CLI implementation and evidence | CLI spec and configuration clear API | 30 tests and 44 subtests passed | complete |
| state_clear_config_fix | Configuration | Configuration implementation and evidence | Configuration spec | 64 tests and 59 subtests passed | complete |
| state_clear_integration_fix | Integration | Root CLI regression tests | CLI and configuration contracts | 5 tests and 33 subtests passed | complete |
| root | Manuals and integration | README, manuals and sidecars | Public CLI behavior | Both manual pages rendered with mandoc | complete |
