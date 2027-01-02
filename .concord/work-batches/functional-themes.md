# Functional themes

| Agent | Scope | Owned paths | Dependency | Focused test | Status | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| functional_config_arch | Registry, config context and directory theme | Configuration and color rules specifications | Functional include contract | `concord remap` | complete | Directory hue inference uses word families after user steering. Remap recorded 939 statements. |
| functional_monitor_arch | Live app and activity states | Terminal monitor specifications | Contextual config resolution | `concord remap` | complete | Effective state, timeout context, reload and last-valid display specified. |
| functional_cli_arch | Inspect and distribute functions | CLI and integration specifications | Contextual config resolution and Homebrew prefix | `concord remap` | complete | Contextual inspection and Homebrew registry discovery specified. |
| functional_config_fix | Registry, resolver and generator | Configuration and color rules sources and tests | Registry and deferred rules contract | `concord spec-coverage --full` | complete | All 116 configuration tests passed. Validation accepts the unit-test links. |
| functional_monitor_fix | Functional theme monitor | Terminal monitor sources and tests | Contextual configuration API | `concord spec-coverage --full` | complete | All 39 monitor tests passed, including effective-state selection and last-valid display. |
| functional_cli_fix | Inspection and Homebrew entry point | CLI sources and tests and Homebrew formula | Contextual configuration API | `concord spec-coverage --full` | complete | All 118 CLI and integration module tests passed. Homebrew formula staging verifies the shared registry prefix. |
| root | Documentation and CLI integration | Intent, README, configuration manual and root test | Functional include contract | `concord spec-coverage --full` and `concord validate` | complete | All 412 tests passed and the gate passed. The isolated installation generated a complete palette. An independent check measured at least 4.5:1 contrast across all 360 hues and both variants. |
