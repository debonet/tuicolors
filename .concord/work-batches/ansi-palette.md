# ANSI palettes and effect availability

| Owner | Module | Paths | Dependencies | Focused verification | Status |
| --- | --- | --- | --- | --- | --- |
| palette_config_arch | Configuration and Color Rules | Configuration specs | Paired palette and reference format | Concord remap | complete |
| palette_monitor_arch | Terminal Monitor and Ghostty Support | Monitor and Ghostty specs | Flat resolved palette paths and indexed color adapter | Concord remap | complete |
| palette_dist_arch | CLI and Integrations | CLI and build specs | Palette inspection, registration and effect warnings | Concord remap | complete |
| palette_pack_arch | Default Theme Pack | Child contract and intent | Palette pair format | Child Concord remap | complete |
| palette_config_fix | Configuration and Color Rules | Resolver and config tests | Configuration specification | 79 passed, 839 subtests | complete |
| palette_ghostty_fix | Ghostty Support | Ghostty adapter and tests | Adapter specification | 17 passed, 20 subtests | complete |
| palette_monitor_fix | Terminal Monitor | Monitor and tests | Adapter and configuration contracts | 27 passed, 2 subtests | complete |
| palette_warning_fix | CLI and Integrations | Install warnings and CLI tests | Terminal capability contract | 6 install capability tests passed | complete |
| palette_describe_fix | CLI and Integrations | Scoped describe and its evidence | Resolved palette paths | 7 focused describe and picker tests passed | complete |
| palette_distribution_fix | CLI and Integrations | Packaging, registration and bundled visual themes | Setup and pack contracts | 50 passed, 27 subtests | complete |
| palette_stock_fix | Default Theme Pack | Stock theme YAML and child tests | Palette pair format | 3 tests passed and child Concord gate passed | complete |
| root | Configuration and Color Rules, integration | Coolors themes and evidence, manuals, README and verification | CLI, resolver, monitor and adapter interfaces | 319 parent tests, 3 child tests, both Concord gates and both smoke tests passed | complete |
