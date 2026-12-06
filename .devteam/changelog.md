# Changelog (devteam)

Crew releases for FDE Center. Newest first.

## v0.1.0 · 2026-12-06 · iteration 1 (owner Execute)
- **Schemas and CI** for every data feed: `schemas/`, `scripts/validate.js`, `validate.yml` (i-far2ki-01)
- **Deploy gate**: `pages.yml` deploys only after validate passes; Pages source switch waits for the owner after merge (i-far2ki-02)
- **Last good data**: each feed falls back to its cached copy with a notice, or an error with Retry (i-far2ki-03)
- Test gate: 16/16 (validate 5, ui 11 at 390 px)
