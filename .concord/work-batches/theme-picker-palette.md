# Show ANSI palettes in the theme picker

| Owner | Module | Scope | Verification | Status |
| --- | --- | --- | --- | --- |
| root, architect | CLI and Integrations | Palette preview intent, spec, and documentation | `concord remap` recorded the palette and fallback specifications | complete |
| root, fixer | CLI and Integrations | Palette resolution, swatch rendering, picker tests | Reproduced missing ANSI colors before the change. Five picker tests and two CLI picker tests passed after it. | complete |
| root, coordinator | Tuicolors | Integrated picker | All 351 tests passed, coverage had no findings, and `concord validate` passed. | complete |
